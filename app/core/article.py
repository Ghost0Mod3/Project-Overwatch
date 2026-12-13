from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class Article:
    title: str
    url: str
    source: str

    summary: str = ""
    published_at: str = ""
    retrieved_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    region: str = "GLOBAL"
    category: str = "UNCLASSIFIED"
    priority_score: int = 0

    matched_keywords: list[str] = field(default_factory=list)
    classifications: list[str] = field(default_factory=list)
    watchlist_matches: list[str] = field(default_factory=list)

    bookmarked: bool = False
    notes: str = ""

    def __post_init__(self):
        self.title = self.title.strip()
        self.url = self.url.strip()
        self.source = self.source.strip()

        self.summary = self.summary.strip()
        self.region = self.region.strip().upper() or "GLOBAL"
        self.category = self.category.strip().upper() or "UNCLASSIFIED"

        self.priority_score = max(0, int(self.priority_score))

        if not self.title:
            raise ValueError("Article title cannot be empty.")

        if not self.url:
            raise ValueError("Article URL cannot be empty.")

        if not self.source:
            raise ValueError("Article source cannot be empty.")

    def to_dictionary(self) -> dict[str, Any]:
        return asdict(self)
