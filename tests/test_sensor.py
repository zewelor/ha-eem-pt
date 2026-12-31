"""Tests for EEM Online sensors during scheduled updates."""

import logging
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
import pytest

from custom_components.eem_online.api import EemOnlineApiClientCommunicationError
from custom_components.eem_online.const import DOMAIN, UPDATE_INTERVAL
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr, update_coordinator
from homeassistant.util import dt as dt_util

from . import MockConfigEntry, async_fire_time_changed  # noqa: TID251

DAILY_ENTITY = "sensor.eem_online_123456_latest_daily_consumption"
METER_ENTITY = "sensor.eem_online_123456_meter_reading"


def _state(hass: HomeAssistant, entity_id: str) -> State:
    state = hass.states.get(entity_id)
    assert state is not None
    return state


async def _poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(UPDATE_INTERVAL)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


@pytest.mark.freeze_time("2026-09-13 12:00:00+00:00")
async def test_delayed_meter_response_keeps_latest_observed_date(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api_client: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An older response cannot displace the latest reading, even after an outage."""
    assert _state(hass, METER_ENTITY).attributes["reading_date"] == "2026-09-12"

    mock_api_client.async_get_meter_readings.side_effect = EemOnlineApiClientCommunicationError("offline")
    await _poll(hass, freezer)
    assert _state(hass, METER_ENTITY).state == STATE_UNAVAILABLE

    mock_api_client.async_get_meter_readings.side_effect = None
    mock_api_client.async_get_meter_readings.return_value = [
        {"data": "2026-09-11T00:00:00", "totalRegistadores": 10170.0},
    ]
    await _poll(hass, freezer)
    assert _state(hass, METER_ENTITY).state == "10182.0"
    assert _state(hass, METER_ENTITY).attributes["reading_date"] == "2026-09-12"

    mock_api_client.async_get_meter_readings.return_value = [
        {"data": "2026-09-12T00:00:00", "totalRegistadores": 10180.0},
    ]
    await _poll(hass, freezer)
    assert _state(hass, METER_ENTITY).state == "10180.0"
    assert _state(hass, METER_ENTITY).attributes["reading_date"] == "2026-09-12"


@pytest.mark.freeze_time("2026-09-13 12:00:00+00:00")
async def test_partial_outage_and_recovery_only_log_transitions(
    caplog: pytest.LogCaptureFixture,
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api_client: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A weekly-summary outage hides only its sensor until a successful request."""
    caplog.set_level(logging.INFO, f"custom_components.{DOMAIN}")
    mock_api_client.async_get_weekly_summary.side_effect = EemOnlineApiClientCommunicationError("offline")
    for _ in range(2):
        await _poll(hass, freezer)
        assert _state(hass, DAILY_ENTITY).state == STATE_UNAVAILABLE
        assert _state(hass, METER_ENTITY).state == "10182.0"

    mock_api_client.async_get_weekly_summary.side_effect = None
    for _ in range(2):
        await _poll(hass, freezer)
        assert _state(hass, DAILY_ENTITY).state == "3.5"

    messages = [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.name == f"custom_components.{DOMAIN}"
    ]
    assert messages == [
        (logging.INFO, "EEM daily consumption is unavailable"),
        (logging.INFO, "EEM daily consumption recovered"),
    ]


@pytest.mark.freeze_time("2026-09-13 12:00:00+00:00")
async def test_empty_summary_leaves_available_sensor_unknown(
    recorder_mock: object,
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_api_client: AsyncMock,
) -> None:
    """A valid empty weekly response creates an unknown daily sensor on a service device."""
    mock_api_client.async_get_weekly_summary.return_value = {"consumos": None}
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    daily = _state(hass, DAILY_ENTITY)
    assert daily.state == STATE_UNKNOWN
    assert daily.attributes["consumption_date"] is None
    assert _state(hass, METER_ENTITY).state == "10182.0"
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, "123456"), config_entry.entry_id)
    assert device is not None
    assert device.entry_type is dr.DeviceEntryType.SERVICE


