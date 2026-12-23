"""The activity names recorded workouts carry, and other ways to write them."""

import re
from typing import Annotated, Any

from pydantic import BeforeValidator

# As the iOS app names them (WorkoutExtractor.activityTypeName). The API
# compares the name exactly and an unknown one matches nothing, so "strength"
# came back as an empty list, which reads as "no strength sessions".
_RECORDED_ACTIVITIES = (
    "running", "walking", "cycling", "hiking", "swimming", "crossTraining", "functionalStrength",
    "traditionalStrength", "yoga", "pilates", "elliptical", "rowing", "stairClimbing", "hiit",
    "coreTraining", "flexibility", "cooldown", "mixedCardio", "cardioDance", "mindAndBody",
    "socialDance", "fitnessGaming", "downhillSkiing", "crossCountrySkiing", "jumpRope", "martialArts",
)
_ACTIVITY_NAMES = {name.lower(): name for name in _RECORDED_ACTIVITIES} | {
    "run": "running", "runs": "running", "walk": "walking", "hike": "hiking", "swim": "swimming",
    "ride": "cycling", "bike": "cycling", "biking": "cycling",
    "strength": "traditionalStrength", "strengthtraining": "traditionalStrength",
    "stretching": "flexibility",
}


def _activity_name(v: Any) -> Any:
    """The name the workouts carry for one written another way ("Running",
    "strength", "traditional_strength"). A name not known here is left alone."""
    if not isinstance(v, str):
        return v
    return _ACTIVITY_NAMES.get(re.sub(r"[\s_-]", "", v).lower(), v)


RecordedActivity = Annotated[str, BeforeValidator(_activity_name)]
