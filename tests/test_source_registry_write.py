import json
import tempfile
import unittest
from pathlib import Path

from app.core.source import IntelligenceSource
from app.services.source_registry import (
    SourceRegistryError,
    load_sources,
    save_sources,
    update_source_enabled,
)


class SourceRegistryWriteTests(unittest.TestCase):
    def make_source(
        self,
        *,
        source_id="example",
        enabled=True,
    ):
        return IntelligenceSource(
            id=source_id,
            name="Example Source",
            url="https://example.com/feed.xml",
            category="WORLD",
            region="GLOBAL",
            source_type="PUBLISHER",
            enabled=enabled,
        )

    def test_save_and_reload_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"

            save_sources(
                [self.make_source()],
                path,
            )

            loaded = load_sources(path)

        self.assertEqual(len(loaded), 1)
        self.assertEqual(
            loaded[0].id,
            "example",
        )
        self.assertTrue(
            loaded[0].enabled
        )

    def test_update_enabled_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"

            save_sources(
                [self.make_source()],
                path,
            )

            updated = update_source_enabled(
                "example",
                False,
                path,
            )

            reloaded = load_sources(path)

        self.assertFalse(
            updated[0].enabled
        )
        self.assertFalse(
            reloaded[0].enabled
        )

    def test_duplicate_ids_are_rejected(self):
        source_one = self.make_source(
            source_id="duplicate"
        )
        source_two = self.make_source(
            source_id="duplicate"
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"

            with self.assertRaises(
                SourceRegistryError
            ):
                save_sources(
                    [source_one, source_two],
                    path,
                )

    def test_saved_json_is_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"

            save_sources(
                [self.make_source()],
                path,
            )

            content = json.loads(
                path.read_text(
                    encoding="utf-8"
                )
            )

        self.assertEqual(
            content[0]["name"],
            "Example Source",
        )


if __name__ == "__main__":
    unittest.main()
