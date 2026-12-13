import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)


class Panel(QFrame):
    def __init__(self, title):
        super().__init__()

        self.setObjectName("panel")

        header = QLabel(title)
        header.setObjectName("panelTitle")

        self.content = QVBoxLayout()

        layout = QVBoxLayout(self)
        layout.addWidget(header)
        layout.addLayout(self.content, 1)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("The Network")
        self.resize(1600, 950)

        # HEADER

        logo = QLabel("◈")
        logo.setObjectName("logo")

        title = QLabel("THE NETWORK")
        title.setObjectName("title")

        subtitle = QLabel("Global Intelligence System")
        subtitle.setObjectName("subtitle")

        title_layout = QVBoxLayout()
        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        toolbar = QHBoxLayout()

        for item in [
            "Watchlists",
            "Archive",
            "OSINT",
            "Sources",
            "Settings"
        ]:
            toolbar.addWidget(QPushButton(item))

        toolbar.addStretch()

        header = QWidget()

        header_layout = QHBoxLayout(header)
        header_layout.addWidget(logo)
        header_layout.addLayout(title_layout)
        header_layout.addStretch()
        header_layout.addLayout(toolbar)

        # ACTIVE EVENTS

        active_events = Panel("ACTIVE EVENTS")

        for level, text in [
            ("CRITICAL", "Ukraine drone activity"),
            ("HIGH", "CISA advisory released"),
            ("ELEVATED", "Taiwan naval movement")
        ]:
            line = QLabel(f"[{level}]  {text}")
            active_events.content.addWidget(line)

        active_events.content.addStretch()

        # SIGNALS

        signals = Panel("GLOBAL SIGNALS")

        for signal in [
            "Ukraine      HIGH",
            "Taiwan       GUARDED",
            "Cyber        LOW",
            "Infrastructure LOW"
        ]:
            signals.content.addWidget(QLabel(signal))

        signals.content.addStretch()

        # MAP

        operations_map = Panel("GLOBAL OPERATIONS MAP")

        map_placeholder = QLabel(
            "\n\n\nWorld map will appear here\n\n\n"
        )
        map_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)

        operations_map.content.addWidget(map_placeholder)

        # WATCHLISTS

        watchlists = Panel("WATCHLISTS")

        watchlists.content.addWidget(
            QLabel("Infrastructure")
        )

        watchlists.content.addWidget(
            QLabel("Cyber")
        )

        watchlists.content.addWidget(
            QLabel("Ukraine")
        )

        watchlists.content.addStretch()

        # STATUS

        status_panel = Panel("SYSTEM STATUS")

        status_panel.content.addWidget(
            QLabel("Database: Online")
        )

        status_panel.content.addWidget(
            QLabel("Sources Loaded: 0")
        )

        status_panel.content.addWidget(
            QLabel("Articles: 0")
        )

        status_panel.content.addStretch()

        # GRID

        grid = QGridLayout()

        grid.addWidget(active_events, 0, 0)
        grid.addWidget(signals, 0, 1)

        grid.addWidget(
            operations_map,
            1,
            0,
            1,
            2
        )

        grid.addWidget(watchlists, 2, 0)
        grid.addWidget(status_panel, 2, 1)

        root = QWidget()

        root_layout = QVBoxLayout(root)

        root_layout.addWidget(header)
        root_layout.addLayout(grid)

        self.setCentralWidget(root)

        status_bar = QStatusBar()

        status_bar.showMessage(
            "NETWORK ONLINE | LOCAL MODE | NO SOURCES CONNECTED"
        )

        self.setStatusBar(status_bar)

        self.setStyleSheet("""

            QWidget {
                background: #030000;
                color: #F1D7AD;
                font-family: Segoe UI;
            }

            QLabel#logo {
                color: #DC143C;
                font-size: 26px;
                font-weight: bold;
            }

            QLabel#title {
                color: #F1D7AD;
                font-size: 22px;
                font-weight: 700;
            }

            QLabel#subtitle {
                color: #A66A76;
                font-size: 10px;
            }

            QFrame#panel {
                border: 1px solid #2B1015;
                background: #0B0506;
            }

            QLabel#panelTitle {
                color: #D7B282;
                font-weight: 700;
                padding: 4px;
            }

            QPushButton {
                background: #0B0506;
                border: 1px solid #2B1015;
                padding: 6px;
            }

            QPushButton:hover {
                border: 1px solid #DC143C;
            }

            QStatusBar {
                border-top: 1px solid #2B1015;
                color: #DC143C;
            }

        """)


def main():
    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
