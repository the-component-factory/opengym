"""The openGym integration."""

from collections.abc import Mapping
from typing import Any

from aioopengym import OpenGymClient
from homeassistant.const import CONF_API_TOKEN, CONF_URL, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .coordinator import OpenGymConfigEntry, OpenGymCoordinator
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.CALENDAR, Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the openGym actions."""
    async_setup_services(hass)
    return True


def create_client(hass: HomeAssistant, data: Mapping[str, Any]) -> OpenGymClient:
    """Create an openGym client from config entry data."""
    return OpenGymClient(
        data[CONF_URL],
        data[CONF_API_TOKEN],
        session=async_get_clientsession(hass, verify_ssl=data[CONF_VERIFY_SSL]),
    )


async def async_setup_entry(hass: HomeAssistant, entry: OpenGymConfigEntry) -> bool:
    """Set up openGym from a config entry."""
    coordinator = OpenGymCoordinator(hass, entry, create_client(hass, entry.data))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: OpenGymConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
