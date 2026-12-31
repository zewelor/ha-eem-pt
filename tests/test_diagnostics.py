"""Tests for EEM Online diagnostics."""

import json
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.eem_online.api import EemOnlineApiClientCommunicationError
from custom_components.eem_online.const import UPDATE_INTERVAL
from custom_components.eem_online.data import EemOnlineData
from custom_components.eem_online.diagnostics import async_get_config_entry_diagnostics
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_component import async_update_entity

from . import ClientSessionGenerator, MockConfigEntry, get_diagnostics_for_config_entry  # noqa: TID251


async def test_diagnostics_without_coordinator_data(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
) -> None:
    """Diagnostics remain available before the first successful refresh."""
    coordinator = MagicMock(data=None, last_update_success=False, update_interval=UPDATE_INTERVAL)
    config_entry.runtime_data = EemOnlineData(client=MagicMock(), coordinator=coordinator)

    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)

    assert diagnostics["coordinator"] == {
        "last_update_success": False,
        "update_interval": "12:00:00",
        "latest_day": None,
        "latest_consumption": None,
        "latest_meter_day": None,
        "latest_meter_reading": None,
        "summary_available": None,
        "meter_readings_available": None,
    }


async def test_diagnostics_before_setup(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """A failed setup can leave no coordinator at all."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(config_entry, data={**config_entry.data, "legacy": "private"})
    data = await async_get_config_entry_diagnostics(hass, config_entry)
    assert data["coordinator"] is None
    assert "private" not in json.dumps(data)


@pytest.mark.parametrize(
    ("summary_available", "meter_available", "meter_day"),
    [
        (True, True, "2026-09-13"),
        (False, True, "2026-09-13"),
        (True, False, "2026-09-12"),
    ],
)
@pytest.mark.freeze_time("2026-09-14 12:00:00+00:00")
# HA HTTP sets string keys for backwards compatibility. Still report its aiohttp warnings.
@pytest.mark.filterwarnings("default::aiohttp.web_exceptions.NotAppKeyWarning:homeassistant.components.http")
async def test_download_contract_diagnostics(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_client: ClientSessionGenerator,
    caplog: pytest.LogCaptureFixture,
    mock_api_client: AsyncMock,
    summary_available: bool,
    meter_available: bool,
    meter_day: str,
) -> None:
    """Keep dates and source status visible while hiding fresh and cached readings."""
    if not summary_available:
        mock_api_client.async_get_weekly_summary.side_effect = EemOnlineApiClientCommunicationError
    if not meter_available:
        mock_api_client.async_get_meter_readings.side_effect = EemOnlineApiClientCommunicationError
    else:
        mock_api_client.async_get_meter_readings.return_value = [
            {"data": "2026-09-13T00:00:00", "totalRegistadores": 10195.0},
        ]
    await async_update_entity(hass, "sensor.eem_online_123456_meter_reading")
    await hass.async_block_till_done()

    # Frozen time does not provide the UTC offset used by the aiohttp access formatter.
    caplog.set_level(logging.WARNING, logger="aiohttp.access")
    data = await get_diagnostics_for_config_entry(hass, hass_client, init_integration)
    assert data["coordinator"]["latest_day"] == "2026-09-12"
    assert data["coordinator"]["latest_meter_day"] == meter_day
    assert data["coordinator"]["summary_available"] is summary_available
    assert data["coordinator"]["meter_readings_available"] is meter_available
    assert set(data["entry"]["data"].values()) == {"**REDACTED**"}
    for private in ("123456", "secret", "10182.0", "10195.0", "3.5"):
        assert private not in json.dumps(data)
