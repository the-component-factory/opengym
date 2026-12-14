# openGym for Home Assistant

A Home Assistant custom integration for [openGym](https://github.com/DuarteSantos8/openGym), the self-hosted gym and body-weight tracker.

## Features

Each openGym profile is one service in Home Assistant, with these sensors:

- **Weight**: the body weight of the latest weigh-in.
- **Goal weight**: the goal weight you set in openGym.
- **Last workout**: when the last finished workout ended.
- **Last workout duration**: the time from the start to the end of the last workout, in minutes. It is unknown for an imported workout without a duration.
- **Last workout volume**: the volume that openGym calculated for the last workout (weight × reps of the checked sets).
- **Last workout personal records**: the number of personal records set in the last workout.
- **Workouts this week** and **Volume this week**: the workouts and their total volume from the start of the week up to today. The start of the week is the week start setting of openGym (Monday, Sunday or Saturday).
- **Workouts in the last 7 days**: the number of workouts from 6 days ago up to today.
- **Total workouts**: the number of workouts in the history.
- **API token expiry**: when the API token expires. This is a diagnostic sensor.

Each profile also has a **Workouts** calendar:

- Past days show the workouts you did. A workout with a start and end time is a timed event. An imported workout without a duration is an all-day event.
- Today and later days show the routines of your plan as all-day events, until you do a workout on that day. A day you set to rest has no event.
- The calendar state is on while an event runs, so it is on all day on a planned training day.

Weights use the unit of the openGym profile (kg or lb). openGym dates workouts and weigh-ins in the local time of your phone. A workout or weigh-in dated after today, for example from a device with a wrong clock, does not count.

The **Log weight** action adds a weigh-in to the profile, for example from a smart scale. See [Actions](#actions).

The integration adds only the sensors that the API token can see. A token that can see only body weight gives the weight sensors and no workout sensors.

The integration polls openGym every 5 minutes. Each poll reads the revision of the profile, which is small. It reads the full profile only when the revision changed.

## Requirements

- An openGym server with API tokens on. This is the default (`API_TOKENS=on`).
- An API token with **See** (or **Change directly**) for **Workouts**, **Body weight** or both. For planned sessions in the calendar, also give it **See** for **Plans & routines**. For the **Log weight** action, give it **Change directly** for **Body weight**. The integration writes nothing else.

### Make an API token

1. In openGym, go to **Settings** > **Integrations** > **API tokens** and select **New token**.
2. Give the token a name, for example "Home Assistant".
3. Set **Workouts**, **Plans & routines** and **Body weight** to **See**. To log weigh-ins from Home Assistant, set **Body weight** to **Change directly**. Leave the other categories **Off**.
4. Choose how long the token is valid. When it expires, Home Assistant asks for a new token.
5. Copy the token. openGym shows it only once.

## Installation

### Marketplace

1. In Home Assistant, go to **Settings** > **Marketplace**.
2. Add `https://github.com/the-component-factory/opengym` as a custom repository with the type **Integration**.
3. Install **openGym**.

### Manual

Copy `custom_components/opengym` into the `custom_components` folder of your Home Assistant configuration. Then restart Home Assistant.

## Configuration

Go to **Settings** > **Devices & services** > **Add integration** and select **openGym**. Enter:

- **URL**: the address you open openGym on, for example `https://gym.example.com`.
- **API token**: the token from openGym. It starts with `ogt_`.
- **Connection settings** > **Verify SSL certificate**: turn this off only if openGym uses a self-signed certificate.

To add more profiles, make a token in each profile and add the integration again.

To change the URL later, select the three dots next to the entry, and then select **Reconfigure**.

## Actions

### Log weight

The `opengym.log_weight` action adds a weigh-in to an openGym profile. The API token needs **Change directly** for **Body weight**.

| Field | Required | Description |
| --- | --- | --- |
| `config_entry_id` | Yes | The openGym profile. |
| `weight` | Yes | The body weight, in the unit of the profile (kg or lb). |
| `time` | No | The time of the weigh-in. The default is now. |

The weigh-in shows in openGym like one you enter in the app. A second weigh-in at the same time on the same day replaces the first. When a day has more weigh-ins, the **Daily value** setting of openGym picks the day's weight.

## Use cases

- Show your weight trend and your goal weight on a dashboard.
- Get a reminder when you did not train for some days.
- Turn on the gym playlist or the garage heater on a planned training day, with the calendar state.
- Log the weight of a smart scale in openGym.
- Celebrate a finished workout, for example with a light scene or a notification.
- Get a warning before the API token expires.

## Examples

The entity IDs below are for a profile with the name "Joost". Your entity IDs use the name of your profile.

### Remind me when I did not train for 3 days

```yaml
automation:
  - alias: "Gym reminder"
    triggers:
      - trigger: time
        at: "18:00:00"
    conditions:
      - condition: template
        value_template: >
          {{ now() - as_datetime(states('sensor.joost_last_workout')) > timedelta(days=3) }}
    actions:
      - action: notify.mobile_app_phone
        data:
          message: "You did not train for 3 days."
```

### Log the weight of a smart scale

```yaml
automation:
  - alias: "Log weight in openGym"
    triggers:
      - trigger: state
        entity_id: sensor.bathroom_scale_weight
    conditions:
      - condition: template
        value_template: "{{ trigger.to_state.state | is_number }}"
    actions:
      - action: opengym.log_weight
        data:
          config_entry_id: YOUR_CONFIG_ENTRY_ID
          weight: "{{ trigger.to_state.state | float }}"
```

Select the profile in the action editor to fill in the config entry ID.

### Warn before the API token expires

```yaml
automation:
  - alias: "openGym token expires soon"
    triggers:
      - trigger: time
        at: "09:00:00"
    conditions:
      - condition: template
        value_template: >
          {{ as_datetime(states('sensor.joost_api_token_expiry')) - now() < timedelta(days=7) }}
    actions:
      - action: notify.mobile_app_phone
        data:
          message: "The openGym API token of Home Assistant expires in less than 7 days."
```

## Limitations

- The calendar shows planned sessions only for the weekly plan. When a coach week, a rotation or a programme queue decides the order of your sessions, the calendar shows only the workouts you did. That order depends on your past workouts, and openGym does not give it through the API.
- The calendar does not show the exercises of a routine. The API gives exercise IDs from the openGym exercise library, not their names.
- The integration does not log workouts.
- Body measurements and notes are not supported.
- openGym gives a sensor value only after a device synced the profile. Until then, the sensors are unknown.

## Troubleshooting

### Failed to connect

Check that Home Assistant can reach the URL. Open the URL from a browser on the same network. If openGym runs behind a reverse proxy with its own login, exclude `/api/` from that login, or the proxy blocks the token.

### Invalid authentication

openGym does not accept the token. A token stops working when it expires, when you revoke it, when you sign out everywhere or change your password, or when an admin disables the account. Make a new token.

### The token cannot see workouts or body weight

The token has **Off** for both **Workouts** and **Body weight**. Make a token with **See** for at least one of them.

### A sensor is missing

The integration adds only the sensors that the token can see. Make a new token with the categories you want. Then revoke the old token in openGym. Home Assistant then asks for a new token. Enter the new token.

### The sensors are unavailable

openGym is offline, or the token used its request budget. A token may read 120 times a minute, and the integration uses far less. Other programs that use the same token count too. Give each program its own token.

## Removal

1. Go to **Settings** > **Devices & services** and select **openGym**.
2. Select the three dots next to the profile, and then select **Delete**.
3. Optional: to remove the integration files, go to **Settings** > **Marketplace**, open **openGym**, and select **Remove**. Then restart Home Assistant.
4. In openGym, go to **Settings** > **Integrations** > **API tokens** and revoke the token of Home Assistant.
