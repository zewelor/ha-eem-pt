"""Exercise Home Assistant against a local EEM portal with expiring sessions."""

from datetime import timedelta

from aiohttp import web
import pytest

from custom_components.eem_online.api import client
from custom_components.eem_online.const import CONF_CONTRACT, DOMAIN, MADEIRA_TIME_ZONE
from custom_components.eem_online.coordinator.statistics import statistic_id
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.statistics import get_last_statistics
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.recorder import get_instance
from homeassistant.util import dt as dt_util

DAILY = "sensor.eem_online_123456_latest_daily_consumption"
METER = "sensor.eem_online_123456_meter_reading"


@pytest.mark.integration
@pytest.mark.usefixtures("socket_enabled")
async def test_portal_renewal_and_reauth(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    aiohttp_server,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Preserve the contract, entity IDs and daily sum after real HTTP and HA reloads."""
    day = (dt_util.now(MADEIRA_TIME_ZONE).date() - timedelta(days=1)).isoformat()
    password = "synthetic-old"
    token = ""
    attempts = 0

    async def login(request: web.Request) -> web.Response:
        nonlocal attempts, token
        attempts += 1
        if await request.json() != {"Username": "0000000123", "Password": password}:
            return web.Response(status=401)
        token = f"synthetic-session-{attempts}"
        return web.Response(text=token)

    async def readings(request: web.Request) -> web.Response:
        if not token or request.headers.get("x-auth-token") != token:
            return web.Response(status=203)
        if request.query_string.endswith("/123456/resumo/ultimasemana"):
            return web.json_response(
                {"consumos": [{"data": day, "consumoCheias": 2, "consumoVazio": 1, "consumoPonta": 0.5}]}
            )
        if "/123456/leituras" in request.query_string:
            return web.json_response({"data": [{"data": day, "totalRegistadores": 387}], "pageCount": 1})
        return web.Response(status=404)

    app = web.Application()
    app.router.add_post("/umbraco/surface/Auth/Auth", login)
    app.router.add_get("/proxy.ashx", readings)
    server = await aiohttp_server(app, host="127.0.0.1")
    monkeypatch.setattr(client, "BASE_URL", f"http://127.0.0.1:{server.port}")
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_CONTRACT: "123456", CONF_USERNAME: "123", CONF_PASSWORD: password}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(DAILY).state == "3.5"
    assert hass.states.get(METER).state == "387.0"
    assert attempts == 2

    token = ""
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert attempts == 3
    assert not list(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))
    assert hass.states.get(DAILY).state == "3.5"

    password = "synthetic-new"
    token = ""
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert attempts == 4
    assert hass.states.get(DAILY).state == STATE_UNAVAILABLE
    assert hass.states.get(METER).state == STATE_UNAVAILABLE
    [reauth] = entry.async_get_active_flows(hass, {SOURCE_REAUTH})
    result = await hass.config_entries.flow.async_configure(
        reauth["flow_id"], {CONF_USERNAME: "123", CONF_PASSWORD: password}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.unique_id == entry.data[CONF_CONTRACT] == "123456"
    assert hass.states.get(DAILY).state == "3.5"
    assert hass.states.get(METER).state == "387.0"
    assert not list(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))
    await hass.async_add_executor_job(recorder_mock.block_till_done)
    stat = statistic_id("123456")
    stats = await get_instance(hass).async_add_executor_job(get_last_statistics, hass, 5, stat, False, {"state", "sum"})
    [row] = stats[stat]
    assert row["state"] == row["sum"] == 3.5
    assert await hass.config_entries.async_unload(entry.entry_id)
