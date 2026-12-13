from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from PySide6.QtCore import QObject, Signal

from app.services.signal_engine import GlobalSignalEngine
from app.services.watchlist_matcher import WatchlistMatcher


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
    signal_results: list[object] = field(
        default_factory=list
    )


class ApplicationState(QObject):
    snapshot_changed = Signal(object)
    articles_changed = Signal(list)
    sources_changed = Signal(int, int)
    chat_state_changed = Signal(str)
    watchlists_changed = Signal(int)
    watchlist_matches_changed = Signal(list)
    archive_changed = Signal(int)
    signals_changed = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.snapshot = NetworkSnapshot()
        self.articles = []
        self.watchlist_match_records = []
        self.signal_results = []

    def update_collection(self, result):
        self.articles = list(result.articles)

        self.snapshot.article_count = len(
            self.articles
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
            self.articles[:8]
        )

        self.snapshot.last_refresh = datetime.now(
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC")

        matcher = WatchlistMatcher()

        self.watchlist_match_records = matcher.evaluate(
            self.articles
        )

        self.snapshot.watchlist_matches = len(
            self.watchlist_match_records
        )

        signal_engine = GlobalSignalEngine()

        self.signal_results = signal_engine.evaluate(
            self.articles,
            self.watchlist_match_records,
        )

        self.snapshot.signal_results = list(
            self.signal_results
        )

        self.articles_changed.emit(
            list(self.articles)
        )

        self.sources_changed.emit(
            result.sources_succeeded,
            len(result.failures),
        )

        self.watchlists_changed.emit(
            self.snapshot.watchlist_matches
        )

        self.watchlist_matches_changed.emit(
            list(self.watchlist_match_records)
        )

        self.signals_changed.emit(
            list(self.signal_results)
        )

        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_chat_state(self, state):
        state = str(state).strip() or "Disconnected"

        self.snapshot.chat_state = state

        self.chat_state_changed.emit(state)
        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_watchlist_matches(self, count):
        count = max(0, int(count))

        self.snapshot.watchlist_matches = count

        self.watchlists_changed.emit(count)
        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_archive_count(self, count):
        count = max(0, int(count))

        self.snapshot.archive_count = count

        self.archive_changed.emit(count)
        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_database_state(self, state):
        self.snapshot.database_state = (
            str(state).strip() or "Unknown"
        )

        self.snapshot_changed.emit(
            self.snapshot
        )

    def set_map_state(self, state):
        self.snapshot.map_state = (
            str(state).strip() or "Unknown"
        )

        self.snapshot_changed.emit(
            self.snapshot
        )
