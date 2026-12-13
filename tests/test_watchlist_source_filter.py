import unittest

from app.core.article import Article
from app.core.watchlist import Watchlist


class WatchlistSourceFilterTests(unittest.TestCase):
    def make_article(self, source):
        return Article(
            title="Suspect arrested following investigation",
            url="https://example.com/report",
            source=source,
            summary="The subject was taken into custody.",
            region="United States",
            category="Justice",
        )

    def test_allowed_source_matches(self):
        watchlist = Watchlist(
            id="fbi-arrests",
            name="FBI Arrest Reports",
            terms=["arrested"],
            categories=["Justice"],
            sources=["FBI National Press Releases"],
        )

        self.assertTrue(
            watchlist.matches_article(
                self.make_article(
                    "FBI National Press Releases"
                )
            )
        )

    def test_other_justice_source_is_rejected(self):
        watchlist = Watchlist(
            id="fbi-arrests",
            name="FBI Arrest Reports",
            terms=["arrested"],
            categories=["Justice"],
            sources=["FBI National Press Releases"],
        )

        self.assertFalse(
            watchlist.matches_article(
                self.make_article(
                    "Department of Justice Press Releases"
                )
            )
        )


if __name__ == "__main__":
    unittest.main()
