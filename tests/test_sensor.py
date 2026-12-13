"""Tests for the openGym sensors."""

from datetime import date
from unittest.mock import AsyncMock, patch

from aioopengym import Profile, ScopeLevel, TokenScopes, WeightUnit, Workout
from homeassistant.const import STATE_UNKNOWN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from . import setup_integration

pytestmark = pytest.mark.freeze_time("2026-12-13 12:00:00+00:00")


@pytest.mark.usefixtures("mock_opengym_client")
async def test_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
) -> None:
    """Test the sensor entities."""
    with patch("custom_components.opengym.PLATFORMS", [Platform.SENSOR]):
        await setup_integration(hass, mock_config_entry)
    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


@pytest.mark.parametrize(
    ("scopes", "expected"),
    [
        (
            TokenScopes(bodyweight=ScopeLevel.APPLY),
            {"weight", "goal_weight", "api_token_expiry"},
        ),
        (
            TokenScopes(workouts=ScopeLevel.VIEW),
            {
                "last_workout",
                "last_workout_duration",
                "last_workout_volume",
                "workouts_in_the_last_7_days",
                "total_workouts",
                "api_token_expiry",
            },
        ),
    ],
)
@pytest.mark.usefixtures("mock_opengym_client")
async def test_entities_follow_scopes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    expected: set[str],
) -> None:
    """Test that only the sensors of the token's scopes are added."""
    await setup_integration(hass, mock_config_entry)
    entities = er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )
    assert {entity.entity_id.removeprefix("sensor.joost_") for entity in entities} == (
        expected
    )


@pytest.mark.parametrize(
    "profile",
    [
        Profile(
            unit=WeightUnit.POUNDS,
            bodyweight=[],
            workouts=[Workout(date=date(2026, 12, 12))],
        )
    ],
)
@pytest.mark.usefixtures("mock_opengym_client")
async def test_missing_values(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test a profile without weigh-ins and a workout without times."""
    await setup_integration(hass, mock_config_entry)
    for key in ("weight", "goal_weight", "last_workout", "last_workout_duration"):
        assert hass.states.get(f"sensor.joost_{key}").state == STATE_UNKNOWN
    volume = hass.states.get("sensor.joost_last_workout_volume")
    assert volume.state == STATE_UNKNOWN
    assert volume.attributes["unit_of_measurement"] == "lb"
    assert hass.states.get("sensor.joost_workouts_in_the_last_7_days").state == "1"


@pytest.mark.parametrize("profile", [Profile(bodyweight=[], workouts=[])])
async def test_no_workouts(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_opengym_client: AsyncMock,
) -> None:
    """Test a profile without workouts."""
    await setup_integration(hass, mock_config_entry)
    for key in ("last_workout", "last_workout_duration", "last_workout_volume"):
        assert hass.states.get(f"sensor.joost_{key}").state == STATE_UNKNOWN
    assert hass.states.get("sensor.joost_total_workouts").state == "0"
