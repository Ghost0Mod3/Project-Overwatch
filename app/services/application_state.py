from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from PySide6.QtCore import QObject, Signal


@dataclass(slots=True)
class NetworkSnapshot:
    article_count: int = 0
    source_count: int = 0
    source_failures: int = 0
    watchlist_matches: int = 0

    archive_count: int = 0

    rss_state: str = "Idle"
    chat_state: str = "Disconnected"
    database_state: str = "Not connected"
    map_state: str = "Not connected"

    last_refresh: str = "Never"

    recent_articles: list[object] = field(
        default_factory=list
    )


class ApplicationState(QObject):
    snapshot_changed = Signal(object)
    articles_changed = Signal(list)
    sources_changed = Signal(int, int)
    chat_state_changed = Signal(str)
    watchlists_changed = Signal(int)
    archive_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.snapshot = NetworkSnapshot()

    def update_collection(self, result):
        self.snapshot.article_count = len(
            result.articles
        )
        self.snapshot.source_count = (
            result.sources_succeeded
        )
        self.snapshot.source_failures = len(
            result.failures
        )
        self.snapshot.rss_state = (
            "Online"
            if result.sources_succeeded > 0
            else "Unavailable"
        )

        self.snapshot.recent_articles = list(
            result.articles[:8]
        )

        self.snapshot.last_refresh = datetime.now(
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC")

        self.articles_changed.emit(
            list(result.articles)
        )
        self.sources_changed.emit(
            result.sources_succeeded,
            len(result.failures),
        )
        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_chat_state(self, state: str):
        state = str(state).strip() or "Disconnected"

        self.snapshot.chat_state = state
        self.chat_state_changed.emit(state)
        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_watchlist_matches(self, count: int):
        count = max(0, int(count))

        self.snapshot.watchlist_matches = count
        self.watchlists_changed.emit(count)
        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_archive_count(self, count: int):
        count = max(0, int(count))

        self.snapshot.archive_count = count
        self.archive_changed.emit(count)
        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_database_state(self, state: str):
        self.snapshot.database_state = (
            str(state).strip() or "Unknown"
        )
        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_map_state(self, state: str):
        self.snapshot.map_state = (
            str(state).strip() or "Unknown"
        )
        self.snapshot_changed.emit(
            self.snapshot
        )

