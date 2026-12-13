import unittest

from app.services.source_registry import (
    get_enabled_sources,
    load_sources,
)


class SourceRegistryTests(unittest.TestCase):
    def test_registry_loads_sources(self):
        sources = load_sources()
        self.assertGreaterEqual(
            len(sources),
            1,
        )

    def test_enabled_sources_have_unique_ids(self):
        sources = get_enabled_sources()
        source_ids = [source.id for source in sources]

        self.assertEqual(len(source_ids), len(set(source_ids)))

    def test_source_urls_use_http(self):
        for source in load_sources():
            self.assertTrue(
                source.url.startswith(("https://", "http://"))
            )


if __name__ == "__main__":
    unittest.main()

