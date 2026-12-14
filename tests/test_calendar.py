"""Tests for the openGym calendar."""

from datetime import UTC, date, datetime
from http import HTTPStatus
from unittest.mock import patch

from aioopengym import Profile, ScopeLevel, TokenScopes, Workout
from homeassistant.const import STATE_OFF, STATE_ON, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from pytest_homeassistant.typing import ClientSessionGenerator
from syrupy.assertion import SnapshotAssertion

from . import setup_integration

ENTITY_ID = "calendar.joost_workouts"

# Sunday 13 December 2026, in the time zone of the tests (US/Pacific).
pytestmark = pytest.mark.freeze_time("2026-12-13 20:00:00+00:00")


@pytest.mark.usefixtures("mock_opengym_client")
async def test_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
) -> None:
    """Test the calendar entity. The next event is Monday's push session."""
    with patch("custom_components.opengym.PLATFORMS", [Platform.CALENDAR]):
        await setup_integration(hass, mock_config_entry)
    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


@pytest.mark.usefixtures("mock_opengym_client")
async def test_get_events(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    hass_client: ClientSessionGenerator,
) -> None:
    """Test past workouts and planned sessions from today on."""
    await setup_integration(hass, mock_config_entry)
    client = await hass_client()
    response = await client.get(
        f"/api/calendars/{ENTITY_ID}",
        params={
            "start": "2026-12-06T00:00:00-08:00",
            "end": "2026-12-20T00:00:00-08:00",
        },
    )
    assert response.status == HTTPStatus.OK
    events = await response.json()
    assert [(event["summary"], event["start"]) for event in events] == [
        ("Pull", {"dateTime": "2026-12-06T01:00:00-08:00"}),
        ("Push", {"dateTime": "2026-12-10T01:00:00-08:00"}),
        ("Push", {"date": "2026-12-14"}),
        ("Pull", {"date": "2026-12-16"}),
    ]


@pytest.mark.parametrize(
    "profile",
    [
        Profile(
            workouts=[
                Workout(
                    workout_id="w_today",
                    date=date(2026, 12, 13),
                    start=datetime(2026, 12, 13, 17, 0, tzinfo=UTC),
                    end=datetime(2026, 12, 13, 17, 0, tzinfo=UTC),
                )
            ],
            routines=[],
            week={"0": ["r_gone"]},
        )
    ],
)
@pytest.mark.usefixtures("mock_opengym_client")
async def test_workout_today_without_duration(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that a workout without a duration is an all-day event."""
    await setup_integration(hass, mock_config_entry)
    state = hass.states.get(ENTITY_ID)
    assert state.state == STATE_ON
    assert state.attributes["message"] == "Workout"
    assert state.attributes["all_day"] is True


@pytest.mark.parametrize("profile", [Profile(workouts=[], routines=[], week={})])
@pytest.mark.usefixtures("mock_opengym_client")
async def test_no_events(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test a profile without workouts and without a plan."""
    await setup_integration(hass, mock_config_entry)
    assert hass.states.get(ENTITY_ID).state == STATE_OFF


@pytest.mark.parametrize("scopes", [TokenScopes(bodyweight=ScopeLevel.VIEW)])
@pytest.mark.usefixtures("mock_opengym_client")
async def test_no_calendar_without_scope(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test that a token without workouts and plans gets no calendar."""
    await setup_integration(hass, mock_config_entry)
    assert hass.states.get(ENTITY_ID) is None
