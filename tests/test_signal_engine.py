import unittest
from types import SimpleNamespace

from app.core.article import Article
from app.services.signal_engine import (
    GlobalSignalEngine,
)


class GlobalSignalEngineTests(unittest.TestCase):
    def make_article(
        self,
        *,
        title,
        url,
        summary="",
        region="Global",
        category="World",
    ):
        return Article(
            title=title,
            url=url,
            source="Test Source",
            summary=summary,
            region=region,
            category=category,
        )

    def test_no_articles_produce_no_signal(self):
        results = GlobalSignalEngine().evaluate([])

        self.assertEqual(len(results), 6)

        for result in results:
            self.assertEqual(
                result.level,
                "NO SIGNAL",
            )
            self.assertEqual(
                result.report_count,
                0,
            )

    def test_cyber_article_matches_cyber_signal(self):
        article = self.make_article(
            title="CISA releases cyber alert",
            url="https://example.com/cyber",
            summary="Exploited vulnerability reported",
            category="Cyber",
        )

        results = GlobalSignalEngine().evaluate(
            [article]
        )

        cyber = next(
            result
            for result in results
            if result.signal_id == "cyber"
        )

        self.assertEqual(
            cyber.report_count,
            1,
        )
        self.assertGreater(
            cyber.score,
            0,
        )
        self.assertNotEqual(
            cyber.level,
            "NO SIGNAL",
        )

    def test_duplicate_urls_count_once(self):
        articles = [
            self.make_article(
                title="Earthquake report one",
                url="https://example.com/quake",
                category="Emergency",
            ),
            self.make_article(
                title="Earthquake report two",
                url="https://example.com/quake",
                category="Emergency",
            ),
        ]

        results = GlobalSignalEngine().evaluate(
            articles
        )

        public_safety = next(
            result
            for result in results
            if result.signal_id
            == "public-safety"
        )

        self.assertEqual(
            public_safety.report_count,
            1,
        )

    def test_watchlist_matches_add_bonus(self):
        article = self.make_article(
            title="Critical infrastructure cyber alert",
            url="https://example.com/alert",
            category="Cyber",
        )

        without_watchlist = (
            GlobalSignalEngine().evaluate(
                [article]
            )
        )

        match = SimpleNamespace(
            article=article
        )

        with_watchlist = (
            GlobalSignalEngine().evaluate(
                [article],
                [match],
            )
        )

        base_cyber = next(
            result
            for result in without_watchlist
            if result.signal_id == "cyber"
        )

        boosted_cyber = next(
            result
            for result in with_watchlist
            if result.signal_id == "cyber"
        )

        self.assertGreater(
            boosted_cyber.score,
            base_cyber.score,
        )

    def test_levels_are_deterministic(self):
        engine = GlobalSignalEngine()

        self.assertEqual(
            engine.level_for_score(0),
            "NO SIGNAL",
        )
        self.assertEqual(
            engine.level_for_score(10),
            "LOW",
        )
        self.assertEqual(
            engine.level_for_score(30),
            "GUARDED",
        )
        self.assertEqual(
            engine.level_for_score(70),
            "ELEVATED",
        )
        self.assertEqual(
            engine.level_for_score(120),
            "HIGH",
        )
        self.assertEqual(
            engine.level_for_score(200),
            "CRITICAL",
        )


if __name__ == "__main__":
    unittest.main()
