import tempfile
import unittest
from pathlib import Path

from app.core.watchlist import Watchlist
from app.services.watchlist_registry import (
    WatchlistRegistryError,
    add_watchlist,
    get_enabled_watchlists,
    load_watchlists,
    remove_watchlist,
    save_watchlists,
    update_watchlist,
)


class WatchlistRegistryTests(unittest.TestCase):
    def make_watchlist(
        self,
        *,
        watchlist_id="test-watch",
        name="Test Watch",
        enabled=True,
    ):
        return Watchlist(
            id=watchlist_id,
            name=name,
            terms=[
                "cyber",
                "infrastructure",
            ],
            match_mode="ANY",
            enabled=enabled,
        )

    def test_save_and_load_watchlists(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "watchlists.json"

            save_watchlists(
                [self.make_watchlist()],
                path,
            )

            loaded = load_watchlists(path)

        self.assertEqual(len(loaded), 1)
        self.assertEqual(
            loaded[0].id,
            "test-watch",
        )

    def test_missing_file_returns_empty_list(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"

            loaded = load_watchlists(path)

        self.assertEqual(loaded, [])

    def test_enabled_watchlists_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "watchlists.json"

            save_watchlists(
                [
                    self.make_watchlist(
                        watchlist_id="enabled",
                        enabled=True,
                    ),
                    self.make_watchlist(
                        watchlist_id="disabled",
                        enabled=False,
                    ),
                ],
                path,
            )

            enabled = get_enabled_watchlists(path)

        self.assertEqual(len(enabled), 1)
        self.assertEqual(
            enabled[0].id,
            "enabled",
        )

    def test_add_watchlist(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "watchlists.json"

            save_watchlists([], path)

            result = add_watchlist(
                self.make_watchlist(),
                path,
            )

        self.assertEqual(len(result), 1)

    def test_duplicate_add_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "watchlists.json"
            watchlist = self.make_watchlist()

            save_watchlists(
                [watchlist],
                path,
            )

            with self.assertRaises(
                WatchlistRegistryError
            ):
                add_watchlist(
                    watchlist,
                    path,
                )

    def test_update_watchlist(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "watchlists.json"

            original = self.make_watchlist()
            save_watchlists([original], path)

            updated = Watchlist(
                id=original.id,
                name="Updated Watch",
                terms=["updated"],
                match_mode="ALL",
                enabled=False,
            )

            result = update_watchlist(
                updated,
                path,
            )

            reloaded = load_watchlists(path)

        self.assertEqual(
            result[0].name,
            "Updated Watch",
        )
        self.assertEqual(
            reloaded[0].terms,
            ["updated"],
        )
        self.assertFalse(
            reloaded[0].enabled
        )

    def test_remove_watchlist(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "watchlists.json"

            save_watchlists(
                [self.make_watchlist()],
                path,
            )

            result = remove_watchlist(
                "test-watch",
                path,
            )

            reloaded = load_watchlists(path)

        self.assertEqual(result, [])
        self.assertEqual(reloaded, [])

    def test_duplicate_ids_are_rejected(self):
        duplicate_one = self.make_watchlist(
            watchlist_id="duplicate"
        )
        duplicate_two = self.make_watchlist(
            watchlist_id="duplicate"
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "watchlists.json"

            with self.assertRaises(
                WatchlistRegistryError
            ):
                save_watchlists(
                    [
                        duplicate_one,
                        duplicate_two,
                    ],
                    path,
                )


if __name__ == "__main__":
    unittest.main()
