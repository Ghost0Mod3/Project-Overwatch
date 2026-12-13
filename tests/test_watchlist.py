import unittest

from app.core.article import Article
from app.core.watchlist import Watchlist


class WatchlistTests(unittest.TestCase):
    def make_article(
        self,
        *,
        title="Cyber advisory released",
        summary="Critical infrastructure update",
        region="United States",
        category="Cyber",
    ):
        return Article(
            title=title,
            url="https://example.com/report",
            source="Example Source",
            summary=summary,
            region=region,
            category=category,
        )

    def test_watchlist_normalizes_fields(self):
        watchlist = Watchlist(
            id="Critical Infrastructure",
            name="Critical Infrastructure",
            terms=[
                "Power Grid",
                "power grid",
                "CISA",
            ],
            regions=[
                "united states",
                "United States",
            ],
            categories=["cyber"],
        )

        self.assertEqual(
            watchlist.id,
            "critical-infrastructure",
        )
        self.assertEqual(
            watchlist.name,
            "Critical Infrastructure",
        )
        self.assertEqual(
            watchlist.terms,
            ["Power Grid", "CISA"],
        )
        self.assertEqual(
            watchlist.regions,
            ["UNITED STATES"],
        )
        self.assertEqual(
            watchlist.categories,
            ["CYBER"],
        )

    def test_any_mode_matches_one_term(self):
        watchlist = Watchlist(
            id="cyber-watch",
            name="Cyber Watch",
            terms=[
                "ransomware",
                "infrastructure",
            ],
            match_mode="ANY",
        )

        self.assertTrue(
            watchlist.matches_article(
                self.make_article()
            )
        )

    def test_all_mode_requires_every_term(self):
        watchlist = Watchlist(
            id="strict-cyber-watch",
            name="Strict Cyber Watch",
            terms=[
                "cyber",
                "infrastructure",
            ],
            match_mode="ALL",
        )

        self.assertTrue(
            watchlist.matches_article(
                self.make_article()
            )
        )

        self.assertFalse(
            watchlist.matches_article(
                self.make_article(
                    summary="Routine software update"
                )
            )
        )

    def test_region_filter_blocks_other_regions(self):
        watchlist = Watchlist(
            id="us-cyber",
            name="US Cyber",
            terms=["cyber"],
            regions=["United States"],
        )

        self.assertFalse(
            watchlist.matches_article(
                self.make_article(region="Europe")
            )
        )

    def test_category_filter_blocks_other_categories(self):
        watchlist = Watchlist(
            id="cyber-only",
            name="Cyber Only",
            terms=["infrastructure"],
            categories=["Cyber"],
        )

        self.assertFalse(
            watchlist.matches_article(
                self.make_article(category="World")
            )
        )

    def test_disabled_watchlist_does_not_match(self):
        watchlist = Watchlist(
            id="disabled",
            name="Disabled",
            terms=["cyber"],
            enabled=False,
        )

        self.assertFalse(
            watchlist.matches_article(
                self.make_article()
            )
        )

    def test_matching_terms_are_reported(self):
        watchlist = Watchlist(
            id="term-report",
            name="Term Report",
            terms=[
                "cyber",
                "infrastructure",
                "earthquake",
            ],
        )

        matches = watchlist.matching_terms(
            self.make_article()
        )

        self.assertEqual(
            matches,
            ["cyber", "infrastructure"],
        )

    def test_empty_terms_are_rejected(self):
        with self.assertRaises(ValueError):
            Watchlist(
                id="empty",
                name="Empty Watchlist",
                terms=[],
            )

    def test_invalid_match_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            Watchlist(
                id="invalid-mode",
                name="Invalid Mode",
                terms=["example"],
                match_mode="SOMETIMES",
            )

    def test_dictionary_export(self):
        watchlist = Watchlist(
            id="export-test",
            name="Export Test",
            terms=["example"],
        )

        exported = watchlist.to_dictionary()

        self.assertEqual(
            exported["id"],
            "export-test",
        )
        self.assertEqual(
            exported["match_mode"],
            "ANY",
        )
        self.assertTrue(
            exported["enabled"]
        )


if __name__ == "__main__":
    unittest.main()
