"""The apps an athlete can log strength training in, and what the coach is
told about each.

A plan's strength sessions are done in another app, most often Hevy, which
writes each session to Apple Health as a strength workout; the phone uploads
it like any other. What that app keeps to itself (the exercises, sets, reps
and weights) the coach reads through the app's own connector, in the same
assistant. Loopback never calls the app. Its part is to know which app the
athlete uses (`users.strength_app`, set with `PUT /api/me/strength-app`),
to tell the coach (`strength_hint` in the plan context), and to hand the
coach what finds a session in that app (`strength_app_workout` in a
workout's context).

Adding an app is adding an entry to `STRENGTH_APPS`.
"""

from dataclasses import dataclass

# HealthKit's own key for the name an app gives a workout. Hevy writes the
# session's title there.
_BRAND_NAME = "HKWorkoutBrandName"


@dataclass(frozen=True)
class StrengthApp:
    # The value on the wire and in `users.strength_app`.
    key: str
    # The app's name as people write it.
    name: str
    # The start of the HealthKit source bundle id of what it writes to
    # Health: a workout whose `source` starts with this came from the app.
    source_prefix: str
    # The metadata key holding the app's own id for a workout, the id its
    # API and its connector return.
    workout_id_key: str
    # What the coach is told when the athlete logs strength in this app.
    hint: str
    # The metadata key holding the workout's title in the app.
    title_key: str = _BRAND_NAME

    def wrote(self, source: str | None) -> bool:
        """Whether a workout with this source came from the app."""
        return source is not None and source.startswith(self.source_prefix)


HEVY = StrengthApp(
    key="hevy",
    name="Hevy",
    source_prefix="com.hevyapp",
    workout_id_key="HEVY_CLIENT_ID_WORKOUT_METADATA_KEY",
    hint=(
        "This athlete logs strength in Hevy, which writes each session to Apple Health as a "
        "strength workout. Loopback holds a session's start, end and energy, and its heart rate "
        "when a watch recorded it. It does not hold the exercises, sets, reps or weights. When "
        "this conversation has a Hevy connector, read those there: get_workout_context gives a "
        "strength workout's id in Hevy and its title under strength_app_workout, and its start "
        "and end are the same in Hevy. When it has none, tell the athlete once that you cannot "
        "see their exercises without it, work from what Loopback holds and what they tell you, "
        "and never make up sets or weights. Routine ids for strength sessions "
        "(add_strength_session, set_strength_schedule) come from that connector too; without "
        "it, leave them out."
    ),
)

STRENGTH_APPS: dict[str, StrengthApp] = {app.key: app for app in (HEVY,)}


def strength_app(key: str | None) -> StrengthApp | None:
    """The app behind a stored choice. None for no choice, and for a key
    this server no longer lists."""
    return STRENGTH_APPS.get(key) if key is not None else None


def strength_hint(key: str | None) -> str:
    """What the coach is told about the athlete's strength app: empty when
    they have chosen none."""
    app = strength_app(key)
    return app.hint if app is not None else ""
