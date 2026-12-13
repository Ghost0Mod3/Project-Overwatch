from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


VALID_MATCH_MODES = frozenset(
    {
        "ANY",
        "ALL",
    }
)


@dataclass(slots=True)
class Watchlist:
    id: str
    name: str
    terms: list[str]

    match_mode: str = "ANY"
    regions: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    enabled: bool = True

    def __post_init__(self):
        self.id = self.normalize_id(self.id)
        self.name = self.normalize_text(self.name)

        self.terms = self.normalize_unique_list(
            self.terms,
            uppercase=False,
        )

        self.match_mode = self.normalize_text(
            self.match_mode
        ).upper()

        self.regions = self.normalize_unique_list(
            self.regions,
            uppercase=True,
        )

        self.categories = self.normalize_unique_list(
            self.categories,
            uppercase=True,
        )

        self.sources = self.normalize_unique_list(
            self.sources,
            uppercase=False,
        )

        self.enabled = bool(self.enabled)

        self.validate()

    def validate(self) -> None:
        if not self.id:
            raise ValueError(
                "Watchlist ID cannot be empty."
            )

        if not self.name:
            raise ValueError(
                "Watchlist name cannot be empty."
            )

        if not self.terms:
            raise ValueError(
                "Watchlist must contain at least one term."
            )

        if self.match_mode not in VALID_MATCH_MODES:
            raise ValueError(
                "Watchlist match mode must be ANY or ALL."
            )

    def matches_article(self, article: Any) -> bool:
        if not self.enabled:
            return False

        article_region = self.normalize_text(
            getattr(article, "region", "")
        ).upper()

        article_category = self.normalize_text(
            getattr(article, "category", "")
        ).upper()

        article_source = self.normalize_text(
            getattr(article, "source", "")
        )

        if (
            self.regions
            and article_region not in self.regions
        ):
            return False

        if (
            self.categories
            and article_category not in self.categories
        ):
            return False

        if (
            self.sources
            and not any(
                source.casefold()
                == article_source.casefold()
                for source in self.sources
            )
        ):
            return False

        searchable_text = " ".join(
            [
                str(getattr(article, "title", "")),
                str(getattr(article, "summary", "")),
                str(getattr(article, "source", "")),
                article_region,
                article_category,
            ]
        ).casefold()

        term_matches = [
            term.casefold() in searchable_text
            for term in self.terms
        ]

        if self.match_mode == "ALL":
            return all(term_matches)

        return any(term_matches)

    def matching_terms(
        self,
        article: Any,
    ) -> list[str]:
        searchable_text = " ".join(
            [
                str(getattr(article, "title", "")),
                str(getattr(article, "summary", "")),
                str(getattr(article, "source", "")),
                str(getattr(article, "region", "")),
                str(getattr(article, "category", "")),
            ]
        ).casefold()

        return [
            term
            for term in self.terms
            if term.casefold() in searchable_text
        ]

    def to_dictionary(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def normalize_text(value: Any) -> str:
        return " ".join(
            str(value or "").split()
        ).strip()

    @classmethod
    def normalize_id(cls, value: Any) -> str:
        normalized = cls.normalize_text(
            value
        ).casefold()

        allowed_characters = []

        for character in normalized:
            if character.isalnum():
                allowed_characters.append(character)
            elif character in ("-", "_"):
                allowed_characters.append(character)
            elif character.isspace():
                allowed_characters.append("-")

        result = "".join(allowed_characters)

        while "--" in result:
            result = result.replace("--", "-")

        return result.strip("-_")

    @classmethod
    def normalize_unique_list(
        cls,
        values: Any,
        *,
        uppercase: bool,
    ) -> list[str]:
        if values is None:
            return []

        if isinstance(values, str):
            values = [values]

        normalized_values = []
        seen_values = set()

        for value in values:
            normalized = cls.normalize_text(value)

            if uppercase:
                normalized = normalized.upper()

            comparison_key = normalized.casefold()

            if (
                normalized
                and comparison_key not in seen_values
            ):
                seen_values.add(comparison_key)
                normalized_values.append(normalized)

        return normalized_values
