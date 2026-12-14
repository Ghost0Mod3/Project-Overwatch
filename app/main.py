from app.ui.system_status_page import LiveSystemStatusPage
from app.ui.settings_page import SettingsPage, load_app_settings
import sys
from html import escape
from pathlib import Path

from app.services.irc_client import (
    ChatConfig,
    IRCClientThread,
    load_chat_config,
)
from app.services.application_state import ApplicationState
from app.services.source_registry import (
    SourceRegistryError,
    load_sources,
    save_sources,
)
from app.ui.operations_map_widget import OperationsMapWidget

from app.core.watchlist import Watchlist
from app.services.watchlist_matcher import WatchlistMatcher
from app.services.watchlist_registry import (
    WatchlistRegistryError,
    add_watchlist,
    load_watchlists,
    update_watchlist,
)

from PySide6.QtCore import Qt, QTimer, Signal, QUrl
from PySide6.QtGui import QIcon, QPixmap, QDesktopServices
from app.services.rss_worker import RSSCollectionThread

from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStatusBar,
    QTabWidget,
    QTextBrowser,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


APP_ROOT = Path(__file__).resolve().parent.parent
LOGO_PATH = APP_ROOT / "resources" / "network_logo.png"


class SectionPanel(QFrame):
    def __init__(self, title: str):
        super().__init__()

        self.setObjectName("sectionPanel")

        self.title_label = QLabel(title)
        self.title_label.setObjectName("sectionTitle")

        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(14, 10, 14, 14)
        self.content_layout.setSpacing(8)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.title_label)
        layout.addLayout(self.content_layout, 1)


