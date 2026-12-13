import unittest
from unittest.mock import Mock, patch

from app.core.source import IntelligenceSource
from app.services.rss_collector import RSSCollector


TEST_FEED = b"""
<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Feed</title>
    <item>
      <title>First test report</title>
      <link>https://example.com/report-one?tracking=yes</link>
      <description><![CDATA[<p>First summary.</p>]]></description>
      <pubDate>Sat, 13 Dec 2026 12:00:00 GMT</pubDate>
    </item>
    <item>
      <title>Second test report</title>
      <link>https://example.com/report-two</link>
      <description>Second summary.</description>
      <pubDate>Sat, 13 Dec 2026 11:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>
"""


class RSSCollectorTests(unittest.TestCase):
    def setUp(self):
        self.source = IntelligenceSource(
            id="test-source",
            name="Test Source",
            url="https://example.com/feed.xml",
            category="WORLD",
            region="GLOBAL",
            source_type="PUBLISHER",
            enabled=True,
        )

    def test_collect_source_builds_articles(self):
        response = Mock()
        response.content = TEST_FEED
        response.raise_for_status.return_value = None

        collector = RSSCollector()

        with patch.object(
            collector.session,
            "get",
            return_value=response,
        ):
            articles = collector.collect_source(self.source)

        self.assertEqual(len(articles), 2)
        self.assertEqual(
            articles[0].title,
            "First test report",
        )
        self.assertEqual(
            articles[0].source,
            "Test Source",
        )
        self.assertEqual(
            articles[0].summary,
            "First summary.",
        )

    def test_canonical_url_removes_query_and_fragment(self):
        result = RSSCollector.canonicalize_url(
            "https://Example.com/report/?x=1#section"
        )

        self.assertEqual(
            result,
            "https://example.com/report",
        )

    def test_html_is_removed_from_summary(self):
        result = RSSCollector.clean_html(
            "<p>Example <strong>summary</strong>.</p>"
        )

        self.assertEqual(
            result,
            "Example summary .",
        )


if __name__ == "__main__":
    unittest.main()
