import random
from functools import lru_cache
from pathlib import Path

from utils.geo_shapes import Shapes, load_shapes, random_point_in_shapes

STATES_FILE = Path(__file__).resolve().parent.parent / "data" / "us-states.json"

STATE_ABBREVIATIONS = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR",
    "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
    "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID",
    "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD",
    "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS",
    "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
    "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
    "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC",
    "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT",
    "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV",
    "Wisconsin": "WI", "Wyoming": "WY",
}

# The dot is only placed in the lower 48 states (no Alaska, Hawaii, DC, or Puerto Rico).
EXCLUDED_STATES = {"Alaska", "Hawaii", "District of Columbia", "Puerto Rico"}

# Keep the dot at least this far (in degrees) from a state line so it is never ambiguous.
MIN_BORDER_DISTANCE = 0.3


@lru_cache(maxsize=1)
def _state_shapes() -> Shapes:
    def name_for_feature(feature: dict) -> str | None:
        name = feature["properties"]["name"]
        return None if name in EXCLUDED_STATES else name

    return load_shapes(STATES_FILE, name_for_feature)


def _sample_lower_48(rng: random.Random) -> tuple[float, float]:
    return rng.uniform(-124.8, -66.9), rng.uniform(24.5, 49.4)


def random_state_point(rng: random.Random | None = None) -> dict:
    """Pick a random spot inside one of the lower 48 states, away from any state line."""
    lon, lat, state = random_point_in_shapes(
        _state_shapes(), _sample_lower_48, MIN_BORDER_DISTANCE, rng
    )
    abbreviation = STATE_ABBREVIATIONS[state]
    return {
        "lon": lon,
        "lat": lat,
        "name": state,
        "code": abbreviation,
        "aliases": [abbreviation],
    }
