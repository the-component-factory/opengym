"""Fixtures for the openGym integration tests."""

from collections.abc import Generator
from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, patch

from aioopengym import (
    Profile,
    ProfileResponse,
    Routine,
    ScopeLevel,
    Token,
    TokenInfo,
    TokenScopes,
    User,
    WeightEntry,
    WeightUnit,
    Workout,
)
from homeassistant.const import CONF_API_TOKEN, CONF_URL, CONF_VERIFY_SSL
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.opengym.const import DOMAIN

USER_ID = "u_3f9a1c2b"
URL = "https://gym.example.com"
TOKEN = "ogt_token"


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Override async_setup_entry."""
    with patch(
        "custom_components.opengym.async_setup_entry", return_value=True
    ) as mock_setup:
        yield mock_setup


@pytest.fixture
def scopes() -> TokenScopes:
    """Return the scopes of the API token. Parametrize to change them."""
    return TokenScopes(workouts=ScopeLevel.VIEW, bodyweight=ScopeLevel.VIEW)


@pytest.fixture
def token_info(scopes: TokenScopes) -> TokenInfo:
    """Return the token info."""
    return TokenInfo(
        user=User(user_id=USER_ID, name="Joost"),
        token=Token(
            token_id="t_8d2e4f6a1b3c",
            name="Home Assistant",
            scopes=scopes,
            expires=datetime(2027, 3, 13, 12, 0, tzinfo=UTC),
        ),
    )


@pytest.fixture
def profile() -> Profile:
    """Return the profile."""
    return Profile(
        unit=WeightUnit.KILOGRAMS,
        target_weight=78.5,
        bodyweight=[
            WeightEntry(date=date(2026, 12, 1), weight=81.2),
            WeightEntry(date=date(2026, 12, 12), weight=80.1),
        ],
        workouts=[
            Workout(
                workout_id="w_a1",
                date=date(2026, 12, 6),
                name="Pull",
                start=datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
                end=datetime(2026, 12, 6, 10, 5, tzinfo=UTC),
                volume=8120,
            ),
            Workout(
                workout_id="w_a2",
                date=date(2026, 12, 10),
                name="Push",
                start=datetime(2026, 12, 10, 9, 0, tzinfo=UTC),
                end=datetime(2026, 12, 10, 10, 5, tzinfo=UTC),
                volume=9450.5,
                personal_records=["0025"],
            ),
            Workout(workout_id="w_a3", date=date(2026, 11, 20)),
        ],
        routines=[
            Routine(routine_id="r_push", name="Push"),
            Routine(routine_id="r_pull", name="Pull"),
        ],
        week={"1": ["r_push"], "3": ["r_pull"], "5": ["r_push"]},
        day_plan={"2026-12-18": "rest"},
    )


@pytest.fixture
def mock_opengym_client(
    token_info: TokenInfo, profile: Profile
) -> Generator[AsyncMock]:
    """Mock the openGym client."""
    with patch("custom_components.opengym.OpenGymClient", autospec=True) as mock_client:
        client = mock_client.return_value
        client.get_token_info.return_value = token_info
        client.get_revision.return_value = 42
        client.get_profile.return_value = ProfileResponse(rev=42, state=profile)
        yield client


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return an openGym config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Joost",
        unique_id=USER_ID,
        data={CONF_URL: URL, CONF_API_TOKEN: TOKEN, CONF_VERIFY_SSL: True},
    )
