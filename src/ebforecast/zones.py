"""Everything that differs between bidding zones: time zone, holidays and weather locations.

Each weather entry is (feature name, locations to average, variables) for one target.
"""

SUN = [
    "shortwave_radiation",
    "direct_normal_irradiance",
    "diffuse_radiation",
    "cloud_cover",
    "temperature_2m",
]
WIND = ["wind_speed_100m", "wind_direction_100m"]
W100 = ["wind_speed_100m"]
TEMP = ["temperature_2m"]
RAD = ["shortwave_radiation"]


def _each(points, variables):
    """One entry per location, not averaged."""
    return [(point, [point], variables) for point in points]


# Belgium
BE_LAND = [
    "Brussels",
    "antwerp",
    "westflanders",
    "limburg",
    "liege",
    "namur",
    "ardennes",
]
BE = {
    "tz": "Europe/Brussels",
    "energybench": "BE",
    # days relative to Easter Sunday, and (month, day) of the fixed holidays
    "easter_offsets": (1, 39, 50),
    "fixed_holidays": [(1, 1), (5, 1), (7, 21), (8, 15), (11, 1), (11, 11), (12, 25)],
    "sea_points": ["northsea"],
    "city_points": ["Brussels"],
    "weather": {
        "wind": [("northsea", ["northsea"], WIND + TEMP)] + _each(BE_LAND[1:], W100),
        "solar": [("be", BE_LAND, SUN + ["wind_speed_10m"])] + _each(BE_LAND[1:], RAD),
        "load": [
            ("be", BE_LAND, SUN + ["wind_speed_10m"]),
            ("Brussels", ["Brussels"], TEMP),
        ],
        "price": [
            ("be", BE_LAND, TEMP + RAD),
            ("northsea", ["northsea"], WIND),
            ("inland", ["westflanders", "namur", "ardennes"], W100),
            ("de_north", ["de_north"], W100 + TEMP),
            ("de_south", ["de_south"], RAD + TEMP),
            ("paris", ["paris"], W100 + TEMP),
            ("nl", ["nl"], W100 + RAD),
        ],
    },
}

# Germany and Luxembourg
DE_OFFSHORE = ["north_sea", "baltic"]
DE_ONSHORE = [
    "schleswig",
    "lowersaxony",
    "brandenburg",
    "saxonyanhalt",
    "ruhr",
    "bavaria",
]
DE_SOLAR = [
    "bavaria",
    "munich",
    "stuttgart",
    "frankfurt",
    "brandenburg",
    "lowersaxony",
    "ruhr",
]
DE_CITIES = [
    "berlin",
    "hamburg",
    "ruhr",
    "frankfurt",
    "stuttgart",
    "munich",
    "luxembourg",
]
DE_LU = {
    "tz": "Europe/Berlin",
    "energybench": "DE",
    "easter_offsets": (-2, 1, 39, 50),
    "fixed_holidays": [(1, 1), (5, 1), (10, 3), (12, 25), (12, 26)],
    "sea_points": DE_OFFSHORE,
    "city_points": DE_CITIES,
    "weather": {
        "wind": _each(DE_OFFSHORE, WIND + TEMP) + _each(DE_ONSHORE, W100),
        "solar": [("country", DE_SOLAR, SUN + ["wind_speed_10m"])]
        + _each(DE_SOLAR, RAD),
        "load": [("country", DE_CITIES, SUN + ["wind_speed_10m"])]
        + _each(["berlin", "ruhr", "munich"], TEMP),
        "price": [
            ("demand", DE_CITIES, TEMP),
            ("sunny", DE_SOLAR, RAD),
            ("offshore", DE_OFFSHORE, WIND),
            ("onshore", DE_ONSHORE, W100),
            ("denmark", ["denmark"], W100),
            ("netherlands", ["netherlands"], W100 + RAD),
            ("france", ["france"], W100 + TEMP),
            ("poland", ["poland"], W100 + TEMP),
            ("austria", ["austria"], RAD + TEMP),
        ],
    },
}

ZONES = {"BE": BE, "DE-LU": DE_LU}
