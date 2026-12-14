from __future__ import annotations
import json
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QHBoxLayout, QHeaderView
from app.services.source_registry import load_sources
from app.services.watchlist_registry import load_watchlists

ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = ROOT / "resources" / "world.geojson"

class LiveSystemStatusPage(QWidget):
    def __init__(self, application_state):
        super().__init__()
        self.application_state = application_state
        title = QLabel("System Status")
        title.setObjectName("pageTitle")
        description = QLabel("Local component health and last reported application state. No external probes are performed.")
        description.setObjectName("pageDescription")
        description.setWordWrap(True)
        self.summary = QLabel("Reading application state...")
        self.summary.setObjectName("sourceSummary")
        self.refresh_button = QPushButton("Refresh Status")
        self.refresh_button.clicked.connect(self.refresh_status)
        controls = QHBoxLayout()
        controls.addWidget(self.summary, 1)
        controls.addWidget(self.refresh_button)
        self.table = QTableWidget(0, 3)
        self.table.setObjectName("dataTable")
        self.table.setHorizontalHeaderLabels(["Component", "State", "Details"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setWordWrap(True)
        note = QLabel("'Idle' means no collection has been observed this session. A successful feed refresh does not guarantee every source is reachable. No Archive database is required.")
        note.setObjectName("pageDescription")
        note.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(title)
        layout.addWidget(description)
        layout.addLayout(controls)
        layout.addWidget(self.table, 1)
        layout.addWidget(note)
        self.application_state.snapshot_changed.connect(self.refresh_status)
        self.application_state.articles_changed.connect(self.refresh_status)
        self.application_state.watchlist_matches_changed.connect(self.refresh_status)
        self.application_state.signals_changed.connect(self.refresh_status)
        self.refresh_status()

    def refresh_status(self, *args):
        snapshot = self.application_state.snapshot
        rows = []
        rows.append(("Application core", "Running", "The Network desktop is active"))
        rss = str(snapshot.rss_state)
        rows.append(("RSS collection", rss, f"{snapshot.article_count} reports in memory; last refresh: {snapshot.last_refresh}"))
        try:
            sources = load_sources()
            enabled = sum(bool(s.enabled) for s in sources)
            rows.append(("Source registry", "Ready", f"{enabled} enabled of {len(sources)} configured; last collection failures: {snapshot.source_failures}"))
        except Exception as error:
            rows.append(("Source registry", "Error", str(error)[:240]))
        try:
            watchlists = load_watchlists()
            enabled = sum(bool(w.enabled) for w in watchlists)
            rows.append(("Watchlists", "Ready", f"{enabled} enabled of {len(watchlists)} configured; {len(self.application_state.watchlist_match_records)} current matches"))
        except Exception as error:
            rows.append(("Watchlists", "Error", str(error)[:240]))
        rows.append(("Network Chat", str(snapshot.chat_state), "Current client connection state, not a server health probe"))
        if MAP_PATH.is_file():
            try:
                data = json.loads(MAP_PATH.read_text(encoding="utf-8-sig"))
                if data.get("type") != "FeatureCollection" or not data.get("features"):
                    raise ValueError("Missing valid GeoJSON features")
                rows.append(("Operations Map", "Data available", f"{len(data['features'])} country features; {snapshot.article_count} articles available for mapping"))
            except (OSError, ValueError, TypeError) as error:
                rows.append(("Operations Map", "Error", str(error)[:240]))
        else:
            rows.append(("Operations Map", "Unavailable", "resources/world.geojson not found"))
        signals = list(self.application_state.signal_results)
        rows.append(("Global Signals", "Calculated" if snapshot.last_refresh != "Never" else "Idle", f"{len(signals)} signal categories; derived from current reports"))
        self.table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for column, text in enumerate(row):
                item = QTableWidgetItem(str(text))
                item.setToolTip(str(text)[:500])
                self.table.setItem(row_index, column, item)
        self.table.resizeRowsToContents()
        errors = sum(state in ("Error", "Unavailable") for _, state, _ in rows)
        self.summary.setText(f"{len(rows)} components  |  {errors} reported errors  |  Updated from current state")
