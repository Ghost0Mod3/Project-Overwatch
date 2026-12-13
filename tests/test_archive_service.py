import tempfile
import unittest
from pathlib import Path

from app.core.article import Article
from app.services.archive_service import (
    ArchiveService,
    ArchiveServiceError,
)


class ArchiveServiceTests(unittest.TestCase):
    def setUp(self):
        self.directory = (
            tempfile.TemporaryDirectory()
        )

        self.database_path = (
            Path(self.directory.name)
            / "archive.db"
        )

        self.service = ArchiveService(
            self.database_path
        )

    def tearDown(self):
        self.directory.cleanup()

    @staticmethod
    def make_article(
        *,
        title="CISA releases advisory",
        url="https://example.com/report",
        source="CISA",
        summary="Critical infrastructure update",
        region="United States",
        category="Cyber",
    ):
        return Article(
            title=title,
            url=url,
            source=source,
            summary=summary,
            region=region,
            category=category,
        )

    def test_database_is_created(self):
        self.assertTrue(
            self.database_path.exists()
        )

    def test_archive_article(self):
        record = self.service.archive_article(
            self.make_article()
        )

        self.assertEqual(
            record.title,
            "CISA releases advisory",
        )
        self.assertEqual(
            record.source,
            "CISA",
        )
        self.assertEqual(
            self.service.count(),
            1,
        )

    def test_duplicate_url_updates_existing_record(self):
        self.service.archive_article(
            self.make_article()
        )

        self.service.archive_article(
            self.make_article(
                title="Updated advisory"
            )
        )

        results = self.service.search()

        self.assertEqual(
            len(results),
            1,
        )
        self.assertEqual(
            results[0].title,
            "Updated advisory",
        )

    def test_search_title_and_summary(self):
        self.service.archive_article(
            self.make_article()
        )

        self.service.archive_article(
            self.make_article(
                title="Earthquake report",
                url="https://example.com/quake",
                summary="Magnitude 6.2 event",
                source="USGS",
                region="Global",
                category="Emergency",
            )
        )

        cyber_results = self.service.search(
            query="infrastructure"
        )

        quake_results = self.service.search(
            query="magnitude"
        )

        self.assertEqual(
            len(cyber_results),
            1,
        )
        self.assertEqual(
            len(quake_results),
            1,
        )

    def test_filters(self):
        self.service.archive_article(
            self.make_article()
        )

        self.service.archive_article(
            self.make_article(
                title="Earthquake report",
                url="https://example.com/quake",
                source="USGS",
                region="Global",
                category="Emergency",
            )
        )

        results = self.service.search(
            source="USGS",
            category="Emergency",
        )

        self.assertEqual(
            len(results),
            1,
        )
        self.assertEqual(
            results[0].source,
            "USGS",
        )

    def test_bookmark_update(self):
        record = self.service.archive_article(
            self.make_article()
        )

        updated = self.service.update_bookmark(
            record.id,
            True,
        )

        self.assertTrue(
            updated.bookmarked
        )

        bookmarked = self.service.search(
            bookmarked_only=True
        )

        self.assertEqual(
            len(bookmarked),
            1,
        )

    def test_notes_update(self):
        record = self.service.archive_article(
            self.make_article()
        )

        updated = self.service.update_notes(
            record.id,
            "Review with related CISA alert.",
        )

        self.assertEqual(
            updated.notes,
            "Review with related CISA alert.",
        )

        results = self.service.search(
            query="related CISA"
        )

        self.assertEqual(
            len(results),
            1,
        )

    def test_delete_record(self):
        record = self.service.archive_article(
            self.make_article()
        )

        deleted = self.service.delete_record(
            record.id
        )

        self.assertTrue(deleted)
        self.assertEqual(
            self.service.count(),
            0,
        )

    def test_missing_title_is_rejected(self):
        article = type(
            "ArticleStub",
            (),
            {
                "title": "",
                "url": "https://example.com/invalid",
                "source": "Test Source",
                "summary": "",
                "region": "Global",
                "category": "World",
                "published_at": "",
            },
        )()

        with self.assertRaises(
            ArchiveServiceError
        ):
            self.service.archive_article(
                article
            )

    def test_distinct_values(self):
        self.service.archive_article(
            self.make_article()
        )

        self.assertEqual(
            self.service.distinct_values(
                "source"
            ),
            ["CISA"],
        )

        self.assertEqual(
            self.service.distinct_values(
                "category"
            ),
            ["CYBER"],
        )

    def test_invalid_distinct_field_is_rejected(self):
        with self.assertRaises(
            ArchiveServiceError
        ):
            self.service.distinct_values(
                "title; DROP TABLE"
            )


if __name__ == "__main__":
    unittest.main()
