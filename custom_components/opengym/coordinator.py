"""Data update coordinator for the openGym integration."""

from datetime import timedelta

from aioopengym import (
    OpenGymAuthenticationError,
    OpenGymClient,
    OpenGymError,
    Profile,
    TokenInfo,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, LOGGER

type OpenGymConfigEntry = ConfigEntry[OpenGymCoordinator]


class OpenGymCoordinator(DataUpdateCoordinator[Profile]):
    """Poll the profile that the API token may read."""

    config_entry: OpenGymConfigEntry
    token_info: TokenInfo

    def __init__(
        self, hass: HomeAssistant, entry: OpenGymConfigEntry, client: OpenGymClient
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            # A token may read 120 times a minute. Workouts and weigh-ins change
            # a few times a day, so every 5 minutes is enough.
            update_interval=timedelta(minutes=5),
        )
        self.client = client
        self._revision: int | None = None

    async def _async_setup(self) -> None:
        try:
            self.token_info = await self.client.get_token_info()
        except OpenGymAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except OpenGymError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="update_failed"
            ) from err

    async def _async_update_data(self) -> Profile:
        try:
            # The profile holds the whole workout history. Read it only when
            # the revision moved, because the revision is a few bytes.
            revision = await self.client.get_revision()
            if revision == self._revision:
                return self.data
            response = await self.client.get_profile()
        except OpenGymAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except OpenGymError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="update_failed"
            ) from err
        self._revision = response.rev
        # The state is empty until a device synced the profile for the first time.
        return response.state or Profile()
