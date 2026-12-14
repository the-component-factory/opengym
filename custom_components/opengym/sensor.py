"""Sensor platform for the openGym integration."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from aioopengym import Profile, ScopeLevel, TokenScopes, WeightUnit
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfMass, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from .coordinator import OpenGymConfigEntry, OpenGymCoordinator
from .entity import OpenGymEntity

# The coordinator does all updates.
PARALLEL_UPDATES = 0

WEIGHT_UNITS = {
    WeightUnit.KILOGRAMS: UnitOfMass.KILOGRAMS,
    WeightUnit.POUNDS: UnitOfMass.POUNDS,
}


def _today() -> date:
    # openGym dates a workout or weigh-in in the local time of the device.
    return dt_util.now().date()


def _last_workout_end(profile: Profile) -> datetime | None:
    if (workout := profile.last_workout(_today())) is None:
        return None
    return workout.end or workout.start


def _last_workout_duration(profile: Profile) -> float | None:
    workout = profile.last_workout(_today())
    if workout is None or (duration := workout.duration) is None:
        return None
    return duration.total_seconds() / 60


def _last_workout_volume(profile: Profile) -> float | None:
    if (workout := profile.last_workout(_today())) is None:
        return None
    return workout.volume


def _last_workout_personal_records(profile: Profile) -> int | None:
    if (workout := profile.last_workout(_today())) is None:
        return None
    return len(workout.personal_records)


def _volume_this_week(profile: Profile) -> float:
    return sum(
        workout.volume
        for workout in profile.workouts_this_week(_today())
        if workout.volume is not None
    )


def _weight(profile: Profile) -> float | None:
    if (entry := profile.latest_weight(_today())) is None:
        return None
    return entry.weight


@dataclass(frozen=True, kw_only=True)
class OpenGymSensorEntityDescription(SensorEntityDescription):
    """Describes an openGym sensor."""

    value_fn: Callable[[Profile], StateType | datetime]
    # The token scope that the sensor reads. The profile lacks the data of a
    # scope that the token may not read.
    scope_fn: Callable[[TokenScopes], ScopeLevel]
    has_weight_unit: bool = False


SENSORS: tuple[OpenGymSensorEntityDescription, ...] = (
    OpenGymSensorEntityDescription(
        key="weight",
        translation_key="weight",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        has_weight_unit=True,
        scope_fn=lambda scopes: scopes.bodyweight,
        value_fn=_weight,
    ),
    OpenGymSensorEntityDescription(
        key="goal_weight",
        translation_key="goal_weight",
        device_class=SensorDeviceClass.WEIGHT,
        suggested_display_precision=1,
        has_weight_unit=True,
        scope_fn=lambda scopes: scopes.bodyweight,
        value_fn=lambda profile: profile.target_weight,
    ),
    OpenGymSensorEntityDescription(
        key="last_workout",
        translation_key="last_workout",
        device_class=SensorDeviceClass.TIMESTAMP,
        scope_fn=lambda scopes: scopes.workouts,
        value_fn=_last_workout_end,
    ),
    OpenGymSensorEntityDescription(
        key="last_workout_duration",
        translation_key="last_workout_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        scope_fn=lambda scopes: scopes.workouts,
        value_fn=_last_workout_duration,
    ),
    OpenGymSensorEntityDescription(
        key="last_workout_volume",
        translation_key="last_workout_volume",
        device_class=SensorDeviceClass.WEIGHT,
        suggested_display_precision=0,
        has_weight_unit=True,
        scope_fn=lambda scopes: scopes.workouts,
        value_fn=_last_workout_volume,
    ),
    OpenGymSensorEntityDescription(
        key="last_workout_personal_records",
        translation_key="last_workout_personal_records",
        scope_fn=lambda scopes: scopes.workouts,
        value_fn=_last_workout_personal_records,
    ),
    OpenGymSensorEntityDescription(
        key="workouts_this_week",
        translation_key="workouts_this_week",
        state_class=SensorStateClass.MEASUREMENT,
        scope_fn=lambda scopes: scopes.workouts,
        value_fn=lambda profile: len(profile.workouts_this_week(_today())),
    ),
    OpenGymSensorEntityDescription(
        key="volume_this_week",
        translation_key="volume_this_week",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        has_weight_unit=True,
        scope_fn=lambda scopes: scopes.workouts,
        value_fn=_volume_this_week,
    ),
    OpenGymSensorEntityDescription(
        key="workouts_last_7_days",
        translation_key="workouts_last_7_days",
        state_class=SensorStateClass.MEASUREMENT,
        scope_fn=lambda scopes: scopes.workouts,
        value_fn=lambda profile: profile.workout_count(7, _today()),
    ),
    OpenGymSensorEntityDescription(
        key="total_workouts",
        translation_key="total_workouts",
        state_class=SensorStateClass.TOTAL,
        scope_fn=lambda scopes: scopes.workouts,
        value_fn=lambda profile: len(profile.workouts or []),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenGymConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the openGym sensors."""
    coordinator = entry.runtime_data
    scopes = coordinator.token_info.token.scopes
    entities: list[SensorEntity] = [
        OpenGymSensor(coordinator, description)
        for description in SENSORS
        if description.scope_fn(scopes) is not ScopeLevel.OFF
    ]
    entities.append(OpenGymTokenExpirySensor(coordinator))
    async_add_entities(entities)


class OpenGymSensor(OpenGymEntity, SensorEntity):
    """A sensor for a value of the openGym profile."""

    entity_description: OpenGymSensorEntityDescription

    def __init__(
        self,
        coordinator: OpenGymCoordinator,
        description: OpenGymSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> StateType | datetime:
        """Return the value of the sensor."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return the weight unit of the profile for weight sensors."""
        if self.entity_description.has_weight_unit:
            return WEIGHT_UNITS[self.coordinator.data.unit]
        return self.entity_description.native_unit_of_measurement


class OpenGymTokenExpirySensor(OpenGymEntity, SensorEntity):
    """Shows when the API token expires.

    openGym tokens expire after 7 to 365 days. The entry then needs a new token.
    """

    _attr_translation_key = "token_expiry"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: OpenGymCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "token_expiry")

    @property
    def native_value(self) -> datetime | None:
        """Return the expiry of the token, or None if it runs until revoked."""
        return self.coordinator.token_info.token.expires
