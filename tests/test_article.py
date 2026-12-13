import unittest

from app.core.article import Article


class ArticleTests(unittest.TestCase):
    def test_article_normalizes_fields(self):
        article = Article(
            title="  Test headline  ",
            url="https://example.com/report",
            source="  Example Source  ",
            region="united states",
            category="cyber",
            priority_score=-10,
        )

        self.assertEqual(article.title, "Test headline")
        self.assertEqual(article.source, "Example Source")
        self.assertEqual(article.region, "UNITED STATES")
        self.assertEqual(article.category, "CYBER")
        self.assertEqual(article.priority_score, 0)

    def test_article_requires_title(self):
        with self.assertRaises(ValueError):
            Article(
                title="",
                url="https://example.com/report",
                source="Example Source",
            )

    def test_dictionary_export(self):
        article = Article(
            title="Test headline",
            url="https://example.com/report",
            source="Example Source",
        )

        exported = article.to_dictionary()

        self.assertEqual(exported["title"], "Test headline")
        self.assertEqual(exported["category"], "UNCLASSIFIED")


if __name__ == "__main__":
    unittest.main()
