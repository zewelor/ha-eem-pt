"""Tests for the external Energy statistic through config-entry setup and polling."""

from datetime import UTC, datetime
from functools import partial
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
import pytest

from custom_components.eem_online.const import UPDATE_INTERVAL
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.statistics import get_metadata, statistics_during_period
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from . import MockConfigEntry, async_fire_time_changed  # noqa: TID251


@pytest.mark.freeze_time("2026-03-30 23:30:00+00:00")
async def test_energy_import_uses_madeira_dates_and_applies_corrections(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_api_client: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The Energy query reports one kWh delta per complete EEM day across DST."""
    mock_api_client.async_get_weekly_summary.return_value = {
        "consumos": [
            {"data": "2026-03-28", "consumoCheias": 0.5, "consumoVazio": 0.5, "consumoPonta": 0},
            {"data": "2026-03-30", "consumoCheias": 0.5, "consumoVazio": 2.5, "consumoPonta": 0},
            {"data": "2026-03-31", "consumoCheias": 10, "consumoVazio": 0, "consumoPonta": 0},
        ],
    }
    statistic_id = "eem_online:123456_consumption"
    first = datetime(2026, 3, 28, tzinfo=UTC)
    delayed = datetime(2026, 3, 29, tzinfo=UTC)
    corrected = datetime(2026, 3, 29, 23, tzinfo=UTC)
    energy_statistics = partial(
        statistics_during_period,
        hass,
        first,
        None,
        {statistic_id},
        "hour",
        {EnergyConverter.UNIT_CLASS: UnitOfEnergy.WATT_HOUR},
    )

    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    await hass.async_add_executor_job(recorder_mock.block_till_done)

    statistics = await recorder_mock.async_add_executor_job(energy_statistics, {"change", "sum"})
    assert [(row["start"], row["change"], row["sum"]) for row in statistics[statistic_id]] == [
        (first.timestamp(), 1000, 1000),
        (corrected.timestamp(), 3000, 4000),
    ]

    mock_api_client.async_get_weekly_summary.return_value = {
        "consumos": [
            {"data": "2026-03-29", "consumoCheias": 0.5, "consumoVazio": 1.5, "consumoPonta": 0},
            {"data": "2026-03-30", "consumoCheias": 0.5, "consumoVazio": 2, "consumoPonta": 0},
        ],
    }
    freezer.tick(UPDATE_INTERVAL)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)
    await hass.async_add_executor_job(recorder_mock.block_till_done)

    statistics = await recorder_mock.async_add_executor_job(energy_statistics, {"change", "sum"})
    assert [(row["start"], row["change"], row["sum"]) for row in statistics[statistic_id]] == [
        (first.timestamp(), 1000, 1000),
        (delayed.timestamp(), 2000, 3000),
        (corrected.timestamp(), 2500, 5500),
    ]
    metadata = await recorder_mock.async_add_executor_job(partial(get_metadata, hass, statistic_ids={statistic_id}))
    _, statistic = metadata[statistic_id]
    assert statistic["unit_of_measurement"] == UnitOfEnergy.KILO_WATT_HOUR
    assert statistic["unit_class"] == EnergyConverter.UNIT_CLASS
    assert statistic["has_sum"]
