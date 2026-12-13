from __future__ import annotations

import json
import re
from pathlib import Path

from app.core.location import LocationRecord


APP_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_GEOJSON_PATH = (
    APP_ROOT / "resources" / "world.geojson"
)


REGION_FALLBACKS = {
    "UNITED STATES": (
        "United States",
        39.0,
        -98.0,
    ),
    "NORTH AMERICA": (
        "North America",
        45.0,
        -105.0,
    ),
    "EUROPE": (
        "Europe",
        50.0,
        15.0,
    ),
    "UKRAINE": (
        "Ukraine",
        48.4,
        31.2,
    ),
    "RUSSIA": (
        "Russia",
        60.0,
        90.0,
    ),
    "TAIWAN": (
        "Taiwan",
        23.7,
        121.0,
    ),
    "ASIA-PACIFIC": (
        "Asia-Pacific",
        20.0,
        125.0,
    ),
    "MIDDLE EAST": (
        "Middle East",
        29.0,
        44.0,
    ),
    "ATLANTIC": (
        "Atlantic",
        25.0,
        -40.0,
    ),
    "PACIFIC": (
        "Pacific",
        10.0,
        -150.0,
    ),
}


COUNTRY_ALIASES = {
    "United States of America": [
        "United States",
        "United States of America",
        "U.S.",
        "U.S.A.",
        "USA",
    ],
    "United Kingdom": [
        "United Kingdom",
        "UK",
        "U.K.",
        "Britain",
        "Great Britain",
    ],
    "Russian Federation": [
        "Russian Federation",
        "Russia",
    ],
    "Republic of Korea": [
        "Republic of Korea",
        "South Korea",
    ],
    "Democratic People's Republic of Korea": [
        "Democratic People's Republic of Korea",
        "North Korea",
    ],
    "Iran": [
        "Iran",
        "Islamic Republic of Iran",
    ],
    "Venezuela": [
        "Venezuela",
        "Bolivarian Republic of Venezuela",
    ],
    "Syrian Arab Republic": [
        "Syrian Arab Republic",
        "Syria",
    ],
    "Lao People's Democratic Republic": [
        "Lao People's Democratic Republic",
        "Laos",
    ],
    "Viet Nam": [
        "Viet Nam",
        "Vietnam",
    ],
    "Czechia": [
        "Czechia",
        "Czech Republic",
    ],
    "Türkiye": [
        "Türkiye",
        "Turkey",
    ],
}


AMBIGUOUS_SINGLE_WORD_NAMES = {
    "Georgia",
    "Jordan",
    "Chad",
    "Chile",
    "Guinea",
    "Mali",
    "Niger",
    "Oman",
    "Panama",
    "Togo",
}


