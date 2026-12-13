from __future__ import annotations

from dataclasses import dataclass

from app.core.article import Article
from app.core.watchlist import Watchlist
from app.services.watchlist_registry import (
    get_enabled_watchlists,
)


@dataclass(slots=True)
class WatchlistMatch:
    watchlist_id: str
    watchlist_name: str
    article: Article
    matching_terms: list[str]

    def to_dictionary(self):
        return {
            "watchlist_id": self.watchlist_id,
            "watchlist_name": self.watchlist_name,
            "article": self.article.to_dictionary(),
            "matching_terms": list(
                self.matching_terms
            ),
        }


class WatchlistMatcher:
    def evaluate(
        self,
        articles,
        watchlists=None,
    ):
        if watchlists is None:
            watchlists = get_enabled_watchlists()

        enabled_watchlists = [
            watchlist
            for watchlist in watchlists
            if watchlist.enabled
        ]

        matches = []

        for watchlist in enabled_watchlists:
            for article in articles:
                if not isinstance(article, Article):
                    continue

                if not watchlist.matches_article(article):
                    continue

                matches.append(
                    WatchlistMatch(
                        watchlist_id=watchlist.id,
                        watchlist_name=watchlist.name,
                        article=article,
                        matching_terms=(
                            watchlist.matching_terms(
                                article
                            )
                        ),
                    )
                )

        return matches

    @staticmethod
    def group_by_watchlist(matches):
        grouped = {}

        for match in matches:
            grouped.setdefault(
                match.watchlist_id,
                [],
            ).append(match)

        return grouped

    @staticmethod
    def unique_articles(matches):
        articles = []
        seen_urls = set()

        for match in matches:
            article = match.article
            url_key = article.url.strip().casefold()

            if not url_key:
                continue

            if url_key in seen_urls:
                continue

            seen_urls.add(url_key)
            articles.append(article)

        return articles
