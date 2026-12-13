from __future__ import annotations

from dataclasses import dataclass, field

from app.core.article import Article


@dataclass(frozen=True, slots=True)
class SignalDefinition:
    id: str
    name: str
    terms: tuple[str, ...] = ()
    regions: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()


@dataclass(slots=True)
class SignalResult:
    signal_id: str
    name: str
    level: str
    score: int
    report_count: int
    matching_terms: list[str] = field(
        default_factory=list
    )
    articles: list[Article] = field(
        default_factory=list
    )
    explanation: str = ""


DEFAULT_SIGNAL_DEFINITIONS = (
    SignalDefinition(
        id="ukraine",
        name="Ukraine",
        terms=(
            "ukraine",
            "ukrainian",
            "kyiv",
            "odesa",
            "crimea",
        ),
        regions=(
            "UKRAINE",
            "EUROPE",
        ),
    ),
    SignalDefinition(
        id="taiwan",
        name="Taiwan",
        terms=(
            "taiwan",
            "taiwan strait",
            "taipei",
        ),
        regions=(
            "TAIWAN",
            "ASIA-PACIFIC",
        ),
    ),
    SignalDefinition(
        id="middle-east",
        name="Middle East",
        terms=(
            "middle east",
            "israel",
            "gaza",
            "iran",
            "yemen",
            "red sea",
            "lebanon",
            "syria",
        ),
        regions=(
            "MIDDLE EAST",
        ),
    ),
    SignalDefinition(
        id="cyber",
        name="Cyber",
        terms=(
            "cyber",
            "ransomware",
            "malware",
            "data breach",
            "vulnerability",
            "exploited vulnerability",
            "intrusion",
        ),
        categories=(
            "CYBER",
            "TECHNOLOGY",
        ),
    ),
    SignalDefinition(
        id="infrastructure",
        name="Infrastructure",
        terms=(
            "critical infrastructure",
            "power grid",
            "water system",
            "telecommunications",
            "pipeline",
            "transportation system",
            "industrial control system",
        ),
        categories=(
            "INFRASTRUCTURE",
            "EMERGENCY",
        ),
    ),
    SignalDefinition(
        id="public-safety",
        name="Public Safety",
        terms=(
            "public safety",
            "emergency",
            "evacuation",
            "disaster declaration",
            "outbreak",
            "hurricane",
            "earthquake",
            "wildfire",
            "flood",
        ),
        categories=(
            "EMERGENCY",
            "PUBLIC HEALTH",
            "JUSTICE",
            "HOMELAND",
        ),
    ),
)


class GlobalSignalEngine:
    def __init__(
        self,
        definitions=DEFAULT_SIGNAL_DEFINITIONS,
    ):
        self.definitions = tuple(definitions)

    def evaluate(
        self,
        articles,
        watchlist_matches=None,
    ):
        valid_articles = [
            article
            for article in articles
            if isinstance(article, Article)
        ]

        watchlist_matches = list(
            watchlist_matches or []
        )

        return [
            self.evaluate_signal(
                definition,
                valid_articles,
                watchlist_matches,
            )
            for definition in self.definitions
        ]

    def evaluate_signal(
        self,
        definition,
        articles,
        watchlist_matches,
    ):
        matched_articles = []
        matched_terms = set()

        for article in articles:
            article_terms = self.article_matches(
                definition,
                article,
            )

            if not article_terms:
                continue

            matched_articles.append(article)
            matched_terms.update(article_terms)

        unique_articles = self.unique_articles(
            matched_articles
        )

        watchlist_bonus = self.watchlist_bonus(
            unique_articles,
            watchlist_matches,
        )

        score = (
            len(unique_articles) * 10
            + len(matched_terms) * 2
            + watchlist_bonus
        )

        level = self.level_for_score(score)

        explanation = self.build_explanation(
            definition,
            unique_articles,
            sorted(matched_terms),
            watchlist_bonus,
        )

        return SignalResult(
            signal_id=definition.id,
            name=definition.name,
            level=level,
            score=score,
            report_count=len(unique_articles),
            matching_terms=sorted(matched_terms),
            articles=unique_articles,
            explanation=explanation,
        )

    @staticmethod
    def article_matches(
        definition,
        article,
    ):
        searchable_text = " ".join(
            [
                article.title,
                article.summary,
                article.source,
                article.region,
                article.category,
            ]
        ).casefold()

        article_region = article.region.upper()
        article_category = article.category.upper()

        matched_terms = [
            term
            for term in definition.terms
            if term.casefold() in searchable_text
        ]

        region_match = (
            article_region in definition.regions
            if definition.regions
            else False
        )

        category_match = (
            article_category in definition.categories
            if definition.categories
            else False
        )

        if not (
            matched_terms
            or region_match
            or category_match
        ):
            return []

        reasons = list(matched_terms)

        if region_match:
            reasons.append(
                f"region:{article_region}"
            )

        if category_match:
            reasons.append(
                f"category:{article_category}"
            )

        return reasons

    @staticmethod
    def unique_articles(articles):
        unique = []
        seen = set()

        for article in articles:
            key = (
                article.url.strip().casefold()
                or article.title.strip().casefold()
            )

            if not key or key in seen:
                continue

            seen.add(key)
            unique.append(article)

        return unique

    @staticmethod
    def watchlist_bonus(
        articles,
        watchlist_matches,
    ):
        article_urls = {
            article.url.strip().casefold()
            for article in articles
            if article.url.strip()
        }

        matched_urls = {
            match.article.url.strip().casefold()
            for match in watchlist_matches
            if (
                getattr(match, "article", None)
                and match.article.url.strip()
                .casefold() in article_urls
            )
        }

        return len(matched_urls) * 3

    @staticmethod
    def level_for_score(score):
        if score <= 0:
            return "NO SIGNAL"

        if score < 25:
            return "LOW"

        if score < 55:
            return "GUARDED"

        if score < 95:
            return "ELEVATED"

        if score < 150:
            return "HIGH"

        return "CRITICAL"

    @staticmethod
    def build_explanation(
        definition,
        articles,
        matching_terms,
        watchlist_bonus,
    ):
        if not articles:
            return (
                f"No collected reports currently match "
                f"{definition.name}."
            )

        explanation = (
            f"{len(articles)} unique collected report"
        )

        if len(articles) != 1:
            explanation += "s"

        explanation += (
            f" matched the configured "
            f"{definition.name} rules."
        )

        if matching_terms:
            explanation += (
                " Matched indicators: "
                + ", ".join(matching_terms[:8])
                + "."
            )

        if watchlist_bonus:
            explanation += (
                f" Watchlist overlap contributed "
                f"{watchlist_bonus} score points."
            )

        return explanation
