"""Tests for EEM Online sensors during scheduled updates."""

from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
import pytest

from custom_components.eem_online.api import EemOnlineApiClientCommunicationError
from custom_components.eem_online.const import UPDATE_INTERVAL
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util

from . import MockConfigEntry, async_fire_time_changed  # noqa: TID251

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
