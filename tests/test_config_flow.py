"""Tests for the openGym config flow."""

from unittest.mock import AsyncMock

from aioopengym import (
    OpenGymAuthenticationError,
    OpenGymConnectionError,
    OpenGymError,
    TokenInfo,
    TokenScopes,
    User,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.opengym.const import CONF_CONNECTION_SETTINGS, DOMAIN

from .conftest import TOKEN, URL, USER_ID

USER_INPUT = {
    CONF_URL: URL,
    CONF_API_TOKEN: TOKEN,
    CONF_CONNECTION_SETTINGS: {CONF_VERIFY_SSL: False},
}


@pytest.mark.usefixtures("mock_setup_entry", "mock_opengym_client")
async def test_full_flow(hass: HomeAssistant) -> None:
    """Test the full user flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Joost"
    assert result["result"].unique_id == USER_ID
    assert result["data"] == {
        CONF_URL: URL,
        CONF_API_TOKEN: TOKEN,
        CONF_VERIFY_SSL: False,
    }


@pytest.mark.usefixtures("mock_setup_entry")
async def test_profile_without_name(
    hass: HomeAssistant, mock_opengym_client: AsyncMock, token_info: TokenInfo
) -> None:
    """Test that a profile without a name gets a default title."""
    mock_opengym_client.get_token_info.return_value = TokenInfo(
        user=User(user_id=USER_ID, name=""), token=token_info.token
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "openGym"


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (OpenGymAuthenticationError, "invalid_auth"),
        (OpenGymConnectionError, "cannot_connect"),
        (OpenGymError, "unknown"),
    ],
)
@pytest.mark.usefixtures("mock_setup_entry")
async def test_errors(
    hass: HomeAssistant,
    mock_opengym_client: AsyncMock,
    side_effect: type[Exception],
    error: str,
) -> None:
    """Test the errors of the user step and that the flow recovers."""
    mock_opengym_client.get_token_info.side_effect = side_effect
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    mock_opengym_client.get_token_info.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("scopes", [TokenScopes()])
@pytest.mark.usefixtures("mock_setup_entry", "mock_opengym_client")
async def test_missing_scopes(hass: HomeAssistant) -> None:
    """Test a token that can see neither workouts nor body weight."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "missing_scopes"}


@pytest.mark.usefixtures("mock_setup_entry", "mock_opengym_client")
async def test_already_configured(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that a profile can be added once."""
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_opengym_client: AsyncMock,
) -> None:
    """Test the reauthentication flow."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    mock_opengym_client.get_token_info.side_effect = OpenGymAuthenticationError
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_TOKEN: "ogt_new"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    mock_opengym_client.get_token_info.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_TOKEN: "ogt_new"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data[CONF_API_TOKEN] == "ogt_new"


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_other_profile(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_opengym_client: AsyncMock,
    token_info: TokenInfo,
) -> None:
    """Test that reauthentication refuses a token of another profile."""
    mock_config_entry.add_to_hass(hass)
    mock_opengym_client.get_token_info.return_value = TokenInfo(
        user=User(user_id="u_other", name="Other"), token=token_info.token
    )
    result = await mock_config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_TOKEN: "ogt_new"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert mock_config_entry.data[CONF_API_TOKEN] == TOKEN


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_opengym_client: AsyncMock,
) -> None:
    """Test the reconfigure flow."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    new_input = {
        CONF_URL: "https://new.example.com",
        CONF_CONNECTION_SETTINGS: {CONF_VERIFY_SSL: False},
    }
    mock_opengym_client.get_token_info.side_effect = OpenGymConnectionError
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], new_input
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}

    mock_opengym_client.get_token_info.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], new_input
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {
        CONF_URL: "https://new.example.com",
        CONF_API_TOKEN: TOKEN,
        CONF_VERIFY_SSL: False,
    }