class DashboardPage(QWidget):
    def __init__(self, open_tab, application_state):
        super().__init__()

        self.open_tab = open_tab
        self.application_state = application_state

        logo = QLabel()
        logo.setObjectName("dashboardLogo")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        pixmap = QPixmap(str(LOGO_PATH))

        if not pixmap.isNull():
            logo.setPixmap(
                pixmap.scaled(
                    420,
                    420,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            logo.setText("THE NETWORK")

        title = QLabel("THE NETWORK")
        title.setObjectName("dashboardTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("Global Intelligence System")
        subtitle.setObjectName("dashboardSubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        identity_layout = QVBoxLayout()
        identity_layout.setSpacing(5)
        identity_layout.addWidget(logo)
        identity_layout.addWidget(title)
        identity_layout.addWidget(subtitle)

        identity = QFrame()
        identity.setObjectName("identityPanel")
        identity.setLayout(identity_layout)

        status_panel = SectionPanel("Network Status")

        self.core_value = self.create_status_value(
            "Core",
            "Online",
        )
        self.rss_value = self.create_status_value(
            "Collection",
            "Idle",
        )
        self.article_value = self.create_status_value(
            "Articles",
            "0",
        )
        self.source_value = self.create_status_value(
            "Sources",
            "0",
        )
        self.chat_value = self.create_status_value(
            "Network Chat",
            "Disconnected",
        )
        self.refresh_value = self.create_status_value(
            "Last refresh",
            "Never",
        )

        status_grid = QGridLayout()
        status_grid.setHorizontalSpacing(30)
        status_grid.setVerticalSpacing(12)

        status_grid.addWidget(self.core_value, 0, 0)
        status_grid.addWidget(self.rss_value, 0, 1)
        status_grid.addWidget(self.article_value, 1, 0)
        status_grid.addWidget(self.source_value, 1, 1)
        status_grid.addWidget(self.chat_value, 2, 0)
        status_grid.addWidget(self.refresh_value, 2, 1)

        status_panel.content_layout.addLayout(status_grid)

        recent_panel = SectionPanel("Recent Intelligence")

        self.recent_list = QListWidget()
        self.recent_list.setObjectName("dashboardRecentList")
        self.recent_list.addItem(
            "No reports collected. Open Active Events and select Refresh."
        )
        self.recent_list.setEnabled(False)
        self.recent_list.setToolTip(
            "Double-click an article to open its original source."
        )
        self.recent_list.itemDoubleClicked.connect(
            self.open_recent_article
        )

        recent_panel.content_layout.addWidget(
            self.recent_list,
            1,
        )

        actions_panel = SectionPanel("Open Workspace")

        actions = [
            ("Active Events", 1),
            ("Global Signals", 2),
            ("Operations Map", 3),
            ("Watchlists", 4),
            ("System Status", 5),
            ("Network Chat", 6),
            ("Archive", 7),
            ("OSINT", 8),
            ("Sources", 9),
            ("Settings", 10),
        ]

        action_grid = QGridLayout()
        action_grid.setSpacing(8)

        for index, (text, tab_index) in enumerate(actions):
            button = QPushButton(text)
            button.setObjectName("workspaceButton")
            button.clicked.connect(
                lambda checked=False, target=tab_index:
                self.open_tab(target)
            )

            action_grid.addWidget(
                button,
                index // 2,
                index % 2,
            )

        actions_panel.content_layout.addLayout(action_grid)

        right_column = QVBoxLayout()
        right_column.setSpacing(12)
        right_column.addWidget(status_panel)
        right_column.addWidget(recent_panel, 1)
        right_column.addWidget(actions_panel)

        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(identity, 3)
        body.addLayout(right_column, 2)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.addLayout(body)

        self.application_state.snapshot_changed.connect(
            self.update_snapshot
        )
        self.application_state.articles_changed.connect(
            self.update_recent_articles
        )

        self.update_snapshot(
            self.application_state.snapshot
        )

    @staticmethod
    def create_status_value(
        name: str,
        value: str,
    ) -> QWidget:
        widget = QWidget()

        name_label = QLabel(name)
        name_label.setObjectName("statusName")

        value_label = QLabel(value)
        value_label.setObjectName("statusValue")
        value_label.setProperty("valueLabel", True)

        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(name_label)
        layout.addWidget(value_label)

        widget.value_label = value_label
        return widget

    def update_snapshot(self, snapshot):
        self.rss_value.value_label.setText(
            snapshot.rss_state
        )
        self.article_value.value_label.setText(
            str(snapshot.article_count)
        )

        source_text = str(snapshot.source_count)

        if snapshot.source_failures:
            source_text += (
                f" active, {snapshot.source_failures} failed"
            )

        self.source_value.value_label.setText(
            source_text
        )
        self.chat_value.value_label.setText(
            snapshot.chat_state
        )
        self.refresh_value.value_label.setText(
            snapshot.last_refresh
        )

    def update_recent_articles(self, articles):
        self.recent_list.clear()

        recent_articles = list(articles[:8])

        if not recent_articles:
            self.recent_list.addItem(
                "No reports currently available."
            )
            self.recent_list.setEnabled(False)
            return

        self.recent_list.setEnabled(True)

        for article in recent_articles:
            item = QListWidgetItem(
                f"{article.source}  |  {article.title}"
            )
            item.setToolTip(
                article.summary or article.title
            )
            item.setData(
                Qt.ItemDataRole.UserRole,
                article.url,
            )
            self.recent_list.addItem(item)


    def open_recent_article(self, item):
        if item is None:
            return

        self.open_external_article(
            item.data(Qt.ItemDataRole.UserRole)
        )

    @staticmethod
    def open_external_article(url):
        url = str(url or "").strip()

        if not url:
            return

        parsed_url = QUrl(url)

        if (
            not parsed_url.isValid()
            or parsed_url.scheme().casefold()
            not in ("http", "https")
        ):
            return

        QDesktopServices.openUrl(parsed_url)


class ActiveEventsPage(QWidget):
    collection_completed = Signal(object)

    def __init__(self, application_state):
        super().__init__()

        self.application_state = application_state
        self.all_articles = []
        self.collection_thread = None

        heading = QLabel("Active Events")
        heading.setObjectName("pageTitle")

        search = QLineEdit()
        search.setPlaceholderText(
            "Search headline, source, region, or classification"
        )

        region_filter = QComboBox()
        region_filter.addItems(
            [
                "All regions",
                "Global",
                "United States",
                "Europe",
                "Middle East",
                "Asia-Pacific",
            ]
        )

        severity_filter = QComboBox()
        severity_filter.addItems(
            [
                "All priorities",
                "Critical",
                "High",
                "Elevated",
                "Guarded",
                "Low",
            ]
        )

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("primaryButton")
        self.refresh_button.clicked.connect(self.refresh_articles)

        controls = QHBoxLayout()
        controls.addWidget(search, 1)
        controls.addWidget(region_filter)
        controls.addWidget(severity_filter)
        controls.addWidget(self.refresh_button)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            [
                "Priority",
                "Headline",
                "Source",
                "Region",
                "Published",
                "Score",
            ]
        )
        self.table.setObjectName("dataTable")
        self.table.setToolTip(
            "Double-click an article row to open its original source."
        )
        self.table.cellDoubleClicked.connect(
            self.open_article_row
        )
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        self.empty = QLabel(
            "No reports collected.\n"
            "Connect intelligence sources from the Sources tab."
        )
        self.empty.setObjectName("emptyState")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addLayout(controls)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.empty)



    def refresh_articles(self):
        if (
            self.collection_thread is not None
            and self.collection_thread.isRunning()
        ):
            return

        self.refresh_button.setEnabled(False)
        self.refresh_button.setText("Refreshing...")
        self.empty.setText("Collecting public-source reports...")
        self.empty.show()

        self.collection_thread = RSSCollectionThread(self)

        self.collection_thread.collection_finished.connect(
            self.handle_collection_result
        )
        self.collection_thread.collection_failed.connect(
            self.handle_collection_failure
        )
        self.collection_thread.finished.connect(
            self.collection_thread.deleteLater
        )

        self.collection_thread.start()

    def handle_collection_result(self, result):
        self.refresh_button.setEnabled(True)
        self.refresh_button.setText("Refresh")

        self.all_articles = result.articles
        self.populate_table(self.all_articles)

        article_count = len(result.articles)
        failure_count = len(result.failures)

        if article_count == 0:
            self.empty.setText(
                "No reports were collected.\n"
                f"Sources attempted: {result.sources_attempted}\n"
                f"Source failures: {failure_count}"
            )
        else:
            self.empty.setText(
                f"Loaded {article_count} reports from "
                f"{result.sources_succeeded} of "
                f"{result.sources_attempted} sources. "
                f"Failures: {failure_count}"
            )

        self.empty.show()
        self.application_state.update_collection(result)
        self.collection_completed.emit(result)
        self.collection_thread = None

    def handle_collection_failure(self, message):
        self.refresh_button.setEnabled(True)
        self.refresh_button.setText("Refresh")

        self.empty.setText(
            "Collection failed:\n" + str(message)
        )
        self.empty.show()

        self.collection_thread = None

    def populate_table(self, articles):
        self.table.setRowCount(len(articles))

        for row, article in enumerate(articles):
            priority = (
                str(article.priority_score)
                if article.priority_score > 0
                else "Unscored"
            )

            values = [
                priority,
                article.title,
                article.source,
                article.region,
                article.published_at,
                str(article.priority_score),
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(
                    article.summary or article.title
                )
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    article.url,
                )

                self.table.setItem(
                    row,
                    column,
                    item,
                )

        self.table.resizeColumnsToContents()


    def open_article_row(self, row, column):
        item = self.table.item(row, column)

        if item is None:
            item = self.table.item(row, 1)

        if item is None:
            return

        url = item.data(Qt.ItemDataRole.UserRole)

        if not url:
            headline_item = self.table.item(row, 1)

            if headline_item is not None:
                url = headline_item.data(
                    Qt.ItemDataRole.UserRole
                )

        self.open_external_article(url)

    @staticmethod
    def open_external_article(url):
        url = str(url or "").strip()

        if not url:
            return

        parsed_url = QUrl(url)

        if (
            not parsed_url.isValid()
            or parsed_url.scheme().casefold()
            not in ("http", "https")
        ):
            return

        QDesktopServices.openUrl(parsed_url)



class GlobalSignalsPage(QWidget):
    def __init__(self, application_state):
        super().__init__()

        self.application_state = application_state
        self.signal_results = []
        self.signal_cards = {}

        heading = QLabel("Global Signals")
        heading.setObjectName("pageTitle")

        description = QLabel(
            "News-derived attention levels based on collected reports, "
            "configured indicators, source metadata, and watchlist overlap. "
            "Signals are not independently verified threat assessments."
        )
        description.setObjectName("pageDescription")
        description.setWordWrap(True)

        self.last_updated_label = QLabel(
            "Waiting for an Active Events refresh."
        )
        self.last_updated_label.setObjectName(
            "signalUpdated"
        )

        self.signal_grid = QGridLayout()
        self.signal_grid.setSpacing(10)

        signal_names = [
            ("ukraine", "Ukraine"),
            ("taiwan", "Taiwan"),
            ("middle-east", "Middle East"),
            ("cyber", "Cyber"),
            ("infrastructure", "Infrastructure"),
            ("public-safety", "Public Safety"),
        ]

        for index, (signal_id, name) in enumerate(
            signal_names
        ):
            card = self.create_signal_card(
                signal_id,
                name,
            )

            self.signal_grid.addWidget(
                card,
                index // 3,
                index % 3,
            )

        details_panel = SectionPanel("Signal Analysis")

        self.signal_selector = QComboBox()
        self.signal_selector.addItems(
            [
                "Ukraine",
                "Taiwan",
                "Middle East",
                "Cyber",
                "Infrastructure",
                "Public Safety",
            ]
        )
        self.signal_selector.currentTextChanged.connect(
            self.update_selected_signal
        )

        self.explanation_label = QLabel(
            "Refresh Active Events to calculate signals."
        )
        self.explanation_label.setObjectName(
            "signalExplanation"
        )
        self.explanation_label.setWordWrap(True)

        self.score_label = QLabel(
            "Score: 0  |  Reports: 0"
        )
        self.score_label.setObjectName(
            "signalScore"
        )

        self.supporting_reports = QListWidget()
        self.supporting_reports.setObjectName(
            "signalReports"
        )
        self.supporting_reports.setToolTip(
            "Double-click a report to open its original source."
        )
        self.supporting_reports.itemDoubleClicked.connect(
            self.open_supporting_report
        )
        self.supporting_reports.addItem(
            "No supporting reports."
        )
        self.supporting_reports.setEnabled(False)

        details_panel.content_layout.addWidget(
            self.signal_selector
        )
        details_panel.content_layout.addWidget(
            self.score_label
        )
        details_panel.content_layout.addWidget(
            self.explanation_label
        )
        details_panel.content_layout.addWidget(
            self.supporting_reports,
            1,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(description)

        top_status = QHBoxLayout()
        top_status.addWidget(
            self.last_updated_label
        )
        top_status.addStretch()

        layout.addLayout(top_status)
        layout.addLayout(self.signal_grid)
        layout.addWidget(details_panel, 1)

        self.application_state.signals_changed.connect(
            self.update_signals
        )

        self.application_state.snapshot_changed.connect(
            self.update_snapshot
        )

        if self.application_state.signal_results:
            self.update_signals(
                self.application_state.signal_results
            )

    def create_signal_card(
        self,
        signal_id,
        name,
    ):
        panel = QFrame()
        panel.setObjectName("signalPanel")
        panel.setProperty(
            "signalLevel",
            "NO SIGNAL",
        )

        name_label = QLabel(name)
        name_label.setObjectName("signalRegion")

        level_label = QLabel("NO SIGNAL")
        level_label.setObjectName("signalLevel")

        score_label = QLabel(
            "Score 0  |  0 matching reports"
        )
        score_label.setObjectName("signalDetail")

        terms_label = QLabel(
            "No indicators matched"
        )
        terms_label.setObjectName("signalTerms")
        terms_label.setWordWrap(True)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(11, 9, 11, 9)
        layout.setSpacing(5)
        layout.addWidget(name_label)
        layout.addWidget(level_label)
        layout.addWidget(score_label)
        layout.addWidget(terms_label)

        panel.signal_id = signal_id
        panel.name_label = name_label
        panel.level_label = level_label
        panel.score_label = score_label
        panel.terms_label = terms_label

        self.signal_cards[signal_id] = panel

        return panel

    def update_snapshot(self, snapshot):
        self.last_updated_label.setText(
            "Last collection: "
            + str(snapshot.last_refresh)
        )

    def update_signals(self, results):
        self.signal_results = list(results)

        for result in self.signal_results:
            card = self.signal_cards.get(
                result.signal_id
            )

            if card is None:
                continue

            card.level_label.setText(
                result.level
            )

            report_word = (
                "report"
                if result.report_count == 1
                else "reports"
            )

            card.score_label.setText(
                f"Score {result.score}  |  "
                f"{result.report_count} matching "
                f"{report_word}"
            )

            visible_terms = [
                term
                for term in result.matching_terms
                if not term.startswith(
                    ("region:", "category:")
                )
            ]

            if visible_terms:
                card.terms_label.setText(
                    "Indicators: "
                    + ", ".join(visible_terms[:5])
                )
            else:
                metadata_terms = [
                    term
                    for term in result.matching_terms
                    if term.startswith(
                        ("region:", "category:")
                    )
                ]

                card.terms_label.setText(
                    "Matches: "
                    + ", ".join(metadata_terms[:4])
                    if metadata_terms
                    else "No indicators matched"
                )

            card.setProperty(
                "signalLevel",
                result.level,
            )

            card.style().unpolish(card)
            card.style().polish(card)
            card.update()

        self.update_selected_signal(
            self.signal_selector.currentText()
        )

    def update_selected_signal(self, name):
        selected = next(
            (
                result
                for result in self.signal_results
                if result.name == name
            ),
            None,
        )

        self.supporting_reports.clear()

        if selected is None:
            self.score_label.setText(
                "Score: 0  |  Reports: 0"
            )
            self.explanation_label.setText(
                "Refresh Active Events to calculate signals."
            )
            self.supporting_reports.addItem(
                "No supporting reports."
            )
            self.supporting_reports.setEnabled(False)
            return

        self.score_label.setText(
            f"Level: {selected.level}  |  "
            f"Score: {selected.score}  |  "
            f"Reports: {selected.report_count}"
        )

        self.explanation_label.setText(
            selected.explanation
        )

        if not selected.articles:
            self.supporting_reports.addItem(
                "No supporting reports."
            )
            self.supporting_reports.setEnabled(False)
            return

        self.supporting_reports.setEnabled(True)

        for article in selected.articles[:25]:
            item = QListWidgetItem(
                f"{article.source}  |  {article.title}"
            )

            item.setToolTip(
                article.summary or article.title
            )

            item.setData(
                Qt.ItemDataRole.UserRole,
                article.url,
            )

            self.supporting_reports.addItem(item)

    def open_supporting_report(self, item):
        if item is None:
            return

        url = str(
            item.data(
                Qt.ItemDataRole.UserRole
            )
            or ""
        ).strip()

        if not url:
            return

        parsed_url = QUrl(url)

        if (
            parsed_url.isValid()
            and parsed_url.scheme().casefold()
            in ("http", "https")
        ):
            QDesktopServices.openUrl(
                parsed_url
            )


class OperationsMapPage(QWidget):
    def __init__(self, application_state):
        super().__init__()

        self.application_state = application_state
        self.all_articles = []
        self.selected_marker = None

        heading = QLabel("Operations Map")
        heading.setObjectName("pageTitle")

        description = QLabel(
            "Geographic view of collected public-source reporting. "
            "Markers represent country or regional associations."
        )
        description.setObjectName("pageDescription")
        description.setWordWrap(True)

        self.refresh_label = QLabel(
            "Waiting for an Active Events refresh."
        )
        self.refresh_label.setObjectName(
            "mapStatusText"
        )

        self.mapped_label = QLabel(
            "Mapped regions: 0"
        )
        self.mapped_label.setObjectName(
            "mapMetric"
        )

        self.unlocated_label = QLabel(
            "Unlocated reports: 0"
        )
        self.unlocated_label.setObjectName(
            "mapMetric"
        )

        self.reset_button = QPushButton(
            "Reset View"
        )
        self.reset_button.clicked.connect(
            self.reset_map
        )

        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(self.refresh_label)
        controls.addStretch()
        controls.addWidget(self.mapped_label)
        controls.addWidget(self.unlocated_label)
        controls.addWidget(self.reset_button)

        self.map_widget = OperationsMapWidget()
        self.map_widget.setObjectName(
            "operationsMapWidget"
        )
        self.map_widget.marker_selected.connect(
            self.handle_marker_selected
        )
        self.map_widget.map_error.connect(
            self.handle_map_error
        )

        map_frame = QFrame()
        map_frame.setObjectName("mapCanvas")

        map_layout = QVBoxLayout(map_frame)
        map_layout.setContentsMargins(
            1,
            1,
            1,
            1,
        )
        map_layout.addWidget(
            self.map_widget
        )

        details_panel = SectionPanel(
            "Selected Region"
        )

        self.region_name = QLabel(
            "No region selected"
        )
        self.region_name.setObjectName(
            "selectedRegionName"
        )

        self.location_accuracy = QLabel(
            "Select a marker to inspect "
            "its associated reporting."
        )
        self.location_accuracy.setObjectName(
            "locationAccuracy"
        )
        self.location_accuracy.setWordWrap(True)

        self.region_report_count = QLabel(
            "Reports: 0"
        )
        self.region_report_count.setObjectName(
            "regionMetric"
        )

        self.region_watchlist_count = QLabel(
            "Watchlist matches: 0"
        )
        self.region_watchlist_count.setObjectName(
            "regionMetric"
        )

        details_panel.content_layout.addWidget(
            self.region_name
        )
        details_panel.content_layout.addWidget(
            self.location_accuracy
        )
        details_panel.content_layout.addWidget(
            self.region_report_count
        )
        details_panel.content_layout.addWidget(
            self.region_watchlist_count
        )

        category_panel = SectionPanel(
            "Category Breakdown"
        )

        self.category_list = QListWidget()
        self.category_list.setObjectName(
            "mapCategoryList"
        )
        self.category_list.addItem(
            "No region selected"
        )
        self.category_list.setEnabled(False)

        category_panel.content_layout.addWidget(
            self.category_list,
            1,
        )

        right_column = QVBoxLayout()
        right_column.setSpacing(10)
        right_column.addWidget(details_panel)
        right_column.addWidget(
            category_panel,
            1,
        )

        map_row = QHBoxLayout()
        map_row.setSpacing(10)
        map_row.addWidget(map_frame, 4)
        map_row.addLayout(right_column, 1)

        reports_panel = SectionPanel(
            "Supporting Reports"
        )

        self.supporting_count = QLabel(
            "0 reports"
        )
        self.supporting_count.setObjectName(
            "mapMetric"
        )

        self.supporting_reports = QListWidget()
        self.supporting_reports.setObjectName(
            "mapSupportingReports"
        )
        self.supporting_reports.setWordWrap(True)
        self.supporting_reports.setSpacing(3)
        self.supporting_reports.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.supporting_reports.itemDoubleClicked.connect(
            self.open_supporting_report
        )
        self.supporting_reports.addItem(
            "Select a marker to view reports."
        )
        self.supporting_reports.setEnabled(False)

        reports_panel.content_layout.addWidget(
            self.supporting_count
        )
        reports_panel.content_layout.addWidget(
            self.supporting_reports,
            1,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            22,
            18,
            22,
            22,
        )
        layout.setSpacing(10)
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addLayout(controls)
        layout.addLayout(map_row, 3)
        layout.addWidget(reports_panel, 2)

        self.application_state.articles_changed.connect(
            self.update_articles
        )
        self.application_state.snapshot_changed.connect(
            self.update_snapshot
        )
        self.application_state.watchlist_matches_changed.connect(
            self.refresh_selected_region
        )

        self.update_articles(
            self.application_state.articles
        )
        self.update_snapshot(
            self.application_state.snapshot
        )

    def update_articles(self, articles):
        self.all_articles = list(
            articles or []
        )

        self.map_widget.set_articles(
            self.all_articles
        )

        mapped_article_ids = {
            id(article)
            for marker in self.map_widget.markers
            for article in marker.articles
        }

        unlocated_count = sum(
            1
            for article in self.all_articles
            if id(article) not in mapped_article_ids
        )

        self.mapped_label.setText(
            f"Mapped regions: "
            f"{len(self.map_widget.markers)}"
        )
        self.unlocated_label.setText(
            f"Unlocated reports: {unlocated_count}"
        )

        self.refresh_selected_region()

    def update_snapshot(self, snapshot):
        self.refresh_label.setText(
            "Last collection: "
            + str(snapshot.last_refresh)
        )

    def handle_map_error(self, message):
        self.refresh_label.setText(
            str(message)
        )
        self.application_state.set_map_state(
            "Map error"
        )

    def reset_map(self):
        self.map_widget.reset_view()
        self.clear_selection()

    def clear_selection(self):
        self.selected_marker = None

        self.region_name.setText(
            "No region selected"
        )
        self.location_accuracy.setText(
            "Select a marker to inspect "
            "its associated reporting."
        )
        self.region_report_count.setText(
            "Reports: 0"
        )
        self.region_watchlist_count.setText(
            "Watchlist matches: 0"
        )

        self.category_list.clear()
        self.category_list.addItem(
            "No region selected"
        )
        self.category_list.setEnabled(False)

        self.supporting_reports.clear()
        self.supporting_reports.addItem(
            "Select a marker to view reports."
        )
        self.supporting_reports.setEnabled(False)
        self.supporting_count.setText(
            "0 reports"
        )

    def refresh_selected_region(
        self,
        ignored=None,
    ):
        if self.selected_marker is None:
            return

        selected_region = (
            self.selected_marker.region
        )

        replacement = next(
            (
                marker
                for marker
                in self.map_widget.markers
                if marker.region
                == selected_region
            ),
            None,
        )

        if replacement is None:
            self.clear_selection()
            return

        self.handle_marker_selected(
            replacement
        )

    def handle_marker_selected(self, marker):
        self.selected_marker = marker

        self.region_name.setText(
            marker.region.title()
        )
        confidence_label = (
            "Explicit country reference"
            if marker.confidence == "EXPLICIT"
            else "Source-region association"
        )

        evidence = str(
            marker.evidence
            or "No location evidence recorded."
        )

        self.location_accuracy.setText(
            confidence_label
            + "\n"
            + evidence
        )
        self.region_report_count.setText(
            f"Reports: {marker.count}"
        )

        marker_urls = {
            article.url.strip().casefold()
            for article in marker.articles
            if article.url.strip()
        }

        matching_records = [
            match
            for match
            in self.application_state.watchlist_match_records
            if (
                getattr(
                    match,
                    "article",
                    None,
                )
                and match.article.url
                .strip()
                .casefold()
                in marker_urls
            )
        ]

        self.region_watchlist_count.setText(
            f"Watchlist matches: "
            f"{len(matching_records)}"
        )

        categories = {}

        for article in marker.articles:
            category = str(
                article.category
                or "UNCLASSIFIED"
            ).upper()

            categories[category] = (
                categories.get(
                    category,
                    0,
                )
                + 1
            )

        self.category_list.clear()
        self.category_list.setEnabled(
            bool(categories)
        )

        for category, count in sorted(
            categories.items(),
            key=lambda item: (
                -item[1],
                item[0],
            ),
        ):
            self.category_list.addItem(
                f"{category}    {count}"
            )

        self.populate_reports(
            marker.articles,
            matching_records,
        )

    def populate_reports(
        self,
        articles,
        matching_records,
    ):
        self.supporting_reports.clear()

        matches_by_url = {}

        for match in matching_records:
            url_key = (
                match.article.url
                .strip()
                .casefold()
            )

            matches_by_url.setdefault(
                url_key,
                [],
            ).append(match)

        ordered_articles = sorted(
            articles,
            key=lambda article: (
                article.url.strip().casefold()
                not in matches_by_url,
                article.source.casefold(),
                article.title.casefold(),
            ),
        )

        report_count = len(
            ordered_articles
        )

        self.supporting_count.setText(
            f"{report_count} "
            f"{'report' if report_count == 1 else 'reports'}"
        )

        if not ordered_articles:
            self.supporting_reports.addItem(
                "No reports are associated "
                "with this marker."
            )
            self.supporting_reports.setEnabled(
                False
            )
            return

        self.supporting_reports.setEnabled(
            True
        )

        for article in ordered_articles:
            url_key = (
                article.url
                .strip()
                .casefold()
            )

            matches = matches_by_url.get(
                url_key,
                [],
            )

            lines = []

            if matches:
                names = []

                for match in matches:
                    if (
                        match.watchlist_name
                        not in names
                    ):
                        names.append(
                            match.watchlist_name
                        )

                lines.append(
                    "["
                    + ", ".join(names)
                    + "]  "
                    + article.source
                )
            else:
                lines.append(
                    article.source
                )

            lines.append(article.title)

            if matches:
                terms = []

                for match in matches:
                    for term in (
                        match.matching_terms
                    ):
                        if term not in terms:
                            terms.append(term)

                if terms:
                    lines.append(
                        "Matched: "
                        + ", ".join(
                            terms[:8]
                        )
                    )
            else:
                lines.append(
                    f"{article.category}  |  "
                    f"{article.region}"
                )

            item = QListWidgetItem(
                "\n".join(lines)
            )
            item.setData(
                Qt.ItemDataRole.UserRole,
                article.url,
            )
            item.setToolTip(
                article.summary
                or article.title
            )

            self.supporting_reports.addItem(
                item
            )

    def open_supporting_report(self, item):
        if item is None:
            return

        url = str(
            item.data(
                Qt.ItemDataRole.UserRole
            )
            or ""
        ).strip()

        if not url:
            return

        parsed_url = QUrl(url)

        if (
            parsed_url.isValid()
            and parsed_url.scheme().casefold()
            in ("http", "https")
        ):
            QDesktopServices.openUrl(
                parsed_url
            )


class WatchlistsPage(QWidget):
    def __init__(self, application_state):
        super().__init__()

        self.application_state = application_state
        self.watchlists = []
        self.selected_watchlist_id = None
        self.creating_new = False

        heading = QLabel("Watchlists")
        heading.setObjectName("pageTitle")

        description = QLabel(
            "Configure the terms and source restrictions used to "
            "match collected intelligence reports."
        )
        description.setObjectName("pageDescription")
        description.setWordWrap(True)

        self.status_label = QLabel(
            "Loading Watchlists..."
        )
        self.status_label.setObjectName(
            "watchlistStatus"
        )
        self.status_label.setWordWrap(True)

        self.add_button = QPushButton(
            "Add Watchlist"
        )
        self.add_button.clicked.connect(
            self.begin_new_watchlist
        )

        self.reload_button = QPushButton(
            "Reload"
        )
        self.reload_button.clicked.connect(
            self.reload_watchlists
        )

        top_buttons = QHBoxLayout()
        top_buttons.setSpacing(8)
        top_buttons.addWidget(self.add_button)
        top_buttons.addWidget(self.reload_button)
        top_buttons.addStretch()

        inventory_panel = SectionPanel(
            "Configured Watchlists"
        )

        self.watchlist_list = QListWidget()
        self.watchlist_list.setObjectName(
            "watchlistInventory"
        )
        self.watchlist_list.setWordWrap(True)
        self.watchlist_list.setSpacing(3)
        self.watchlist_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.watchlist_list.currentItemChanged.connect(
            self.handle_watchlist_selection
        )

        inventory_panel.content_layout.addWidget(
            self.watchlist_list,
            1,
        )

        editor_panel = SectionPanel(
            "Selected Watchlist"
        )

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(
            "Watchlist name"
        )

        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText(
            "Generated from the Watchlist name"
        )
        self.id_input.setReadOnly(True)

        self.enabled_input = QComboBox()
        self.enabled_input.addItems(
            [
                "Enabled",
                "Disabled",
            ]
        )

        self.match_mode_input = QComboBox()
        self.match_mode_input.addItems(
            [
                "ANY",
                "ALL",
            ]
        )

        self.terms_input = QLineEdit()
        self.terms_input.setPlaceholderText(
            "Comma-separated terms, for example: "
            "arrested, charged, indicted"
        )

        self.categories_input = QLineEdit()
        self.categories_input.setPlaceholderText(
            "Optional categories, comma-separated"
        )

        self.regions_input = QLineEdit()
        self.regions_input.setPlaceholderText(
            "Optional regions, comma-separated"
        )

        self.sources_input = QLineEdit()
        self.sources_input.setPlaceholderText(
            "Optional exact source names, comma-separated"
        )

        editor_grid = QGridLayout()
        editor_grid.setHorizontalSpacing(10)
        editor_grid.setVerticalSpacing(8)

        editor_grid.addWidget(
            QLabel("Name"),
            0,
            0,
        )
        editor_grid.addWidget(
            self.name_input,
            0,
            1,
        )

        editor_grid.addWidget(
            QLabel("ID"),
            1,
            0,
        )
        editor_grid.addWidget(
            self.id_input,
            1,
            1,
        )

        editor_grid.addWidget(
            QLabel("State"),
            2,
            0,
        )
        editor_grid.addWidget(
            self.enabled_input,
            2,
            1,
        )

        editor_grid.addWidget(
            QLabel("Match mode"),
            3,
            0,
        )
        editor_grid.addWidget(
            self.match_mode_input,
            3,
            1,
        )

        editor_grid.addWidget(
            QLabel("Terms"),
            4,
            0,
        )
        editor_grid.addWidget(
            self.terms_input,
            4,
            1,
        )

        editor_grid.addWidget(
            QLabel("Categories"),
            5,
            0,
        )
        editor_grid.addWidget(
            self.categories_input,
            5,
            1,
        )

        editor_grid.addWidget(
            QLabel("Regions"),
            6,
            0,
        )
        editor_grid.addWidget(
            self.regions_input,
            6,
            1,
        )

        editor_grid.addWidget(
            QLabel("Sources"),
            7,
            0,
        )
        editor_grid.addWidget(
            self.sources_input,
            7,
            1,
        )

        self.save_button = QPushButton(
            "Save Changes"
        )
        self.save_button.setObjectName(
            "primaryButton"
        )
        self.save_button.clicked.connect(
            self.save_selected_watchlist
        )

        self.revert_button = QPushButton(
            "Revert"
        )
        self.revert_button.clicked.connect(
            self.revert_editor
        )

        editor_buttons = QHBoxLayout()
        editor_buttons.addWidget(
            self.save_button
        )
        editor_buttons.addWidget(
            self.revert_button
        )
        editor_buttons.addStretch()

        editor_panel.content_layout.addLayout(
            editor_grid
        )
        editor_panel.content_layout.addLayout(
            editor_buttons
        )

        matches_panel = SectionPanel(
            "Current Matches"
        )

        self.match_count_label = QLabel(
            "0 matches"
        )
        self.match_count_label.setObjectName(
            "watchlistMatchCount"
        )

        self.match_list = QListWidget()
        self.match_list.setObjectName(
            "watchlistMatchList"
        )
        self.match_list.setWordWrap(True)
        self.match_list.setSpacing(3)
        self.match_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.match_list.setToolTip(
            "Double-click a match to open its original source."
        )
        self.match_list.itemDoubleClicked.connect(
            self.open_match
        )
        self.match_list.addItem(
            "Select a Watchlist to view current matches."
        )
        self.match_list.setEnabled(False)

        matches_panel.content_layout.addWidget(
            self.match_count_label
        )
        matches_panel.content_layout.addWidget(
            self.match_list,
            1,
        )

        right_column = QVBoxLayout()
        right_column.setSpacing(10)
        right_column.addWidget(editor_panel)
        right_column.addWidget(
            matches_panel,
            1,
        )

        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(
            inventory_panel,
            2,
        )
        body.addLayout(
            right_column,
            3,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            22,
            18,
            22,
            22,
        )
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addLayout(top_buttons)
        layout.addLayout(body, 1)
        layout.addWidget(self.status_label)

        self.application_state.watchlist_matches_changed.connect(
            self.handle_matches_changed
        )

        self.set_editor_enabled(False)
        self.reload_watchlists()

    @staticmethod
    def split_values(value):
        return [
            item.strip()
            for item in str(value or "")
            .replace("\n", ",")
            .split(",")
            if item.strip()
        ]

    def set_editor_enabled(self, enabled):
        for widget in (
            self.name_input,
            self.enabled_input,
            self.match_mode_input,
            self.terms_input,
            self.categories_input,
            self.regions_input,
            self.sources_input,
            self.save_button,
            self.revert_button,
        ):
            widget.setEnabled(enabled)

    def reload_watchlists(self):
        previous_id = self.selected_watchlist_id

        try:
            self.watchlists = load_watchlists()
        except WatchlistRegistryError as error:
            self.show_status(
                "Unable to load Watchlists: "
                + str(error),
                error=True,
            )
            return

        self.refresh_match_state()

        self.watchlist_list.blockSignals(True)
        self.watchlist_list.clear()

        matches_by_watchlist = {}

        for match in (
            self.application_state
            .watchlist_match_records
        ):
            matches_by_watchlist[
                match.watchlist_id
            ] = (
                matches_by_watchlist.get(
                    match.watchlist_id,
                    0,
                )
                + 1
            )

        selected_row = -1

        for row, watchlist in enumerate(
            self.watchlists
        ):
            state_marker = (
                "●"
                if watchlist.enabled
                else "○"
            )

            match_count = matches_by_watchlist.get(
                watchlist.id,
                0,
            )

            filter_parts = [
                watchlist.match_mode,
                f"{len(watchlist.terms)} terms",
            ]

            if watchlist.sources:
                filter_parts.append(
                    ", ".join(
                        watchlist.sources
                    )
                )
            elif watchlist.categories:
                filter_parts.append(
                    ", ".join(
                        watchlist.categories
                    )
                )

            text = (
                f"{state_marker} {watchlist.name}"
                f"    {match_count} "
                f"{'match' if match_count == 1 else 'matches'}"
                + "\n  "
                + " • ".join(filter_parts)
            )

            item = QListWidgetItem(text)
            item.setData(
                Qt.ItemDataRole.UserRole,
                watchlist.id,
            )
            item.setToolTip(
                ", ".join(watchlist.terms)
            )

            self.watchlist_list.addItem(item)

            if watchlist.id == previous_id:
                selected_row = row

        self.watchlist_list.blockSignals(False)

        self.show_status(
            f"Loaded {len(self.watchlists)} "
            f"{'Watchlist' if len(self.watchlists) == 1 else 'Watchlists'}."
        )

        if selected_row >= 0:
            self.watchlist_list.setCurrentRow(
                selected_row
            )
        elif self.watchlists:
            self.watchlist_list.setCurrentRow(0)
        else:
            self.clear_editor()

    def handle_watchlist_selection(
        self,
        current,
        previous,
    ):
        if current is None:
            self.clear_editor()
            return

        watchlist_id = current.data(
            Qt.ItemDataRole.UserRole
        )

        watchlist = next(
            (
                item
                for item in self.watchlists
                if item.id == watchlist_id
            ),
            None,
        )

        if watchlist is None:
            self.clear_editor()
            return

        self.creating_new = False
        self.selected_watchlist_id = (
            watchlist.id
        )

        self.populate_editor(watchlist)
        self.populate_matches(
            watchlist.id
        )

    def populate_editor(self, watchlist):
        self.set_editor_enabled(True)

        self.name_input.setText(
            watchlist.name
        )
        self.id_input.setText(
            watchlist.id
        )
        self.enabled_input.setCurrentText(
            "Enabled"
            if watchlist.enabled
            else "Disabled"
        )
        self.match_mode_input.setCurrentText(
            watchlist.match_mode
        )
        self.terms_input.setText(
            ", ".join(watchlist.terms)
        )
        self.categories_input.setText(
            ", ".join(
                watchlist.categories
            )
        )
        self.regions_input.setText(
            ", ".join(
                watchlist.regions
            )
        )
        self.sources_input.setText(
            ", ".join(
                watchlist.sources
            )
        )

    def clear_editor(self):
        self.selected_watchlist_id = None
        self.creating_new = False

        self.name_input.clear()
        self.id_input.clear()
        self.enabled_input.setCurrentIndex(0)
        self.match_mode_input.setCurrentText(
            "ANY"
        )
        self.terms_input.clear()
        self.categories_input.clear()
        self.regions_input.clear()
        self.sources_input.clear()

        self.set_editor_enabled(False)

        self.match_list.clear()
        self.match_list.addItem(
            "No Watchlist selected."
        )
        self.match_list.setEnabled(False)
        self.match_count_label.setText(
            "0 matches"
        )

    def begin_new_watchlist(self):
        self.watchlist_list.clearSelection()
        self.watchlist_list.setCurrentRow(-1)

        self.creating_new = True
        self.selected_watchlist_id = None

        self.name_input.clear()
        self.id_input.setText(
            "Generated when saved"
        )
        self.enabled_input.setCurrentText(
            "Enabled"
        )
        self.match_mode_input.setCurrentText(
            "ANY"
        )
        self.terms_input.clear()
        self.categories_input.clear()
        self.regions_input.clear()
        self.sources_input.clear()

        self.set_editor_enabled(True)
        self.name_input.setFocus()

        self.match_list.clear()
        self.match_list.addItem(
            "Save this Watchlist to calculate matches."
        )
        self.match_list.setEnabled(False)
        self.match_count_label.setText(
            "0 matches"
        )

        self.show_status(
            "Creating a new Watchlist."
        )

    def save_selected_watchlist(self):
        name = self.name_input.text().strip()
        terms = self.split_values(
            self.terms_input.text()
        )

        if not name:
            self.show_status(
                "Watchlist name is required.",
                error=True,
            )
            return

        if not terms:
            self.show_status(
                "At least one matching term is required.",
                error=True,
            )
            return

        if self.creating_new:
            watchlist_id = Watchlist.normalize_id(
                name
            )
        else:
            watchlist_id = (
                self.selected_watchlist_id
            )

        try:
            watchlist = Watchlist(
                id=watchlist_id,
                name=name,
                terms=terms,
                match_mode=(
                    self.match_mode_input
                    .currentText()
                ),
                regions=self.split_values(
                    self.regions_input.text()
                ),
                categories=self.split_values(
                    self.categories_input.text()
                ),
                sources=self.split_values(
                    self.sources_input.text()
                ),
                enabled=(
                    self.enabled_input.currentText()
                    == "Enabled"
                ),
            )

            if self.creating_new:
                add_watchlist(watchlist)
            else:
                update_watchlist(watchlist)

        except (
            ValueError,
            WatchlistRegistryError,
        ) as error:
            self.show_status(
                "Unable to save Watchlist: "
                + str(error),
                error=True,
            )
            return

        self.selected_watchlist_id = (
            watchlist.id
        )
        self.creating_new = False

        self.refresh_match_state()
        self.reload_watchlists()

        self.show_status(
            f'Saved Watchlist "{watchlist.name}".'
        )

    def revert_editor(self):
        if self.creating_new:
            self.clear_editor()

            if self.watchlists:
                self.watchlist_list.setCurrentRow(
                    0
                )
            return

        watchlist = next(
            (
                item
                for item in self.watchlists
                if item.id
                == self.selected_watchlist_id
            ),
            None,
        )

        if watchlist is not None:
            self.populate_editor(watchlist)
            self.populate_matches(
                watchlist.id
            )
            self.show_status(
                "Unsaved changes reverted."
            )

    def refresh_match_state(self):
        matcher = WatchlistMatcher()

        matches = matcher.evaluate(
            self.application_state.articles,
            self.watchlists,
        )

        self.application_state.watchlist_match_records = list(
            matches
        )

        self.application_state.snapshot.watchlist_matches = len(
            matches
        )

        self.application_state.watchlists_changed.emit(
            len(matches)
        )
        self.application_state.watchlist_matches_changed.emit(
            list(matches)
        )
        self.application_state.snapshot_changed.emit(
            self.application_state.snapshot
        )

    def handle_matches_changed(self, matches):
        if self.selected_watchlist_id:
            self.populate_matches(
                self.selected_watchlist_id
            )

    def populate_matches(self, watchlist_id):
        matches = [
            match
            for match
            in self.application_state.watchlist_match_records
            if match.watchlist_id
            == watchlist_id
        ]

        self.match_list.clear()

        count = len(matches)

        self.match_count_label.setText(
            f"{count} "
            f"{'match' if count == 1 else 'matches'}"
        )

        if not matches:
            self.match_list.addItem(
                "No current articles match this Watchlist."
            )
            self.match_list.setEnabled(False)
            return

        self.match_list.setEnabled(True)

        for match in matches:
            article = match.article

            lines = [
                article.source,
                article.title,
            ]

            if match.matching_terms:
                lines.append(
                    "Matched: "
                    + ", ".join(
                        match.matching_terms[:8]
                    )
                )

            item = QListWidgetItem(
                "\n".join(lines)
            )
            item.setData(
                Qt.ItemDataRole.UserRole,
                article.url,
            )
            item.setToolTip(
                article.summary
                or article.title
            )

            self.match_list.addItem(item)

    def open_match(self, item):
        if item is None:
            return

        url = str(
            item.data(
                Qt.ItemDataRole.UserRole
            )
            or ""
        ).strip()

        if not url:
            return

        parsed_url = QUrl(url)

        if (
            parsed_url.isValid()
            and parsed_url.scheme().casefold()
            in ("http", "https")
        ):
            QDesktopServices.openUrl(
                parsed_url
            )

    def show_status(
        self,
        message,
        error=False,
    ):
        self.status_label.setText(
            str(message)
        )
        self.status_label.setProperty(
            "error",
            bool(error),
        )

        self.status_label.style().unpolish(
            self.status_label
        )
        self.status_label.style().polish(
            self.status_label
        )
        self.status_label.update()


class SystemStatusPage(QWidget):
    def __init__(self):
        super().__init__()

        heading = QLabel("System Status")
        heading.setObjectName("pageTitle")

        status_table = QTableWidget(6, 3)
        status_table.setHorizontalHeaderLabels(
            ["Component", "State", "Details"]
        )

        rows = [
            ("Application core", "Online", "The Network is running"),
            ("Source registry", "Ready", "Configuration available"),
            ("RSS collection", "Idle", "No refresh running"),
            ("Article archive", "Ready", "Local mode"),
            ("Operations map", "Pending", "Map layer not connected"),
            ("OSINT workbench", "Pending", "No adapters loaded"),
        ]

        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                status_table.setItem(
                    row_index,
                    column_index,
                    QTableWidgetItem(value),
                )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(status_table, 1)



class NetworkChatPage(QWidget):
    def __init__(self, application_state):
        super().__init__()

        self.application_state = application_state

        self.connected = False
        self.irc_thread = None

        heading = QLabel("Network Chat")
        heading.setObjectName("pageTitle")

        description = QLabel(
            "Shared IRC workspace for authorized users of The Network."
        )
        description.setObjectName("pageDescription")

        self.connection_status = QLabel("Disconnected")
        self.connection_status.setObjectName("chatDisconnected")

        self.server_input = QLineEdit()
        self.server_input.setPlaceholderText("IRC server")
        self.server_input.setText(load_app_settings()["irc_server"])

        self.nickname_input = QLineEdit()
        self.nickname_input.setPlaceholderText("Nickname")
        self.nickname_input.setText(load_app_settings()["irc_nickname"])

        self.channel_input = QLineEdit()
        self.channel_input.setPlaceholderText("Channel")
        self.channel_input.setText(load_app_settings()["irc_channel"])

        self.connect_button = QPushButton("Connect")
        self.connect_button.setObjectName("primaryButton")
        self.connect_button.clicked.connect(
            self.toggle_connection
        )

        connection_controls = QHBoxLayout()
        connection_controls.setSpacing(8)
        connection_controls.addWidget(self.connection_status)
        connection_controls.addWidget(self.server_input, 2)
        connection_controls.addWidget(self.nickname_input, 1)
        connection_controls.addWidget(self.channel_input, 1)
        connection_controls.addWidget(self.connect_button)

        channels_panel = SectionPanel("Channels")

        self.channel_list = QListWidget()
        self.channel_list.addItem("#the-network")
        self.channel_list.setCurrentRow(0)

        channels_panel.content_layout.addWidget(
            self.channel_list,
            1,
        )

        channel_buttons = QHBoxLayout()

        add_channel_button = QPushButton("Join")
        add_channel_button.setEnabled(False)

        leave_channel_button = QPushButton("Leave")
        leave_channel_button.setEnabled(False)

        channel_buttons.addWidget(add_channel_button)
        channel_buttons.addWidget(leave_channel_button)

        channels_panel.content_layout.addLayout(
            channel_buttons
        )

        conversation_panel = SectionPanel("#the-network")

        self.chat_history = QTextBrowser()
        self.chat_history.setObjectName("chatHistory")
        self.chat_history.setOpenExternalLinks(False)
        self.chat_history.setHtml(
            """
            <div style="color:#9A7E86;">
                <p>
                    <span style="color:#D7B282;">
                        System:
                    </span>
                    Network Chat is installed but disconnected.
                </p>
                <p>
                    Configure a shared IRC server before connecting.
                </p>
            </div>
            """
        )

        conversation_panel.content_layout.addWidget(
            self.chat_history,
            1,
        )

        users_panel = SectionPanel("Users")

        self.user_list = QListWidget()
        self.user_list.addItem("Not connected")
        self.user_list.setEnabled(False)

        users_panel.content_layout.addWidget(
            self.user_list,
            1,
        )

        chat_columns = QHBoxLayout()
        chat_columns.setSpacing(10)
        chat_columns.addWidget(channels_panel, 1)
        chat_columns.addWidget(conversation_panel, 4)
        chat_columns.addWidget(users_panel, 1)

        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText(
            "Connect to send a message..."
        )
        self.message_input.setEnabled(False)
        self.message_input.returnPressed.connect(
            self.send_message
        )

        self.send_button = QPushButton("Send")
        self.send_button.setEnabled(False)
        self.send_button.clicked.connect(
            self.send_message
        )

        message_row = QHBoxLayout()
        message_row.setSpacing(8)
        message_row.addWidget(self.message_input, 1)
        message_row.addWidget(self.send_button)

        security_note = QLabel(
            "IRC messages are visible to the configured server. "
            "Do not share passwords, API keys, private evidence, "
            "or sensitive investigation data."
        )
        security_note.setObjectName("chatSecurityNote")
        security_note.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addLayout(connection_controls)
        layout.addLayout(chat_columns, 1)
        layout.addLayout(message_row)
        layout.addWidget(security_note)

    def toggle_connection(self):
        if self.connected or (
            self.irc_thread is not None
            and self.irc_thread.isRunning()
        ):
            self.disconnect_chat()
        else:
            self.connect_chat()

    def connect_chat(self):
        server = self.server_input.text().strip()
        nickname = self.nickname_input.text().strip()
        channel = self.channel_input.text().strip()

        if not server or not nickname or not channel:
            self.append_system_message(
                "Server, nickname, and channel are required.",
                error=True,
            )
            return

        if not channel.startswith("#"):
            self.append_system_message(
                "Channel names must begin with #.",
                error=True,
            )
            return

        try:
            base_config = load_chat_config()

            config = ChatConfig(
                server=server,
                port=base_config.port,
                tls=base_config.tls,
                verify_certificate=(
                    base_config.verify_certificate
                ),
                channel=channel,
                nickname_prefix=(
                    base_config.nickname_prefix
                ),
            )

            self.irc_thread = IRCClientThread(
                config=config,
                nickname=nickname,
                parent=self,
            )

        except Exception as error:
            self.append_system_message(
                str(error),
                error=True,
            )
            self.irc_thread = None
            return

        self.connect_button.setText("Cancel")
        self.connection_status.setText("Connecting...")
        self.connection_status.setObjectName(
            "chatConnecting"
        )
        self.refresh_status_style()

        self.server_input.setEnabled(False)
        self.nickname_input.setEnabled(False)
        self.channel_input.setEnabled(False)

        self.irc_thread.status_changed.connect(
            self.handle_chat_status
        )
        self.irc_thread.connected.connect(
            self.handle_chat_connected
        )
        self.irc_thread.disconnected.connect(
            self.handle_chat_disconnected
        )
        self.irc_thread.client_error.connect(
            self.handle_chat_error
        )
        self.irc_thread.message_received.connect(
            self.handle_chat_message
        )
        self.irc_thread.user_list_received.connect(
            self.handle_user_list
        )
        self.irc_thread.finished.connect(
            self.handle_chat_thread_finished
        )

        self.append_system_message(
            f"Connecting securely to {server}..."
        )

        self.irc_thread.start()

    def disconnect_chat(self):
        if self.irc_thread is None:
            self.reset_chat_controls()
            return

        self.connection_status.setText(
            "Disconnecting..."
        )
        self.connect_button.setEnabled(False)
        self.message_input.setEnabled(False)
        self.send_button.setEnabled(False)

        self.irc_thread.request_disconnect()

    def handle_chat_status(self, status):
        self.connection_status.setText(status)

    def handle_chat_connected(self):
        self.connected = True
        self.application_state.set_chat_state("Connected")

        self.connection_status.setText("Connected")
        self.connection_status.setObjectName(
            "chatConnected"
        )
        self.refresh_status_style()

        self.connect_button.setText("Disconnect")
        self.connect_button.setEnabled(True)

        self.message_input.setEnabled(True)
        self.message_input.setPlaceholderText(
            "Message the channel..."
        )
        self.send_button.setEnabled(True)

        self.user_list.clear()
        self.user_list.setEnabled(True)

        channel = self.channel_input.text().strip()
        self.channel_list.clear()
        self.channel_list.addItem(channel)
        self.channel_list.setCurrentRow(0)

        self.append_system_message(
            f"Connected to {channel}."
        )

        self.message_input.setFocus()

    def handle_chat_disconnected(self, reason):
        if reason and reason not in (
            "Disconnected",
            "Client disconnected",
        ):
            self.append_system_message(
                reason,
                error=True,
            )
        else:
            self.append_system_message(
                "Disconnected from chat."
            )

        self.reset_chat_controls()

    def handle_chat_error(self, message):
        self.append_system_message(
            message,
            error=True,
        )

    def handle_chat_message(
        self,
        channel,
        nickname,
        message,
    ):
        safe_channel = escape(str(channel))
        safe_nickname = escape(str(nickname))
        safe_message = escape(str(message))

        if nickname == "System":
            color = "#9A7E86"
        else:
            color = "#D7B282"

        self.chat_history.append(
            f'<p style="margin:3px 0;">'
            f'<span style="color:{color};">'
            f'{safe_nickname}'
            f'</span>'
            f'<span style="color:#80515B;">'
            f' [{safe_channel}]'
            f'</span>'
            f'<span style="color:#F1D7AD;">'
            f': {safe_message}'
            f'</span>'
            f'</p>'
        )

    def handle_user_list(self, users):
        current_users = {
            self.user_list.item(index).text()
            for index in range(
                self.user_list.count()
            )
        }

        for user in users:
            if user not in current_users:
                self.user_list.addItem(user)

    def handle_chat_thread_finished(self):
        if self.irc_thread is not None:
            self.irc_thread.deleteLater()

        self.irc_thread = None

    def send_message(self):
        if (
            not self.connected
            or self.irc_thread is None
        ):
            return

        message = self.message_input.text().strip()

        if not message:
            return

        nickname = self.nickname_input.text().strip()
        channel = self.channel_input.text().strip()

        self.irc_thread.send_channel_message(message)
        self.message_input.clear()

        self.handle_chat_message(
            channel,
            nickname,
            message,
        )

    def append_system_message(
        self,
        message,
        error=False,
    ):
        safe_message = escape(str(message))

        color = "#DC143C" if error else "#D7B282"

        self.chat_history.append(
            f'<p style="margin:3px 0;">'
            f'<span style="color:{color};">'
            f'System:'
            f'</span>'
            f'<span style="color:#9A7E86;">'
            f' {safe_message}'
            f'</span>'
            f'</p>'
        )

    def reset_chat_controls(self):
        self.connected = False
        self.application_state.set_chat_state("Disconnected")

        self.connection_status.setText("Disconnected")
        self.connection_status.setObjectName(
            "chatDisconnected"
        )
        self.refresh_status_style()

        self.connect_button.setText("Connect")
        self.connect_button.setEnabled(True)

        self.server_input.setEnabled(True)
        self.nickname_input.setEnabled(True)
        self.channel_input.setEnabled(True)

        self.message_input.clear()
        self.message_input.setEnabled(False)
        self.message_input.setPlaceholderText(
            "Connect to send a message..."
        )
        self.send_button.setEnabled(False)

        self.user_list.clear()
        self.user_list.addItem("Not connected")
        self.user_list.setEnabled(False)

    def refresh_status_style(self):
        self.connection_status.style().unpolish(
            self.connection_status
        )
        self.connection_status.style().polish(
            self.connection_status
        )
        self.connection_status.update()



class SourcesPage(QWidget):
    COLUMN_ENABLED = 0
    COLUMN_NAME = 1
    COLUMN_CATEGORY = 2
    COLUMN_REGION = 3
    COLUMN_TYPE = 4
    COLUMN_URL = 5
    COLUMN_ID = 6

    def __init__(self):
        super().__init__()

        self.sources = []

        heading = QLabel("Sources")
        heading.setObjectName("pageTitle")

        description = QLabel(
            "Enable or disable the public information sources used by "
            "Active Events. Changes take effect on the next refresh."
        )
        description.setObjectName("pageDescription")
        description.setWordWrap(True)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("sourceSummary")

        self.message_label = QLabel()
        self.message_label.setObjectName("sourceMessage")
        self.message_label.setWordWrap(True)

        self.table = QTableWidget(0, 7)
        self.table.setObjectName("dataTable")
        self.table.setHorizontalHeaderLabels(
            [
                "Enabled",
                "Source",
                "Category",
                "Region",
                "Type",
                "Feed URL",
                "ID",
            ]
        )
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.reload_button = QPushButton("Reload")
        self.reload_button.clicked.connect(
            self.reload_sources
        )

        self.enable_all_button = QPushButton("Enable all")
        self.enable_all_button.clicked.connect(
            lambda: self.set_all_enabled(True)
        )

        self.disable_all_button = QPushButton("Disable all")
        self.disable_all_button.clicked.connect(
            lambda: self.set_all_enabled(False)
        )

        self.save_button = QPushButton("Save changes")
        self.save_button.setObjectName("primaryButton")
        self.save_button.clicked.connect(
            self.save_changes
        )

        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(self.reload_button)
        controls.addWidget(self.enable_all_button)
        controls.addWidget(self.disable_all_button)
        controls.addStretch()
        controls.addWidget(self.save_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addLayout(controls)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.message_label)

        self.reload_sources()

    def reload_sources(self):
        try:
            self.sources = load_sources()
        except SourceRegistryError as error:
            self.show_message(
                f"Unable to load sources: {error}",
                error=True,
            )
            return

        self.table.setRowCount(len(self.sources))

        for row, source in enumerate(self.sources):
            enabled_item = QTableWidgetItem()
            enabled_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemIsUserCheckable
            )
            enabled_item.setCheckState(
                Qt.CheckState.Checked
                if source.enabled
                else Qt.CheckState.Unchecked
            )
            enabled_item.setData(
                Qt.ItemDataRole.UserRole,
                source.id,
            )

            values = [
                source.name,
                source.category,
                source.region,
                source.source_type,
                source.url,
                source.id,
            ]

            self.table.setItem(
                row,
                self.COLUMN_ENABLED,
                enabled_item,
            )

            for offset, value in enumerate(values, start=1):
                item = QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                self.table.setItem(row, offset, item)

        self.table.resizeColumnsToContents()
        self.update_summary()
        self.show_message(
            "Source registry loaded.",
            error=False,
        )

    def save_changes(self):
        updated_sources = []

        for row, source in enumerate(self.sources):
            enabled_item = self.table.item(
                row,
                self.COLUMN_ENABLED,
            )

            enabled = (
                enabled_item is not None
                and enabled_item.checkState()
                == Qt.CheckState.Checked
            )

            updated_sources.append(
                type(source)(
                    id=source.id,
                    name=source.name,
                    url=source.url,
                    category=source.category,
                    region=source.region,
                    source_type=source.source_type,
                    enabled=enabled,
                )
            )

        try:
            save_sources(updated_sources)
        except SourceRegistryError as error:
            self.show_message(
                f"Unable to save sources: {error}",
                error=True,
            )
            return

        self.sources = updated_sources
        self.update_summary()

        self.show_message(
            "Source changes saved. Active Events will use the "
            "new configuration on its next refresh.",
            error=False,
        )

    def set_all_enabled(self, enabled):
        state = (
            Qt.CheckState.Checked
            if enabled
            else Qt.CheckState.Unchecked
        )

        for row in range(self.table.rowCount()):
            item = self.table.item(
                row,
                self.COLUMN_ENABLED,
            )

            if item is not None:
                item.setCheckState(state)

        self.update_summary_from_table()

    def update_summary(self):
        enabled_count = sum(
            1 for source in self.sources
            if source.enabled
        )

        disabled_count = (
            len(self.sources) - enabled_count
        )

        self.summary_label.setText(
            f"{len(self.sources)} configured  |  "
            f"{enabled_count} enabled  |  "
            f"{disabled_count} disabled"
        )

    def update_summary_from_table(self):
        enabled_count = 0

        for row in range(self.table.rowCount()):
            item = self.table.item(
                row,
                self.COLUMN_ENABLED,
            )

            if (
                item is not None
                and item.checkState()
                == Qt.CheckState.Checked
            ):
                enabled_count += 1

        disabled_count = (
            self.table.rowCount() - enabled_count
        )

        self.summary_label.setText(
            f"{self.table.rowCount()} configured  |  "
            f"{enabled_count} enabled  |  "
            f"{disabled_count} disabled  |  "
            f"Unsaved changes"
        )

    def show_message(self, message, error=False):
        self.message_label.setText(str(message))
        self.message_label.setProperty(
            "error",
            bool(error),
        )

        self.message_label.style().unpolish(
            self.message_label
        )
        self.message_label.style().polish(
            self.message_label
        )
        self.message_label.update()

class OSINTWorkbenchPage(QWidget):
    PWNDECK_URL = "https://pwndeck.com/en"

    def __init__(self):
        super().__init__()

        heading = QLabel("OSINT Workbench")
        heading.setObjectName("pageTitle")

        description = QLabel(
            "Approved external resources for authorized "
            "public-source research and security analysis."
        )
        description.setObjectName("pageDescription")
        description.setWordWrap(True)

        notice = QLabel(
            "External resources open in the default browser. "
            "Review each service before entering sensitive information."
        )
        notice.setObjectName("osintNotice")
        notice.setWordWrap(True)

        resource_panel = SectionPanel(
            "Security and Research Tools"
        )

        resource_card = QFrame()
        resource_card.setObjectName(
            "osintResourceCard"
        )

        resource_title = QLabel("PwnDeck")
        resource_title.setObjectName(
            "osintResourceTitle"
        )

        resource_type = QLabel(
            "External browser resource"
        )
        resource_type.setObjectName(
            "osintResourceType"
        )

        resource_description = QLabel(
            "A browser-based collection of security, developer, "
            "OSINT, encoding, cryptography, network, and web-analysis "
            "utilities. Use tools only on systems and data you are "
            "authorized to assess."
        )
        resource_description.setObjectName(
            "osintResourceDescription"
        )
        resource_description.setWordWrap(True)

        resource_url = QLabel(
            "https://pwndeck.com/en"
        )
        resource_url.setObjectName(
            "osintResourceUrl"
        )
        resource_url.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        open_button = QPushButton(
            "Open PwnDeck"
        )
        open_button.setObjectName(
            "primaryButton"
        )
        open_button.clicked.connect(
            self.open_pwndeck
        )

        resource_layout = QVBoxLayout(
            resource_card
        )
        resource_layout.setContentsMargins(
            16,
            14,
            16,
            14,
        )
        resource_layout.setSpacing(7)
        resource_layout.addWidget(
            resource_title
        )
        resource_layout.addWidget(
            resource_type
        )
        resource_layout.addWidget(
            resource_description
        )
        resource_layout.addWidget(
            resource_url
        )

        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(open_button)

        resource_layout.addLayout(
            button_row
        )

        resource_panel.content_layout.addWidget(
            resource_card
        )
        resource_panel.content_layout.addStretch()

        authorization_panel = SectionPanel(
            "Authorized Use"
        )

        authorization_text = QLabel(
            "Use external security tools only for public-source "
            "research, defensive analysis, controlled labs, "
            "capture-the-flag exercises, or systems for which "
            "you have explicit permission. Do not paste passwords, "
            "API keys, private evidence, or confidential material "
            "into external websites."
        )
        authorization_text.setObjectName(
            "osintAuthorization"
        )
        authorization_text.setWordWrap(True)

        authorization_panel.content_layout.addWidget(
            authorization_text
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            22,
            18,
            22,
            22,
        )
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(notice)
        layout.addWidget(resource_panel, 1)
        layout.addWidget(authorization_panel)

    def open_pwndeck(self):
        self.open_external_url(
            self.PWNDECK_URL
        )

    @staticmethod
    def open_external_url(url):
        parsed_url = QUrl(
            str(url or "").strip()
        )

        if (
            not parsed_url.isValid()
            or parsed_url.scheme().casefold()
            != "https"
        ):
            return

        QDesktopServices.openUrl(
            parsed_url
        )


class PlaceholderPage(QWidget):
    def __init__(self, title: str, description: str):
        super().__init__()

        heading = QLabel(title)
        heading.setObjectName("pageTitle")

        description_label = QLabel(description)
        description_label.setObjectName("pageDescription")
        description_label.setWordWrap(True)

        panel = SectionPanel("Module Status")

        state = QLabel("Ready for development")
        state.setObjectName("emptyState")
        state.setAlignment(Qt.AlignmentFlag.AlignCenter)

        panel.content_layout.addWidget(state, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(description_label)
        layout.addWidget(panel, 1)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("The Network")
        self.setWindowIcon(QIcon(str(LOGO_PATH)))
        self.resize(1600, 950)
        self.setMinimumSize(1100, 720)

        self.application_state = ApplicationState(self)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("mainTabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setMovable(False)

        self.tabs.addTab(
            DashboardPage(
                self.tabs.setCurrentIndex,
                self.application_state,
            ),
            "Dashboard",
        )
        self.tabs.addTab(
            ActiveEventsPage(self.application_state),
            "Active Events",
        )
        self.tabs.addTab(
            GlobalSignalsPage(
                self.application_state
            ),
            "Global Signals",
        )
        self.tabs.addTab(
            OperationsMapPage(
                self.application_state
            ),
            "Operations Map",
        )
        self.tabs.addTab(
            WatchlistsPage(
                self.application_state
            ),
            "Watchlists",
        )
        self.tabs.addTab(LiveSystemStatusPage(self.application_state), "System Status")
        self.tabs.addTab(
            NetworkChatPage(self.application_state),
            "Network Chat",
        )
        self.tabs.addTab(
            OSINTWorkbenchPage(),
            "OSINT",
        )
        self.tabs.addTab(
            SourcesPage(),
            "Sources",
        )
        self.tabs.addTab(
            SettingsPage(self.tabs),
            "Settings",
        )

        header = self.build_header()

        central = QWidget()
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        central_layout.addWidget(header)
        central_layout.addWidget(self.tabs, 1)

        self.setCentralWidget(central)

        status_bar = QStatusBar()
        status_bar.showMessage(
            "NETWORK ONLINE  |  LOCAL MODE  |  SOURCES IDLE"
        )
        self.setStatusBar(status_bar)

        self.clock_label = QLabel()
        self.clock_label.setObjectName("clockLabel")
        status_bar.addPermanentWidget(self.clock_label)

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)
        self.update_clock()

        self.apply_theme()
        startup_tab = load_app_settings()["startup_tab"]
        for index in range(self.tabs.count()):
            if self.tabs.tabText(index) == startup_tab:
                self.tabs.setCurrentIndex(index)
                break

    def build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("appHeader")

        mark = QLabel("◆")
        mark.setObjectName("headerMark")

        title = QLabel("THE NETWORK")
        title.setObjectName("headerTitle")

        subtitle = QLabel("Global Intelligence System")
        subtitle.setObjectName("headerSubtitle")

        title_layout = QVBoxLayout()
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(0)
        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        dashboard_button = QPushButton("Dashboard")
        dashboard_button.setObjectName("headerButton")
        dashboard_button.clicked.connect(
            lambda: self.tabs.setCurrentIndex(0)
        )

        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(10)
        layout.addWidget(mark)
        layout.addLayout(title_layout)
        layout.addStretch()
        layout.addWidget(dashboard_button)

        return header

    def update_clock(self):
        from datetime import datetime, timezone

        current = datetime.now(timezone.utc)
        self.clock_label.setText(
            current.strftime("%Y-%m-%d  %H:%M:%S UTC")
        )

    def apply_theme(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #030000;
                color: #F1D7AD;
                font-family: "Segoe UI";
                font-size: 13px;
            }

            QFrame#appHeader {
                background-color: #050102;
                border-bottom: 1px solid #351018;
            }

            QLabel#headerMark {
                color: #DC143C;
                font-size: 17px;
            }

            QLabel#headerTitle {
                color: #D7B282;
                font-size: 20px;
                font-weight: 700;
            }

            QLabel#headerSubtitle {
                color: #9A7E86;
                font-size: 10px;
            }

            QPushButton#headerButton {
                color: #D7B282;
                background-color: transparent;
                border: 1px solid #351018;
                padding: 6px 12px;
            }

            QPushButton#headerButton:hover {
                color: #F1D7AD;
                border-color: #80515B;
            }

            QTabWidget#mainTabs::pane {
                border: none;
                border-top: 1px solid #1D090D;
                background-color: #030000;
            }

            QTabBar::tab {
                color: #9A7E86;
                background-color: #080304;
                border: none;
                border-right: 1px solid #1D090D;
                padding: 10px 15px;
                min-width: 90px;
            }

            QTabBar::tab:hover {
                color: #D7B282;
                background-color: #100507;
            }

            QTabBar::tab:selected {
                color: #F1D7AD;
                background-color: #0B0506;
                border-bottom: 2px solid #DC143C;
            }

            QLabel#pageTitle {
                color: #D7B282;
                font-size: 22px;
                font-weight: 650;
            }

            QLabel#pageDescription,
            QLabel#bodyText {
                color: #9A7E86;
            }

            QFrame#sectionPanel,
            QFrame#signalPanel,
            QFrame#mapPanel,
            QFrame#identityPanel {
                background-color: #0B0506;
                border: 1px solid #2B1015;
            }

            QLabel#sectionTitle {
                color: #D7B282;
                background-color: #060203;
                border-bottom: 1px solid #1D090D;
                font-size: 12px;
                font-weight: 650;
                padding: 8px 12px;
            }

            QLabel#dashboardLogo {
                background-color: #030000;
                border: none;
                padding: 8px;
            }

            QLabel#dashboardTitle {
                color: #D7B282;
                font-size: 27px;
                font-weight: 700;
            }

            QLabel#dashboardSubtitle {
                color: #9A7E86;
                font-size: 12px;
                padding-bottom: 10px;
            }

            QLabel#statusName {
                color: #9A7E86;
                font-size: 11px;
            }

            QLabel#statusValue {
                color: #F1D7AD;
                font-size: 14px;
                font-weight: 600;
            }

            QLabel#signalRegion {
                color: #D7B282;
                font-size: 14px;
                font-weight: 650;
            }

            QLabel#signalLevel {
                color: #F1D7AD;
                font-size: 18px;
            }

            QLabel#signalDetail {
                color: #9A7E86;
                font-size: 11px;
            }

            QLabel#signalTerms {
                color: #80515B;
                font-size: 10px;
            }

            QLabel#signalUpdated {
                color: #9A7E86;
                font-size: 11px;
            }

            QLabel#signalExplanation {
                color: #C8AFA0;
                background-color: #050102;
                border-left: 2px solid #54242C;
                padding: 9px;
            }

            QLabel#signalScore {
                color: #D7B282;
                font-weight: 650;
                padding: 4px 0;
            }

            QListWidget#signalReports {
                color: #F1D7AD;
                background-color: #050102;
                border: 1px solid #1D090D;
            }

            QFrame#signalPanel[signalLevel="LOW"] {
                border-color: #50351E;
            }

            QFrame#signalPanel[signalLevel="GUARDED"] {
                border-color: #79551F;
            }

            QFrame#signalPanel[signalLevel="ELEVATED"] {
                border-color: #A56B1E;
            }

            QFrame#signalPanel[signalLevel="HIGH"] {
                border-color: #9C2337;
            }

            QFrame#signalPanel[signalLevel="CRITICAL"] {
                border: 2px solid #DC143C;
            }

            QFrame#signalPanel[signalLevel="CRITICAL"]
            QLabel#signalLevel {
                color: #FF365F;
            }

            QFrame#signalPanel[signalLevel="HIGH"]
            QLabel#signalLevel {
                color: #E45A70;
            }

            QFrame#signalPanel[signalLevel="ELEVATED"]
            QLabel#signalLevel {
                color: #D79435;
            }

            QFrame#signalPanel[signalLevel="GUARDED"]
            QLabel#signalLevel {
                color: #C7A05E;
            }

            QFrame#signalPanel[signalLevel="LOW"]
            QLabel#signalLevel {
                color: #A98C63;
            }

            QLabel#mapTitle {
                color: #D7B282;
                font-weight: 650;
            }

            QFrame#mapCanvas {
                background-color: #030000;
                border: 1px solid #2B1015;
            }

            QLabel#mapStatusText {
                color: #9A7E86;
                font-size: 11px;
            }

            QLabel#mapMetric {
                color: #D7B282;
                background-color: #080304;
                border: 1px solid #2B1015;
                padding: 6px 9px;
            }

            QLabel#selectedRegionName {
                color: #F1D7AD;
                font-size: 18px;
                font-weight: 650;
            }

            QLabel#locationAccuracy {
                color: #9A7E86;
                padding-bottom: 6px;
            }

            QLabel#regionMetric {
                color: #D7B282;
                padding: 3px 0;
            }

            QListWidget#mapCategoryList,
            QListWidget#mapSupportingReports {
                color: #F1D7AD;
                background-color: #050102;
                border: 1px solid #1D090D;
                outline: none;
            }

            QListWidget#mapSupportingReports::item {
                border-bottom: 1px solid #1D090D;
                padding: 8px 10px;
            }

            QListWidget#mapSupportingReports::item:hover {
                background-color: #100507;
                border-left: 2px solid #80515B;
            }

            QListWidget#mapSupportingReports::item:selected {
                background-color: #16070A;
                border-left: 2px solid #DC143C;
            }

            QLabel#mapPlaceholder,
            QLabel#emptyState {
                color: #80515B;
            }

            QPushButton {
                color: #D7B282;
                background-color: #080304;
                border: 1px solid #351018;
                padding: 7px 12px;
            }

            QPushButton:hover {
                color: #F1D7AD;
                background-color: #100507;
                border-color: #80515B;
            }

            QPushButton:pressed {
                background-color: #21070D;
            }

            QPushButton:disabled {
                color: #4F353A;
                border-color: #1D090D;
            }

            QPushButton#workspaceButton {
                min-height: 34px;
                text-align: left;
            }

            QPushButton#primaryButton {
                color: #F1D7AD;
                border-color: #720018;
            }

            QLineEdit,
            QComboBox,
            QListWidget {
                color: #F1D7AD;
                background-color: #080304;
                border: 1px solid #2B1015;
                padding: 7px;
                selection-background-color: #720018;
            }

            QLineEdit:focus,
            QComboBox:focus,
            QListWidget:focus {
                border-color: #80515B;
            }

            QTableWidget {
                color: #F1D7AD;
                background-color: #080304;
                alternate-background-color: #0B0506;
                border: 1px solid #2B1015;
                gridline-color: #1D090D;
                selection-background-color: #56000F;
            }

            QHeaderView::section {
                color: #D7B282;
                background-color: #060203;
                border: none;
                border-right: 1px solid #1D090D;
                border-bottom: 1px solid #2B1015;
                padding: 7px;
            }

            QTextBrowser#chatHistory {
                color: #F1D7AD;
                background-color: #050102;
                border: 1px solid #1D090D;
                padding: 8px;
                selection-background-color: #720018;
            }

            QLabel#chatDisconnected {
                color: #A66A76;
                background-color: #080304;
                border: 1px solid #351018;
                padding: 7px 10px;
                min-width: 90px;
            }


            QLabel#chatConnected {
                color: #F1D7AD;
                background-color: #120407;
                border: 1px solid #720018;
                padding: 7px 10px;
                min-width: 90px;
            }

            QLabel#chatConnecting {
                color: #D7B282;
                background-color: #080304;
                border: 1px solid #80515B;
                padding: 7px 10px;
                min-width: 90px;
            }
            QLabel#chatSecurityNote {
                color: #80515B;
                font-size: 11px;
                padding: 4px 2px;
            }


            QLabel#sourceSummary {
                color: #D7B282;
                background-color: #080304;
                border: 1px solid #2B1015;
                padding: 7px 10px;
            }

            QLabel#osintNotice {
                color: #9A7E86;
                background-color: #080304;
                border-left: 2px solid #80515B;
                padding: 8px 10px;
            }

            QFrame#osintResourceCard {
                background-color: #080304;
                border: 1px solid #351018;
            }

            QFrame#osintResourceCard:hover {
                background-color: #0D0406;
                border-color: #80515B;
            }

            QLabel#osintResourceTitle {
                color: #D7B282;
                font-size: 19px;
                font-weight: 700;
            }

            QLabel#osintResourceType {
                color: #DC143C;
                font-size: 11px;
                font-weight: 600;
            }

            QLabel#osintResourceDescription {
                color: #C8AFA0;
                font-size: 13px;
            }

            QLabel#osintResourceUrl {
                color: #80515B;
                font-size: 11px;
                padding-top: 4px;
            }

            QLabel#osintAuthorization {
                color: #9A7E86;
                line-height: 1.4;
            }

            QListWidget#watchlistInventory,
            QListWidget#watchlistMatchList {
                color: #F1D7AD;
                background-color: #050102;
                border: 1px solid #1D090D;
                outline: none;
            }

            QListWidget#watchlistInventory::item,
            QListWidget#watchlistMatchList::item {
                border-bottom: 1px solid #1D090D;
                padding: 8px 10px;
            }

            QListWidget#watchlistInventory::item:selected,
            QListWidget#watchlistMatchList::item:selected {
                background-color: #16070A;
                border-left: 2px solid #DC143C;
            }

            QLabel#watchlistMatchCount {
                color: #D7B282;
                background-color: #080304;
                border: 1px solid #2B1015;
                padding: 6px 9px;
            }

            QLabel#watchlistStatus {
                color: #9A7E86;
                padding: 5px 2px;
            }

            QLabel#watchlistStatus[error="true"] {
                color: #DC143C;
            }

            QLabel#sourceMessage {
                color: #9A7E86;
                padding: 5px 2px;
            }

            QLabel#sourceMessage[error="true"] {
                color: #DC143C;
            }
            QStatusBar {
                color: #9A7E86;
                background-color: #050102;
                border-top: 1px solid #2B1015;
            }

            QLabel#clockLabel {
                color: #D7B282;
                padding-right: 8px;
            }
        """)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("The Network")
    app.setOrganizationName("The Network")
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())










