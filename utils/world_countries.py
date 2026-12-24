import json
import random
from functools import lru_cache
from pathlib import Path

from utils.geo_shapes import Shapes, load_shapes, random_point_in_random_shape

COUNTRIES_FILE = Path(__file__).resolve().parent.parent / "data" / "world-countries.json"

# Skipped: Antarctica, territories that aren't countries, and disputed areas.
EXCLUDED_CODES = {
    "-99", "ATA", "ATF", "BMU", "CS-KM", "ESH", "FLK", "GUF", "NCL", "PRI", "PSE",
}

# Friendlier names to show as the answer (the data file uses some formal names).
DISPLAY_NAMES = {
    "GBR": "United Kingdom",
    "MKD": "North Macedonia",
    "SRB": "Serbia",
    "SWZ": "Eswatini",
    "TZA": "Tanzania",
    "USA": "United States",
    "BHS": "Bahamas",
    "GNB": "Guinea-Bissau",
}

# Other names that also count as correct.
ALIASES = {
    "ARE": ["UAE"],
    "BHS": ["The Bahamas"],
    "CIV": ["Cote d'Ivoire"],
    "COD": ["DRC", "DR Congo", "Congo Kinshasa"],
    "COG": ["Congo", "Congo Brazzaville"],
    "CZE": ["Czechia"],
    "GBR": ["UK", "Britain", "Great Britain", "England", "Scotland", "Wales", "Northern Ireland"],
    "GMB": ["The Gambia"],
    "GRL": ["Denmark"],
    "KOR": ["Korea"],
    "MKD": ["Macedonia"],
    "MMR": ["Burma"],
    "NLD": ["Holland"],
    "RUS": ["Russian Federation"],
    "SRB": ["Republic of Serbia"],
    "SWZ": ["Swaziland"],
    "TLS": ["Timor-Leste"],
    "TUR": ["Turkiye"],
    "TZA": ["United Republic of Tanzania"],
    "USA": ["USA", "US", "America", "United States of America"],
}

# Countries are big, so keep the dot farther from borders and coastlines than on the US map.
MIN_BORDER_DISTANCE = 1.0


@lru_cache(maxsize=1)
def _country_shapes() -> Shapes:
    return load_shapes(
        COUNTRIES_FILE,
        lambda feature: None if feature.get("id") in EXCLUDED_CODES else feature["id"],
    )


@lru_cache(maxsize=1)
def _country_names() -> dict[str, str]:
    with COUNTRIES_FILE.open(encoding="utf-8") as countries_file:
        features = json.load(countries_file)["features"]
    return {feature["id"]: feature["properties"]["name"] for feature in features}


def random_country_point(rng: random.Random | None = None) -> dict:
    """Pick a random country (each equally likely), then a spot inside it away from its edges."""
    lon, lat, code = random_point_in_random_shape(_country_shapes(), MIN_BORDER_DISTANCE, rng)
    data_name = _country_names()[code]
    name = DISPLAY_NAMES.get(code, data_name)
    aliases = list(dict.fromkeys(
        alias for alias in [data_name, *ALIASES.get(code, [])] if alias != name
    ))
    return {"lon": lon, "lat": lat, "name": name, "code": code, "aliases": aliases}
