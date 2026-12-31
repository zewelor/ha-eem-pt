"""Data update coordinator for EEM Online."""

from collections.abc import Mapping
from datetime import date, timedelta
from math import isfinite
from typing import TYPE_CHECKING, Any

from custom_components.eem_online.api import (
    EemOnlineApiClient,
    EemOnlineApiClientAuthenticationError,
    EemOnlineApiClientCommunicationError,
    EemOnlineApiClientError,
)
from custom_components.eem_online.const import (
    CORRECTION_WINDOW_DAYS,
    DOMAIN,
    LOGGER,
    MADEIRA_TIME_ZONE,
    METER_READING_WINDOW_DAYS,
    UPDATE_INTERVAL,
)
from custom_components.eem_online.data import EemOnlineCoordinatorData, EemOnlineDailyConsumption
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import update_coordinator
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .statistics import async_sync_statistics, period_start

if TYPE_CHECKING:
    from custom_components.eem_online.data import EemOnlineConfigEntry


class EemOnlineDataUpdateCoordinator(DataUpdateCoordinator[EemOnlineCoordinatorData]):
    """Fetch EEM data and keep Energy statistics synchronized."""

    config_entry: EemOnlineConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: EemOnlineConfigEntry,
        client: EemOnlineApiClient,
        contract: str,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self._client = client
        self._contract = contract

    async def _async_update_data(self) -> EemOnlineCoordinatorData:
        """Fetch EEM data, normalize it, and update long-term statistics."""
        previous = self.data
        latest_day = previous.latest_day if previous else None
        latest_consumption = previous.latest_consumption if previous else None
        latest_meter_day = previous.latest_meter_day if previous else None
        latest_meter_reading = previous.latest_meter_reading if previous else None
        summary_error: EemOnlineApiClientError | None = None
        meter_readings_error: EemOnlineApiClientError | None = None

        today = dt_util.now(MADEIRA_TIME_ZONE).date()
        correction_window_start = today - timedelta(days=CORRECTION_WINDOW_DAYS)
        meter_readings_end = today - timedelta(days=1)
        meter_readings_start = meter_readings_end - timedelta(days=METER_READING_WINDOW_DAYS - 1)

        try:
            payload = await self._client.async_get_weekly_summary(self._contract)
            fresh = _normalize_consumption(payload, correction_window_start, today)
            merged = await async_sync_statistics(self.hass, self._contract, correction_window_start, fresh)
            if merged:
                latest_day = merged[-1].day
                latest_consumption = merged[-1].value
            else:
                latest_day = None
                latest_consumption = None
        except EemOnlineApiClientAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="authentication_failed",
            ) from err
        except EemOnlineApiClientError as err:
            summary_error = err

        try:
            readings = await self._client.async_get_meter_readings(
                self._contract,
                meter_readings_start,
                meter_readings_end,
            )
            latest_reading = _normalize_meter_reading(readings, meter_readings_start, meter_readings_end)
            if latest_reading is not None and (latest_meter_day is None or latest_reading[0] >= latest_meter_day):
                latest_meter_day, latest_meter_reading = latest_reading
        except EemOnlineApiClientAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="authentication_failed",
            ) from err
        except EemOnlineApiClientError as err:
            meter_readings_error = err

        if summary_error is not None and meter_readings_error is not None:
            error_type = UpdateFailed
            if isinstance(summary_error, EemOnlineApiClientCommunicationError) and isinstance(
                meter_readings_error, EemOnlineApiClientCommunicationError
            ):
                # The minimum HA version only has the generic update error.
                error_type = getattr(update_coordinator, "UpdateFailedUnreachable", UpdateFailed)
            raise error_type(
                translation_domain=DOMAIN,
                translation_key="update_failed",
            ) from summary_error
        summary_available = summary_error is None
        meter_readings_available = meter_readings_error is None
        last_status = previous if self.last_update_success else None
        _log_availability_change(
            "daily consumption", last_status.summary_available if last_status else True, summary_available
        )
        _log_availability_change(
            "meter reading", last_status.meter_readings_available if last_status else True, meter_readings_available
        )

        return EemOnlineCoordinatorData(
            latest_day=latest_day,
            latest_consumption=latest_consumption,
            latest_meter_day=latest_meter_day,
            latest_meter_reading=latest_meter_reading,
            summary_available=summary_available,
            meter_readings_available=meter_readings_available,
        )


def _log_availability_change(source: str, previous_available: bool, available: bool) -> None:
    """Log changes for one source while the coordinator remains available."""
    if available != previous_available:
        LOGGER.info("EEM %s %s", source, "recovered" if available else "is unavailable")


def _normalize_consumption(
    payload: Mapping[str, Any],
    window_start: date,
    today: date,
) -> list[EemOnlineDailyConsumption]:
    """Return valid, positive completed days from the weekly response."""
    consumptions = payload.get("consumos")
    if consumptions is None:
        return []
    if not isinstance(consumptions, list):
        raise EemOnlineApiClientError("EEM consumos is not a list")

    values: dict[date, float] = {}
    for record in consumptions:
        if not isinstance(record, Mapping):
            continue
        try:
            day = date.fromisoformat(str(record["data"])[:10])
            raw_tariffs = (record["consumoCheias"], record["consumoVazio"], record["consumoPonta"])
            if any(isinstance(tariff, bool) for tariff in raw_tariffs):
                continue
            tariffs = [float(tariff) for tariff in raw_tariffs]
        except KeyError, OverflowError, TypeError, ValueError:
            continue
        if any(tariff < 0 for tariff in tariffs):
            continue
        value = sum(tariffs)
        if day < window_start or day >= today or not isfinite(value) or value <= 0:
            continue
        values[day] = value

    return [EemOnlineDailyConsumption(day, period_start(day), value) for day, value in sorted(values.items())]


def _normalize_meter_reading(
    readings: list[Mapping[str, Any]],
    start: date,
    end: date,
) -> tuple[date, float] | None:
    """Return the latest valid cumulative reading in the requested range."""
    values: dict[date, float] = {}
    for record in readings:
        raw_day = record.get("data")
        raw_value = record.get("totalRegistadores")
        if not isinstance(raw_day, str) or not isinstance(raw_value, int | float) or isinstance(raw_value, bool):
            continue
        try:
            day = date.fromisoformat(raw_day[:10])
            value = float(raw_value)
        except OverflowError, ValueError:
            continue
        if day < start or day > end or not isfinite(value) or value <= 0:
            continue
        values[day] = value

    if not values:
        return None
    latest_day = max(values)
    return latest_day, values[latest_day]
