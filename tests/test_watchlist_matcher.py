import unittest

from app.core.article import Article
from app.core.watchlist import Watchlist
from app.services.watchlist_matcher import (
    WatchlistMatcher,
)


class WatchlistMatcherTests(unittest.TestCase):
    def make_articles(self):
        return [
            Article(
                title="CISA releases cyber advisory",
                url="https://example.com/cyber",
                source="Example Source",
                summary=(
                    "Critical infrastructure "
                    "vulnerability update"
                ),
                region="United States",
                category="Cyber",
            ),
            Article(
                title="Significant earthquake reported",
                url="https://example.com/earthquake",
                source="Example Source",
                summary="Magnitude 6.2 event",
                region="Global",
                category="Emergency",
            ),
            Article(
                title="Routine technology report",
                url="https://example.com/technology",
                source="Example Source",
                summary="General software news",
                region="Global",
                category="Technology",
            ),
        ]

    def make_watchlists(self):
        return [
            Watchlist(
                id="cybersecurity",
                name="Cybersecurity",
                terms=[
                    "cyber",
                    "vulnerability",
                ],
                match_mode="ANY",
                categories=["Cyber"],
            ),
            Watchlist(
                id="earthquakes",
                name="Earthquakes",
                terms=[
                    "earthquake",
                    "magnitude",
                ],
                match_mode="ANY",
                categories=["Emergency"],
            ),
        ]

    def test_matcher_finds_expected_matches(self):
        matcher = WatchlistMatcher()

        matches = matcher.evaluate(
            self.make_articles(),
            self.make_watchlists(),
        )

        self.assertEqual(len(matches), 2)

        match_ids = {
            match.watchlist_id
            for match in matches
        }

        self.assertEqual(
            match_ids,
            {
                "cybersecurity",
                "earthquakes",
            },
        )

    def test_match_contains_matching_terms(self):
        matcher = WatchlistMatcher()

        matches = matcher.evaluate(
            self.make_articles(),
            self.make_watchlists(),
        )

        cyber_match = next(
            match
            for match in matches
            if match.watchlist_id
            == "cybersecurity"
        )

        self.assertEqual(
            cyber_match.matching_terms,
            [
                "cyber",
                "vulnerability",
            ],
        )

    def test_disabled_watchlist_is_ignored(self):
        matcher = WatchlistMatcher()

        disabled = Watchlist(
            id="disabled",
            name="Disabled",
            terms=["cyber"],
            enabled=False,
        )

        matches = matcher.evaluate(
            self.make_articles(),
            [disabled],
        )

        self.assertEqual(matches, [])

    def test_group_by_watchlist(self):
        matcher = WatchlistMatcher()

        matches = matcher.evaluate(
            self.make_articles(),
            self.make_watchlists(),
        )

        grouped = matcher.group_by_watchlist(
            matches
        )

        self.assertEqual(
            len(grouped["cybersecurity"]),
            1,
        )
        self.assertEqual(
            len(grouped["earthquakes"]),
            1,
        )

    def test_unique_articles_removes_duplicates(self):
        matcher = WatchlistMatcher()

        article = self.make_articles()[0]

        watchlists = [
            Watchlist(
                id="cyber-one",
                name="Cyber One",
                terms=["cyber"],
            ),
            Watchlist(
                id="cyber-two",
                name="Cyber Two",
                terms=["CISA"],
            ),
        ]

        matches = matcher.evaluate(
            [article],
            watchlists,
        )

        unique = matcher.unique_articles(
            matches
        )

        self.assertEqual(len(matches), 2)
        self.assertEqual(len(unique), 1)

    def test_non_article_values_are_ignored(self):
        matcher = WatchlistMatcher()

        matches = matcher.evaluate(
            [
                "not an article",
                None,
            ],
            self.make_watchlists(),
        )

        self.assertEqual(matches, [])


if __name__ == "__main__":
    unittest.main()
