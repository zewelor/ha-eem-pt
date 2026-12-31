"""Tests for the EEM Online config flow."""

from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.eem_online.api import (
    EemOnlineApiClientAuthenticationError,
    EemOnlineApiClientCommunicationError,
    EemOnlineApiClientError,
)
from custom_components.eem_online.const import BASE_URL, CONF_CONTRACT, DOMAIN
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from . import AiohttpClientMocker, MockConfigEntry  # noqa: TID251

USER_INPUT = {CONF_USERNAME: " 123 ", CONF_PASSWORD: "secret", CONF_CONTRACT: " 456 "}


@pytest.fixture(autouse=True)
def mock_setup_entry() -> Generator[AsyncMock]:
    """Keep config-flow tests focused on configuration, not runtime setup."""
    with patch("custom_components.eem_online.async_setup_entry", new_callable=AsyncMock, return_value=True) as setup:
        yield setup


async def test_user_flow_creates_one_contract(recorder_mock: object, hass: HomeAssistant) -> None:
    """Valid credentials and a numeric contract create an entry."""
    with patch(
        "custom_components.eem_online.config_flow_handler.config_flow.validate_connection",
        new_callable=AsyncMock,
    ) as validate:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "456"
    assert result["title"] == "EEM Online 456"
    assert result["data"] == {CONF_USERNAME: "123", CONF_PASSWORD: "secret", CONF_CONTRACT: "456"}
    validate.assert_awaited_once_with(hass, "123", "secret", "456")


async def test_duplicate_contract_aborts(
    recorder_mock: object,
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
) -> None:
    """The contract number is the stable entry identity."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_USERNAME: "other", CONF_PASSWORD: "secret", CONF_CONTRACT: "123456"},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_same_account_can_add_another_contract(
    recorder_mock: object,
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
) -> None:
    """A login may be reused for a separate contract entry."""
    config_entry.add_to_hass(hass)
    with patch(
        "custom_components.eem_online.config_flow_handler.config_flow.validate_connection",
        new_callable=AsyncMock,
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "123", CONF_PASSWORD: "secret", CONF_CONTRACT: "654321"},
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "654321"
    assert result["title"] == "EEM Online 654321"
    assert result["data"][CONF_CONTRACT] == "654321"


FLOW_ERROR_CASES = [
    (EemOnlineApiClientAuthenticationError, "invalid_auth"),
    (EemOnlineApiClientCommunicationError, "cannot_connect"),
    (EemOnlineApiClientError, "invalid_response"),
    (RuntimeError, "unknown"),
]


@pytest.mark.parametrize(("error_type", "translation_key"), FLOW_ERROR_CASES)
async def test_user_flow_reports_api_errors(
    recorder_mock: object,
    hass: HomeAssistant,
    error_type: type[Exception],
    translation_key: str,
) -> None:
    """Expected API failures return actionable form errors."""
    with patch(
        "custom_components.eem_online.config_flow_handler.config_flow.validate_connection",
        new_callable=AsyncMock,
        side_effect=[error_type("failed"), None],
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": translation_key}
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "456"


@pytest.mark.parametrize("source", [SOURCE_REAUTH, SOURCE_RECONFIGURE])
@pytest.mark.parametrize(("error_type", "translation_key"), FLOW_ERROR_CASES)
async def test_update_credentials_for_same_contract(
    recorder_mock: object,
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    source: str,
    error_type: type[Exception],
    translation_key: str,
    mock_setup_entry: AsyncMock,
) -> None:
    """Preserve the contract through a rejected and then successful credential update."""
    config_entry.add_to_hass(hass)
    step = "reauth_confirm" if source == SOURCE_REAUTH else "reconfigure"
    context = {"source": source, "entry_id": config_entry.entry_id, "unique_id": config_entry.unique_id}
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context=context, data=config_entry.data if source == SOURCE_REAUTH else None
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == step
    assert set(result["data_schema"].schema) == {CONF_USERNAME, CONF_PASSWORD}
    password_field = next(field for field in result["data_schema"].schema if field.schema == CONF_PASSWORD)
    assert not password_field.description

    with patch(
        "custom_components.eem_online.config_flow_handler.config_flow.validate_connection",
        side_effect=[error_type("failed"), None],
    ) as validate:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: "user", CONF_PASSWORD: "wrong"}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == step
        assert result["errors"] == {"base": translation_key}
        assert config_entry.data[CONF_USERNAME] == "123"
        assert config_entry.data[CONF_PASSWORD] == "secret"
        mock_setup_entry.assert_not_awaited()

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: " new-user ", CONF_PASSWORD: " new-secret "}
        )
        validate.assert_awaited_with(hass, "new-user", " new-secret ", "123456")
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == f"{source}_successful"
    assert hass.config_entries.async_entries(DOMAIN) == [config_entry]
    assert config_entry.unique_id == "123456"
    assert config_entry.data == {
        CONF_USERNAME: "new-user",
        CONF_PASSWORD: " new-secret ",
        CONF_CONTRACT: "123456",
    }
    mock_setup_entry.assert_awaited_once_with(hass, config_entry)


async def test_contract_validation_checks_the_summary_before_creating_an_entry(
    recorder_mock: object, hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Retry invalid input and a malformed response in the original form."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**USER_INPUT, CONF_CONTRACT: "invalid"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_CONTRACT: "invalid_contract"}
    assert aioclient_mock.call_count == 0

    login = f"{BASE_URL}/umbraco/surface/Auth/Auth"
    summary = f"{BASE_URL}/proxy.ashx?proxy-WS3BaseURL/api/sm/leituras/456/resumo/ultimasemana"
    aioclient_mock.post(login, text="first")
    aioclient_mock.get(summary, json={"consumos": "offline"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_response"}
    assert not hass.config_entries.async_entries(DOMAIN)

    aioclient_mock.clear_requests()
    aioclient_mock.post(login, text="second")
    aioclient_mock.get(summary, json={"consumos": []})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "456"
    assert result["data"] == {CONF_USERNAME: "123", CONF_PASSWORD: "secret", CONF_CONTRACT: "456"}
