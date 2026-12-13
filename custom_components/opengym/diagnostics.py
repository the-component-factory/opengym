"""Diagnostics support for the openGym integration."""

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant

from .coordinator import OpenGymConfigEntry

TO_REDACT = {CONF_API_TOKEN, CONF_URL, "name", "user_id"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: OpenGymConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry.

    The profile holds health data, so only its shape goes in, not the values.
    """
    coordinator = entry.runtime_data
    profile = coordinator.data
    return {
        "entry_data": async_redact_data(entry.data, TO_REDACT),
        "token_info": async_redact_data(asdict(coordinator.token_info), TO_REDACT),
        "profile": {
            "unit": profile.unit,
            "weight_entries": (
                None if profile.bodyweight is None else len(profile.bodyweight)
            ),
            "has_target_weight": profile.target_weight is not None,
            "workouts": None if profile.workouts is None else len(profile.workouts),
        },
    }
