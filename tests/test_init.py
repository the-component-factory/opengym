"""Tests for the openGym integration setup."""

from datetime import timedelta
from unittest.mock import AsyncMock

from aioopengym import (
    OpenGymAuthenticationError,
    OpenGymConnectionError,
    ProfileResponse,
)
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from . import setup_integration

TOTAL_WORKOUTS = "sensor.joost_total_workouts"


async def _poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(timedelta(minutes=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("mock_opengym_client")
async def test_setup_and_unload(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test setting up and unloading the integration."""
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


@pytest.mark.parametrize(
    ("method", "exception", "state"),
    [
        ("get_token_info", OpenGymConnectionError, ConfigEntryState.SETUP_RETRY),
        ("get_token_info", OpenGymAuthenticationError, ConfigEntryState.SETUP_ERROR),
        ("get_revision", OpenGymConnectionError, ConfigEntryState.SETUP_RETRY),
        ("get_profile", OpenGymAuthenticationError, ConfigEntryState.SETUP_ERROR),
    ],
)
async def test_setup_errors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_opengym_client: AsyncMock,
    method: str,
    exception: type[Exception],
    state: ConfigEntryState,
) -> None:
    """Test that setup fails when openGym fails."""
    getattr(mock_opengym_client, method).side_effect = exception
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is state


async def test_auth_failure_starts_reauth(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_opengym_client: AsyncMock,
) -> None:
    """Test that a rejected token starts the reauthentication flow."""
    mock_opengym_client.get_token_info.side_effect = OpenGymAuthenticationError
    await setup_integration(hass, mock_config_entry)
    flows = hass.config_entries.flow.async_progress()
    assert len(flows) == 1
    assert flows[0]["context"]["source"] == SOURCE_REAUTH


async def test_profile_read_only_when_revision_moves(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_opengym_client: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a poll reads the profile only after a write."""
    await setup_integration(hass, mock_config_entry)
    assert mock_opengym_client.get_profile.call_count == 1

    await _poll(hass, freezer)
    assert mock_opengym_client.get_profile.call_count == 1

    mock_opengym_client.get_revision.return_value = 43
    mock_opengym_client.get_profile.return_value = ProfileResponse(rev=43)
    await _poll(hass, freezer)
    assert mock_opengym_client.get_profile.call_count == 2
    assert hass.states.get(TOTAL_WORKOUTS).state == "0"


async def test_unavailable_when_offline(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_opengym_client: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that the entities are unavailable while openGym is offline."""
    await setup_integration(hass, mock_config_entry)
    mock_opengym_client.get_revision.side_effect = OpenGymConnectionError
    await _poll(hass, freezer)
    assert hass.states.get(TOTAL_WORKOUTS).state == STATE_UNAVAILABLE

    mock_opengym_client.get_revision.side_effect = None
    await _poll(hass, freezer)
    assert hass.states.get(TOTAL_WORKOUTS).state == "3"
