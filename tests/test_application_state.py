import unittest
from types import SimpleNamespace

from app.services.application_state import (
    ApplicationState,
)


class ApplicationStateTests(unittest.TestCase):
    def test_collection_updates_snapshot(self):
        state = ApplicationState()

        result = SimpleNamespace(
            articles=["one", "two", "three"],
            sources_succeeded=4,
            failures=["failure"],
        )

        state.update_collection(result)

        self.assertEqual(
            state.snapshot.article_count,
            3,
        )
        self.assertEqual(
            state.snapshot.source_count,
            4,
        )
        self.assertEqual(
            state.snapshot.source_failures,
            1,
        )
        self.assertEqual(
            state.snapshot.rss_state,
            "Online",
        )

    def test_chat_state_updates(self):
        state = ApplicationState()

        state.set_chat_state("Connected")

        self.assertEqual(
            state.snapshot.chat_state,
            "Connected",
        )

    def test_negative_counts_are_clamped(self):
        state = ApplicationState()

        state.set_archive_count(-10)
        state.set_watchlist_matches(-4)

        self.assertEqual(
            state.snapshot.archive_count,
            0,
        )
        self.assertEqual(
            state.snapshot.watchlist_matches,
            0,
        )


if __name__ == "__main__":
    unittest.main()
