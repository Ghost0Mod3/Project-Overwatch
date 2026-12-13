import json
import tempfile
import unittest
from pathlib import Path

from app.core.article import Article
from app.core.location import LocationRecord
from app.services.location_enricher import (
    LocationEnricher,
)


class LocationEnricherTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = (
            tempfile.TemporaryDirectory()
        )

        self.geojson_path = (
            Path(
                self.temporary_directory.name
            )
            / "countries.geojson"
        )

        test_geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "ADMIN": (
                            "United States of America"
                        ),
                    },
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [-120, 45],
                                [-80, 45],
                                [-80, 25],
                                [-120, 25],
                                [-120, 45],
                            ]
                        ],
                    },
                },
                {
                    "type": "Feature",
                    "properties": {
                        "ADMIN": "Kenya",
                    },
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [34, 5],
                                [42, 5],
                                [42, -5],
                                [34, -5],
                                [34, 5],
                            ]
                        ],
                    },
                },
                {
                    "type": "Feature",
                    "properties": {
                        "ADMIN": "Ukraine",
                    },
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [22, 52],
                                [40, 52],
                                [40, 44],
                                [22, 44],
                                [22, 52],
                            ]
                        ],
                    },
                },
            ],
        }

        self.geojson_path.write_text(
            json.dumps(test_geojson),
            encoding="utf-8",
        )

        self.enricher = LocationEnricher(
            self.geojson_path
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    @staticmethod
    def make_article(
        title,
        summary="",
        region="Global",
    ):
        return Article(
            title=title,
            url="https://example.com/report",
            source="Test Source",
            summary=summary,
            region=region,
            category="World",
        )

    def test_location_record_validates_coordinates(self):
        with self.assertRaises(
            ValueError
        ):
            LocationRecord(
                name="Invalid",
                location_type="COUNTRY",
                latitude=100,
                longitude=0,
                confidence="EXPLICIT",
                evidence="Test",
            )

    def test_country_in_title_is_detected(self):
        article = self.make_article(
            "Travel advisory issued for Kenya"
        )

        records = (
            self.enricher.enrich_article(
                article
            )
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0].name,
            "Kenya",
        )
        self.assertEqual(
            records[0].confidence,
            "EXPLICIT",
        )
        self.assertIn(
            "title",
            records[0].evidence,
        )

    def test_country_in_summary_is_detected(self):
        article = self.make_article(
            "Foreign policy update",
            summary=(
                "The announcement concerns "
                "Ukraine and regional partners."
            ),
        )

        records = (
            self.enricher.enrich_article(
                article
            )
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0].name,
            "Ukraine",
        )
        self.assertIn(
            "summary",
            records[0].evidence,
        )

    def test_alias_is_detected(self):
        article = self.make_article(
            "U.S. agencies publish advisory"
        )

        records = (
            self.enricher.enrich_article(
                article
            )
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0].name,
            "United States of America",
        )

    def test_title_match_wins_duplicate(self):
        article = self.make_article(
            "Kenya issues public notice",
            summary=(
                "Additional information from Kenya."
            ),
        )

        records = (
            self.enricher.enrich_article(
                article
            )
        )

        self.assertEqual(len(records), 1)
        self.assertIn(
            "title",
            records[0].evidence,
        )

    def test_multiple_countries_are_preserved(self):
        article = self.make_article(
            "Kenya and Ukraine announce talks"
        )

        records = (
            self.enricher.enrich_article(
                article
            )
        )

        names = {
            record.name
            for record in records
        }

        self.assertEqual(
            names,
            {
                "Kenya",
                "Ukraine",
            },
        )

    def test_source_region_is_fallback(self):
        article = self.make_article(
            "Agency publishes routine bulletin",
            region="United States",
        )

        records = (
            self.enricher.enrich_article(
                article
            )
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0].location_type,
            "SOURCE_ASSOCIATION",
        )
        self.assertEqual(
            records[0].confidence,
            "FALLBACK",
        )

    def test_global_without_location_is_unlocated(self):
        article = self.make_article(
            "General international bulletin",
            region="Global",
        )

        records = (
            self.enricher.enrich_article(
                article
            )
        )

        self.assertEqual(records, [])

    def test_fallback_can_be_disabled(self):
        article = self.make_article(
            "Agency publishes routine bulletin",
            region="United States",
        )

        records = (
            self.enricher.enrich_article(
                article,
                allow_source_fallback=False,
            )
        )

        self.assertEqual(records, [])


if __name__ == "__main__":
    unittest.main()
