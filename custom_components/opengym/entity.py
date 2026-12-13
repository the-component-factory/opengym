"""Base entity for the openGym integration."""

from homeassistant.const import CONF_URL
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import OpenGymCoordinator


class OpenGymEntity(CoordinatorEntity[OpenGymCoordinator]):
    """Base class for openGym entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: OpenGymCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        user = coordinator.token_info.user
        self._attr_unique_id = f"{user.user_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, user.user_id)},
            entry_type=DeviceEntryType.SERVICE,
            name=user.name or "openGym",
            manufacturer="openGym",
            configuration_url=coordinator.config_entry.data[CONF_URL],
        )
