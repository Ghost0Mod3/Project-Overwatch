from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import unescape
from urllib.parse import urlsplit, urlunsplit

import feedparser
import requests

from app.core.article import Article
from app.core.source import IntelligenceSource
from app.services.source_registry import get_enabled_sources


@dataclass(slots=True)
class SourceFailure:
    source_id: str
    source_name: str
    message: str


@dataclass(slots=True)
class CollectionResult:
    articles: list[Article] = field(default_factory=list)
    failures: list[SourceFailure] = field(default_factory=list)
    sources_attempted: int = 0
    sources_succeeded: int = 0


class RSSCollector:
    def __init__(
        self,
        timeout_seconds: int = 12,
        max_articles_per_source: int = 10,
    ):
        self.timeout_seconds = timeout_seconds
        self.max_articles_per_source = max_articles_per_source

        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "TheNetwork/0.1 "
                    "Windows public-source RSS monitor"
                )
            }
        )

    def collect(self) -> CollectionResult:
        sources = get_enabled_sources()

        result = CollectionResult(
            sources_attempted=len(sources),
        )

        seen_urls: set[str] = set()
        seen_titles: set[str] = set()

        for source in sources:
            try:
                source_articles = self.collect_source(source)
                result.sources_succeeded += 1
            except Exception as error:
                result.failures.append(
                    SourceFailure(
                        source_id=source.id,
                        source_name=source.name,
                        message=str(error),
                    )
                )
                continue

            for article in source_articles:
                canonical_url = self.canonicalize_url(article.url)
                normalized_title = self.normalize_title(article.title)

                if canonical_url and canonical_url in seen_urls:
                    continue

                if normalized_title and normalized_title in seen_titles:
                    continue

                if canonical_url:
                    seen_urls.add(canonical_url)

                if normalized_title:
                    seen_titles.add(normalized_title)

                result.articles.append(article)

        result.articles.sort(
            key=lambda article: article.published_at or "",
            reverse=True,
        )

        return result

    def collect_source(
        self,
        source: IntelligenceSource,
    ) -> list[Article]:
        try:
            response = self.session.get(
                source.url,
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
        except requests.RequestException as error:
            raise RuntimeError(
                f"Request failed: {error}"
            ) from error

        parsed = feedparser.parse(response.content)

        if getattr(parsed, "bozo", False) and not parsed.entries:
            parser_error = getattr(
                parsed,
                "bozo_exception",
                "Unknown feed parsing error",
            )
            raise RuntimeError(
                f"Feed parsing failed: {parser_error}"
            )

        articles: list[Article] = []

        for entry in parsed.entries[
            : self.max_articles_per_source
        ]:
            title = self.clean_text(
                entry.get("title", "")
            )
            url = str(
                entry.get("link", "")
            ).strip()

            if not title or not url:
                continue

            summary = self.clean_html(
                entry.get(
                    "summary",
                    entry.get("description", ""),
                )
            )

            published = str(
                entry.get(
                    "published",
                    entry.get("updated", ""),
                )
            ).strip()

            articles.append(
                Article(
                    title=title,
                    url=url,
                    source=source.name,
                    summary=summary,
                    published_at=published,
                    region=source.region,
                    category=source.category,
                )
            )

        return articles

    @staticmethod
    def clean_text(value: str) -> str:
        value = unescape(str(value or ""))
        return re.sub(r"\s+", " ", value).strip()

    @classmethod
    def clean_html(cls, value: str) -> str:
        without_tags = re.sub(
            r"<[^>]+>",
            " ",
            str(value or ""),
        )
        return cls.clean_text(without_tags)

    @classmethod
    def normalize_title(cls, value: str) -> str:
        return cls.clean_text(value).casefold()

    @staticmethod
    def canonicalize_url(value: str) -> str:
        value = str(value or "").strip()

        if not value:
            return ""

        parts = urlsplit(value)

        return urlunsplit(
            (
                parts.scheme.casefold(),
                parts.netloc.casefold(),
                parts.path.rstrip("/"),
                "",
                "",
            )
        )
