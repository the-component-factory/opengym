"""Tests for the openGym actions."""

from datetime import datetime
from unittest.mock import AsyncMock

from aioopengym import (
    OpenGymAuthenticationError,
    OpenGymConnectionError,
    OpenGymScopeError,
    ScopeLevel,
    TokenScopes,
)
from homeassistant.const import ATTR_CONFIG_ENTRY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util
import probatio
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.opengym.const import DOMAIN

from . import setup_integration

APPLY_SCOPES = TokenScopes(workouts=ScopeLevel.VIEW, bodyweight=ScopeLevel.APPLY)


@pytest.mark.parametrize("scopes", [APPLY_SCOPES])
@pytest.mark.freeze_time("2026-12-14 15:30:00+00:00")
async def test_log_weight(
    hass: HomeAssistant,
    mock_opengym_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test logging a weigh-in now, in the local time of Home Assistant."""
    await setup_integration(hass, mock_config_entry)
    mock_opengym_client.get_revision.reset_mock()

    await hass.services.async_call(
        DOMAIN,
        "log_weight",
        {ATTR_CONFIG_ENTRY_ID: mock_config_entry.entry_id, "weight": 80.4},
        blocking=True,
    )

    mock_opengym_client.add_weight.assert_awaited_once()
    weight, when = mock_opengym_client.add_weight.await_args.args
    assert weight == 80.4
    assert when == datetime(2026, 12, 14, 7, 30, tzinfo=dt_util.get_default_time_zone())
    assert when.utcoffset() == dt_util.now().utcoffset()
    mock_opengym_client.get_revision.assert_awaited_once()


@pytest.mark.parametrize("scopes", [APPLY_SCOPES])
async def test_log_weight_time(
    hass: HomeAssistant,
    mock_opengym_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test that a time without a time zone is the local time."""
    await setup_integration(hass, mock_config_entry)

    await hass.services.async_call(
        DOMAIN,
        "log_weight",
        {
            ATTR_CONFIG_ENTRY_ID: mock_config_entry.entry_id,
            "weight": "79.9",
            "time": "2026-12-13 07:05:00",
        },
        blocking=True,
    )

    weight, when = mock_opengym_client.add_weight.await_args.args
    assert weight == 79.9
    assert when == datetime(2026, 12, 13, 7, 5, tzinfo=dt_util.get_default_time_zone())


@pytest.mark.usefixtures("mock_opengym_client")
async def test_log_weight_view_scope(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that a token that may only see the body weight cannot log it."""
    await setup_integration(hass, mock_config_entry)

    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            "log_weight",
            {ATTR_CONFIG_ENTRY_ID: mock_config_entry.entry_id, "weight": 80.4},
            blocking=True,
        )
    assert exc_info.value.translation_key == "missing_bodyweight_scope"


@pytest.mark.parametrize("scopes", [APPLY_SCOPES])
@pytest.mark.parametrize(
    ("error", "exception", "translation_key"),
    [
        (OpenGymScopeError, ServiceValidationError, "missing_bodyweight_scope"),
        (OpenGymAuthenticationError, HomeAssistantError, "invalid_auth"),
        (OpenGymConnectionError, HomeAssistantError, "log_weight_failed"),
    ],
)
async def test_log_weight_errors(
    hass: HomeAssistant,
    mock_opengym_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    error: type[Exception],
    exception: type[Exception],
    translation_key: str,
) -> None:
    """Test the errors of the openGym server."""
    await setup_integration(hass, mock_config_entry)
    mock_opengym_client.add_weight.side_effect = error

    with pytest.raises(exception) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            "log_weight",
            {ATTR_CONFIG_ENTRY_ID: mock_config_entry.entry_id, "weight": 80.4},
            blocking=True,
        )
    assert exc_info.value.translation_key == translation_key


@pytest.mark.usefixtures("mock_opengym_client")
async def test_log_weight_invalid_weight(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that the weight must be more than 0."""
    await setup_integration(hass, mock_config_entry)

    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "log_weight",
            {ATTR_CONFIG_ENTRY_ID: mock_config_entry.entry_id, "weight": 0},
            blocking=True,
        )


@pytest.mark.usefixtures("mock_opengym_client")
async def test_log_weight_entry_not_loaded(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test that the profile must be loaded."""
    await setup_integration(hass, mock_config_entry)
    await hass.config_entries.async_unload(mock_config_entry.entry_id)

    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            "log_weight",
            {ATTR_CONFIG_ENTRY_ID: mock_config_entry.entry_id, "weight": 80.4},
            blocking=True,
        )
    assert exc_info.value.translation_key == "service_config_entry_not_loaded"