class LocationEnricher:
    def __init__(
        self,
        geojson_path=DEFAULT_GEOJSON_PATH,
    ):
        self.geojson_path = Path(
            geojson_path
        )

        self.country_points = {}
        self.alias_index = []

        self.load_country_gazetteer()

    def load_country_gazetteer(self):
        if not self.geojson_path.exists():
            raise FileNotFoundError(
                "Country map data not found: "
                + str(self.geojson_path)
            )

        try:
            data = json.loads(
                self.geojson_path.read_text(
                    encoding="utf-8-sig"
                )
            )
        except json.JSONDecodeError as error:
            raise ValueError(
                "Invalid country GeoJSON: "
                + str(error)
            ) from error

        if data.get("type") != "FeatureCollection":
            raise ValueError(
                "Country GeoJSON must be a "
                "FeatureCollection."
            )

        country_points = {}

        for feature in data.get(
            "features",
            [],
        ):
            properties = (
                feature.get("properties")
                or {}
            )

            name = self.extract_country_name(
                properties
            )

            geometry = (
                feature.get("geometry")
                or {}
            )

            if not name:
                continue

            point = self.representative_point(
                geometry
            )

            if point is None:
                continue

            country_points[name] = point

        self.country_points = country_points
        self.build_alias_index()

    @staticmethod
    def extract_country_name(properties):
        preferred_keys = [
            "ADMIN",
            "name",
            "NAME",
            "NAME_EN",
            "SOVEREIGNT",
        ]

        for key in preferred_keys:
            value = properties.get(key)

            if value:
                return " ".join(
                    str(value).split()
                ).strip()

        return ""

    @classmethod
    def representative_point(cls, geometry):
        geometry_type = geometry.get(
            "type"
        )

        coordinates = geometry.get(
            "coordinates"
        ) or []

        rings = []

        if geometry_type == "Polygon":
            if coordinates:
                rings.append(coordinates[0])

        elif geometry_type == "MultiPolygon":
            for polygon in coordinates:
                if polygon:
                    rings.append(polygon[0])

        else:
            return None

        valid_rings = []

        for ring in rings:
            valid_points = []

            for coordinate in ring:
                if (
                    not isinstance(
                        coordinate,
                        list,
                    )
                    or len(coordinate) < 2
                ):
                    continue

                try:
                    longitude = float(
                        coordinate[0]
                    )
                    latitude = float(
                        coordinate[1]
                    )
                except (
                    TypeError,
                    ValueError,
                ):
                    continue

                if (
                    -180.0 <= longitude <= 180.0
                    and -90.0 <= latitude <= 90.0
                ):
                    valid_points.append(
                        (
                            longitude,
                            latitude,
                        )
                    )

            if valid_points:
                valid_rings.append(
                    valid_points
                )

        if not valid_rings:
            return None

        largest_ring = max(
            valid_rings,
            key=len,
        )

        longitude = sum(
            point[0]
            for point in largest_ring
        ) / len(largest_ring)

        latitude = sum(
            point[1]
            for point in largest_ring
        ) / len(largest_ring)

        return (
            latitude,
            longitude,
        )

    def build_alias_index(self):
        aliases = []

        for country_name in self.country_points:
            country_aliases = {
                country_name,
            }

            country_aliases.update(
                COUNTRY_ALIASES.get(
                    country_name,
                    [],
                )
            )

            for alias in country_aliases:
                alias = " ".join(
                    str(alias).split()
                ).strip()

                if not alias:
                    continue

                aliases.append(
                    (
                        alias,
                        country_name,
                        self.compile_alias_pattern(
                            alias
                        ),
                    )
                )

        aliases.sort(
            key=lambda item: len(
                item[0]
            ),
            reverse=True,
        )

        self.alias_index = aliases

    @staticmethod
    def compile_alias_pattern(alias):
        escaped = re.escape(alias)

        return re.compile(
            r"(?<![A-Za-z0-9])"
            + escaped
            + r"(?![A-Za-z0-9])",
            re.IGNORECASE,
        )

    def enrich_article(
        self,
        article,
        allow_source_fallback=True,
    ):
        title = str(
            getattr(
                article,
                "title",
                "",
            )
            or ""
        )

        summary = str(
            getattr(
                article,
                "summary",
                "",
            )
            or ""
        )

        title_matches = self.find_countries(
            title,
            field_name="title",
        )

        summary_matches = self.find_countries(
            summary,
            field_name="summary",
        )

        records = []
        seen_names = set()

        for record in (
            title_matches
            + summary_matches
        ):
            key = record.name.casefold()

            if key in seen_names:
                continue

            seen_names.add(key)
            records.append(record)

        if records:
            return records

        if not allow_source_fallback:
            return []

        return self.source_region_fallback(
            article
        )

    def enrich_articles(
        self,
        articles,
        allow_source_fallback=True,
    ):
        return {
            id(article): self.enrich_article(
                article,
                allow_source_fallback,
            )
            for article in articles
        }

    def find_countries(
        self,
        text,
        field_name,
    ):
        text = str(text or "")

        if not text.strip():
            return []

        # RSS summaries occasionally contain an entire article or a
        # large HTML payload. Country detection only needs the opening
        # text, so keep the search bounded and predictable.
        maximum_length = (
            4000
            if field_name == "summary"
            else 1000
        )

        bounded_text = text[:maximum_length]
        folded_text = bounded_text.casefold()

        matches = []
        seen_countries = set()

        for (
            alias,
            country_name,
            pattern,
        ) in self.alias_index:
            country_key = country_name.casefold()

            if country_key in seen_countries:
                continue

            # This inexpensive check rejects almost every alias without
            # invoking the slower whole-word regular expression.
            if alias.casefold() not in folded_text:
                continue

            match = pattern.search(
                bounded_text
            )

            if match is None:
                continue

            if (
                country_name
                in AMBIGUOUS_SINGLE_WORD_NAMES
                and field_name != "title"
            ):
                continue

            latitude, longitude = (
                self.country_points[
                    country_name
                ]
            )

            matches.append(
                LocationRecord(
                    name=country_name,
                    location_type="COUNTRY",
                    latitude=latitude,
                    longitude=longitude,
                    confidence="EXPLICIT",
                    evidence=(
                        f'{field_name} contains '
                        f'"{match.group(0)}"'
                    ),
                )
            )

            seen_countries.add(
                country_key
            )

        return matches

    @staticmethod
    def source_region_fallback(article):
        region = str(
            getattr(
                article,
                "region",
                "",
            )
            or ""
        ).strip().upper()

        if (
            not region
            or region == "GLOBAL"
            or region not in REGION_FALLBACKS
        ):
            return []

        (
            display_name,
            latitude,
            longitude,
        ) = REGION_FALLBACKS[region]

        return [
            LocationRecord(
                name=display_name,
                location_type=(
                    "SOURCE_ASSOCIATION"
                ),
                latitude=latitude,
                longitude=longitude,
                confidence="FALLBACK",
                evidence=(
                    "Source registry region: "
                    + region
                ),
            )
        ]
