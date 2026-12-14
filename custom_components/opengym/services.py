"""Actions for the openGym integration."""

from datetime import datetime

from aioopengym import (
    OpenGymAuthenticationError,
    OpenGymError,
    OpenGymScopeError,
    ScopeLevel,
)
from homeassistant.const import ATTR_CONFIG_ENTRY_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, service
from homeassistant.util import dt as dt_util
import probatio

from .const import DOMAIN
from .coordinator import OpenGymConfigEntry

SERVICE_LOG_WEIGHT = "log_weight"
ATTR_WEIGHT = "weight"
ATTR_TIME = "time"

LOG_WEIGHT_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        probatio.Required(ATTR_WEIGHT): probatio.All(
            probatio.Coerce(float), probatio.Range(min=0, min_included=False)
        ),
        probatio.Optional(ATTR_TIME): cv.datetime,
    }
)


async def _async_log_weight(call: ServiceCall) -> None:
    entry: OpenGymConfigEntry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
    )
    coordinator = entry.runtime_data
    if coordinator.token_info.token.scopes.bodyweight is not ScopeLevel.APPLY:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="missing_bodyweight_scope"
        )
    when: datetime = call.data.get(ATTR_TIME, dt_util.now())
    # The date picker gives the local time without a time zone. openGym stores
    # the local date and time of the reading.
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt_util.get_default_time_zone())
    try:
        await coordinator.client.add_weight(
            call.data[ATTR_WEIGHT], dt_util.as_local(when)
        )
    except OpenGymScopeError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="missing_bodyweight_scope"
        ) from err
    except OpenGymAuthenticationError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="invalid_auth"
        ) from err
    except OpenGymError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="log_weight_failed"
        ) from err
    await coordinator.async_request_refresh()


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions of openGym."""
    hass.services.async_register(
        DOMAIN, SERVICE_LOG_WEIGHT, _async_log_weight, schema=LOG_WEIGHT_SCHEMA
    )