@pytest.mark.freeze_time("2026-09-13 12:00:00+00:00")
async def test_whole_outage_and_recovery_update_both_sensors(
    caplog: pytest.LogCaptureFixture,
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api_client: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The coordinator handles one outage and recovery transition for both sources."""
    caplog.set_level(logging.INFO, f"custom_components.{DOMAIN}")
    mock_api_client.async_get_weekly_summary.side_effect = EemOnlineApiClientCommunicationError("offline")
    mock_api_client.async_get_meter_readings.side_effect = EemOnlineApiClientCommunicationError("offline")
    for _ in range(2):
        await _poll(hass, freezer)
        assert _state(hass, DAILY_ENTITY).state == STATE_UNAVAILABLE
        assert _state(hass, METER_ENTITY).state == STATE_UNAVAILABLE

    mock_api_client.async_get_weekly_summary.side_effect = None
    mock_api_client.async_get_meter_readings.side_effect = None
    for _ in range(2):
        await _poll(hass, freezer)
        assert _state(hass, DAILY_ENTITY).state == "3.5"
        assert _state(hass, METER_ENTITY).state == "10182.0"

    records = [record for record in caplog.records if record.name == f"custom_components.{DOMAIN}"]
    assert len(records) == 2
    outage, recovery = records
    if hasattr(update_coordinator, "UpdateFailedUnreachable"):
        assert outage.levelno == logging.INFO
        assert outage.getMessage().startswith(f"{DOMAIN} is unavailable:")
    else:
        assert outage.levelno == logging.ERROR
        assert outage.getMessage().startswith(f"Error fetching {DOMAIN} data:")
    assert recovery.levelno == logging.INFO
    assert recovery.getMessage() == f"Fetching {DOMAIN} data recovered"


@pytest.mark.freeze_time("2026-09-13 12:00:00+00:00")
@pytest.mark.parametrize("summary_recovers_first", [True, False])
async def test_partial_recovery_reports_remaining_outage_once(
    caplog: pytest.LogCaptureFixture,
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api_client: AsyncMock,
    freezer: FrozenDateTimeFactory,
    summary_recovers_first: bool,
) -> None:
    """Name the source still offline when the other source recovers first."""
    logger = f"custom_components.{DOMAIN}"
    caplog.set_level(logging.INFO, logger)
    summary = mock_api_client.async_get_weekly_summary
    meter = mock_api_client.async_get_meter_readings
    summary.side_effect = EemOnlineApiClientCommunicationError("offline")
    meter.side_effect = EemOnlineApiClientCommunicationError("offline")
    await _poll(hass, freezer)
    assert _state(hass, DAILY_ENTITY).state == STATE_UNAVAILABLE
    assert _state(hass, METER_ENTITY).state == STATE_UNAVAILABLE

    caplog.clear()
    first, second = (summary, meter) if summary_recovers_first else (meter, summary)
    remaining = "meter reading" if summary_recovers_first else "daily consumption"
    first.side_effect = None
    for _ in range(2):
        await _poll(hass, freezer)
        assert _state(hass, DAILY_ENTITY).state == ("3.5" if summary_recovers_first else STATE_UNAVAILABLE)
        assert _state(hass, METER_ENTITY).state == (STATE_UNAVAILABLE if summary_recovers_first else "10182.0")

    second.side_effect = None
    await _poll(hass, freezer)
    assert _state(hass, DAILY_ENTITY).state == "3.5"
    assert _state(hass, METER_ENTITY).state == "10182.0"
    assert [message for name, level, message in caplog.record_tuples if name == logger and level == logging.INFO] == [
        f"EEM {remaining} is unavailable",
        f"Fetching {DOMAIN} data recovered",
        f"EEM {remaining} recovered",
    ]
