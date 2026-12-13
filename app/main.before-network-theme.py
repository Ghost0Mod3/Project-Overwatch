import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)


NAVIGATION = [
    ("COMMAND CENTER", "Global monitoring overview"),
    ("INTELLIGENCE FEED", "Incoming public-source reporting"),
    ("OPERATIONS MAP", "Geographic intelligence display"),
    ("OSINT WORKBENCH", "Authorized public-source investigations"),
    ("WATCHLISTS", "Operator-defined monitoring"),
    ("INTELLIGENCE ARCHIVE", "Saved reports and evidence"),
    ("SYSTEM CONTROL", "Sources, settings, and permissions"),
]


class StatusCard(QFrame):
    def __init__(self, title, value, detail, color="#39ff72"):
        super().__init__()
        self.setObjectName("statusCard")

        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")

        value_label = QLabel(value)
        value_label.setObjectName("cardValue")
        value_label.setStyleSheet(f"color: {color};")

        detail_label = QLabel(detail)
        detail_label.setObjectName("cardDetail")
        detail_label.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        layout.addWidget(detail_label)
        layout.addStretch()


class PlaceholderPage(QWidget):
    def __init__(self, title, description):
        super().__init__()

        heading = QLabel(title)
        heading.setObjectName("pageTitle")

        description_label = QLabel(description)
        description_label.setObjectName("pageDescription")
        description_label.setWordWrap(True)

        panel = QFrame()
        panel.setObjectName("contentPanel")

        panel_label = QLabel("MODULE READY FOR DEVELOPMENT")
        panel_label.setObjectName("placeholder")
        panel_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        panel_layout = QVBoxLayout(panel)
        panel_layout.addWidget(panel_label)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 28)
        layout.setSpacing(14)
        layout.addWidget(heading)
        layout.addWidget(description_label)
        layout.addWidget(panel, 1)


class CommandCenterPage(QWidget):
    def __init__(self):
        super().__init__()

        heading = QLabel("COMMAND CENTER")
        heading.setObjectName("pageTitle")

        description = QLabel(
            "Global intelligence monitoring and operator situational overview"
        )
        description.setObjectName("pageDescription")

        cards = QGridLayout()
        cards.setSpacing(14)
        cards.addWidget(
            StatusCard(
                "COLLECTION ENGINE",
                "STANDBY",
                "No intelligence sources connected yet.",
                "#ffb000",
            ),
            0,
            0,
        )
        cards.addWidget(
            StatusCard(
                "ACTIVE REPORTS",
                "0",
                "Reports will appear after feed integration.",
            ),
            0,
            1,
        )
        cards.addWidget(
            StatusCard(
                "WATCHLIST ALERTS",
                "0",
                "No active watchlist matches.",
            ),
            0,
            2,
        )

        event_panel = QFrame()
        event_panel.setObjectName("contentPanel")

        event_title = QLabel("PRIORITY INTELLIGENCE")
        event_title.setObjectName("panelTitle")

        event_text = QLabel(
            "No reports collected. The RSS intelligence service will be "
            "connected in a later build step."
        )
        event_text.setObjectName("emptyState")
        event_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        event_text.setWordWrap(True)

        event_layout = QVBoxLayout(event_panel)
        event_layout.setContentsMargins(18, 16, 18, 18)
        event_layout.addWidget(event_title)
        event_layout.addWidget(event_text, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 28)
        layout.setSpacing(14)
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addLayout(cards)
        layout.addWidget(event_panel, 1)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Project Overwatch 2.0")
        self.resize(1440, 900)
        self.setMinimumSize(1050, 680)

        self.navigation = QListWidget()
        self.navigation.setObjectName("navigation")
        self.navigation.setFixedWidth(245)

        self.pages = QStackedWidget()

        self.pages.addWidget(CommandCenterPage())

        for title, description in NAVIGATION[1:]:
            self.pages.addWidget(PlaceholderPage(title, description))

        for title, _description in NAVIGATION:
            QListWidgetItem(title, self.navigation)

        self.navigation.setCurrentRow(0)
        self.navigation.currentRowChanged.connect(
            self.pages.setCurrentIndex
        )

        brand = QLabel("OVERWATCH")
        brand.setObjectName("brand")

        version = QLabel("COMMAND SYSTEM 2.0")
        version.setObjectName("version")

        sidebar_header = QWidget()
        sidebar_header_layout = QVBoxLayout(sidebar_header)
        sidebar_header_layout.setContentsMargins(18, 22, 18, 18)
        sidebar_header_layout.addWidget(brand)
        sidebar_header_layout.addWidget(version)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 12)
        sidebar_layout.setSpacing(0)
        sidebar_layout.addWidget(sidebar_header)
        sidebar_layout.addWidget(self.navigation, 1)

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(sidebar)
        root_layout.addWidget(self.pages, 1)

        self.setCentralWidget(root)

        status_bar = QStatusBar()
        status_bar.showMessage(
            "OVERWATCH CORE ONLINE  |  LOCAL MODE  |  NO SOURCES CONNECTED"
        )
        self.setStatusBar(status_bar)

        self.apply_theme()

    def apply_theme(self):
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #060a08;
                color: #c6e8ce;
                font-family: "Segoe UI";
                font-size: 13px;
            }

            QFrame#sidebar {
                background-color: #09100c;
                border-right: 1px solid #1d5a30;
            }

            QLabel#brand {
                color: #39ff72;
                font-size: 23px;
                font-weight: 800;
                letter-spacing: 3px;
            }

            QLabel#version {
                color: #588965;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
            }

            QListWidget#navigation {
                background: transparent;
                border: none;
                outline: none;
                padding: 8px;
            }

            QListWidget#navigation::item {
                color: #78a984;
                border-left: 3px solid transparent;
                padding: 14px 12px;
                margin: 2px 0;
            }

            QListWidget#navigation::item:hover {
                color: #c6e8ce;
                background-color: #101c15;
            }

            QListWidget#navigation::item:selected {
                color: #39ff72;
                background-color: #102318;
                border-left: 3px solid #39ff72;
            }

            QLabel#pageTitle {
                color: #39ff72;
                font-size: 25px;
                font-weight: 800;
                letter-spacing: 2px;
            }

            QLabel#pageDescription {
                color: #6f9c79;
                font-size: 13px;
            }

            QFrame#statusCard,
            QFrame#contentPanel {
                background-color: #0b130e;
                border: 1px solid #183d24;
                border-radius: 3px;
            }

            QLabel#cardTitle,
            QLabel#panelTitle {
                color: #79aa84;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1px;
            }

            QLabel#cardValue {
                font-size: 23px;
                font-weight: 800;
            }

            QLabel#cardDetail,
            QLabel#emptyState,
            QLabel#placeholder {
                color: #587462;
            }

            QStatusBar {
                background-color: #09100c;
                color: #39ff72;
                border-top: 1px solid #1d5a30;
                padding-left: 8px;
            }
        """)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Project Overwatch 2.0")
    app.setOrganizationName("Project Overwatch")
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
