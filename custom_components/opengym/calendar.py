"""Calendar platform for the openGym integration."""

from datetime import date, datetime, timedelta

from aioopengym import Profile, ScopeLevel, Workout
from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import OpenGymConfigEntry, OpenGymCoordinator
from .entity import OpenGymEntity

# The coordinator does all updates.
PARALLEL_UPDATES = 0

# The weekly plan repeats, so the next session is at most a week away.
UPCOMING_DAYS = 8


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenGymConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the openGym calendar."""
    coordinator = entry.runtime_data
    scopes = coordinator.token_info.token.scopes
    if scopes.workouts is ScopeLevel.OFF and scopes.plans is ScopeLevel.OFF:
        return
    async_add_entities([OpenGymCalendar(coordinator)])


def _workout_event(workout: Workout) -> CalendarEvent:
    summary = workout.name or "Workout"
    if workout.duration is not None and workout.start and workout.end:
        return CalendarEvent(
            start=workout.start,
            end=workout.end,
            summary=summary,
            uid=workout.workout_id,
        )
    # An imported workout without a duration has no reliable time of day.
    return CalendarEvent(
        start=workout.date,
        end=workout.date + timedelta(days=1),
        summary=summary,
        uid=workout.workout_id,
    )


def _events(
    profile: Profile, first: date, last: date, today: date
) -> list[CalendarEvent]:
    """Return the events from the first to the last day, both included.

    A past day shows the workouts done on it. Today and later days show the
    planned routines, unless a workout is already done on that day.
    """
    events: list[CalendarEvent] = []
    day = first
    while day <= last:
        done = [workout for workout in profile.workouts or [] if workout.date == day]
        if done:
            events.extend(_workout_event(workout) for workout in done)
        elif day >= today:
            events.extend(
                CalendarEvent(
                    start=day,
                    end=day + timedelta(days=1),
                    summary=routine.name,
                    uid=f"{day.isoformat()}_{routine.routine_id}",
                )
                for routine in profile.planned_routines(day) or []
            )
        day += timedelta(days=1)
    return events


class OpenGymCalendar(OpenGymEntity, CalendarEntity):
    """The finished workouts and the planned sessions of a profile."""

    _attr_translation_key = "workouts"

    def __init__(self, coordinator: OpenGymCoordinator) -> None:
        """Initialize the calendar."""
        super().__init__(coordinator, "workouts")

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next event."""
        now = dt_util.now()
        today = now.date()
        events = _events(
            self.coordinator.data, today, today + timedelta(days=UPCOMING_DAYS), today
        )
        return next((event for event in events if event.end_datetime_local > now), None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the events in a time range."""
        events = _events(
            self.coordinator.data,
            dt_util.as_local(start_date).date(),
            dt_util.as_local(end_date).date(),
            dt_util.now().date(),
        )
        return [
            event
            for event in events
            if event.end_datetime_local > start_date
            and event.start_datetime_local < end_date
        ]
