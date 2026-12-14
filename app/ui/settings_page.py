from __future__ import annotations
import json
import os
import tempfile
from pathlib import Path
from PySide6.QtWidgets import QWidget, QLabel, QLineEdit, QComboBox, QPushButton, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "config" / "ui_settings.json"
TABS = ["Dashboard", "Active Events", "Global Signals", "Operations Map", "Watchlists", "System Status", "Network Chat", "OSINT", "Sources", "Settings"]
DEFAULTS = {"startup_tab": "Dashboard", "irc_server": "irc.libera.chat", "irc_nickname": "ghost0mod3", "irc_channel": "##the-network-test"}

def validate(data):
    if not isinstance(data, dict):
        raise ValueError("Settings must be an object")
    result = dict(DEFAULTS)
    for key in DEFAULTS:
        if key in data:
            if not isinstance(data[key], str):
                raise ValueError(key + " must be text")
            result[key] = data[key].strip()
    if result["startup_tab"] not in TABS:
        raise ValueError("Invalid startup tab")
    server = result["irc_server"]
    if not server or len(server) > 253 or any(x.isspace() for x in server) or "/" in server or ":" in server:
        raise ValueError("Enter an IRC hostname without port or URL")
    nick = result["irc_nickname"]
    if not nick or len(nick) > 30 or any(x.isspace() or x in ",\r\n" for x in nick):
        raise ValueError("Invalid nickname")
    channel = result["irc_channel"]
    if not channel.startswith("#") or len(channel) < 2 or len(channel) > 100 or any(x.isspace() or x in ",\r\n" for x in channel):
        raise ValueError("Invalid channel")
    return result

def load_app_settings():
    if not SETTINGS_PATH.exists():
        return dict(DEFAULTS)
    return validate(json.loads(SETTINGS_PATH.read_text(encoding="utf-8-sig")))

def save_app_settings(data):
    data = validate(data)
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=SETTINGS_PATH.parent, prefix=".settings-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(temporary, SETTINGS_PATH)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return data

class SettingsPage(QWidget):
    def __init__(self, tabs):
        super().__init__()
        self.tabs = tabs
        heading = QLabel("Settings")
        heading.setObjectName("pageTitle")
        description = QLabel("Workspace preferences and IRC connection defaults.")
        description.setObjectName("pageDescription")
        general = QGroupBox("General")
        self.startup = QComboBox()
        self.startup.addItems(TABS)
        QFormLayout(general).addRow("Startup tab", self.startup)
        chat = QGroupBox("Network Chat Defaults")
        self.server = QLineEdit()
        self.nickname = QLineEdit()
        self.channel = QLineEdit()
        chat_form = QFormLayout(chat)
        chat_form.addRow("Server", self.server)
        chat_form.addRow("Nickname", self.nickname)
        chat_form.addRow("Channel", self.channel)
        note = QLabel("TLS and certificate verification remain controlled by the IRC client. Restart to apply changes.")
        note.setWordWrap(True)
        chat_form.addRow(note)
        workspace = QGroupBox("Workspace")
        links = QHBoxLayout(workspace)
        for name in ("Sources", "Watchlists"):
            button = QPushButton("Open " + name)
            button.clicked.connect(lambda checked=False, n=name: self.open_tab(n))
            links.addWidget(button)
        links.addStretch()
        self.status = QLabel()
        self.status.setWordWrap(True)
        save = QPushButton("Save Settings")
        save.setObjectName("primaryButton")
        save.clicked.connect(self.save)
        reload = QPushButton("Reload")
        reload.clicked.connect(self.reload)
        defaults = QPushButton("Restore Defaults")
        defaults.clicked.connect(self.restore_defaults)
        buttons = QHBoxLayout()
        for button in (save, reload, defaults):
            buttons.addWidget(button)
        buttons.addStretch()
        path_label = QLabel("Configuration: " + str(SETTINGS_PATH))
        path_label.setWordWrap(True)
        path_label.setStyleSheet("color: #9A7E86;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(12)
        for widget in (heading, description, general, chat, workspace):
            layout.addWidget(widget)
        layout.addLayout(buttons)
        layout.addWidget(self.status)
        layout.addWidget(path_label)
        layout.addStretch()
        self.reload()

    def open_tab(self, name):
        for index in range(self.tabs.count()):
            if self.tabs.tabText(index) == name:
                self.tabs.setCurrentIndex(index)
                return

    def populate(self, data):
        self.startup.setCurrentText(data["startup_tab"])
        self.server.setText(data["irc_server"])
        self.nickname.setText(data["irc_nickname"])
        self.channel.setText(data["irc_channel"])

    def show_status(self, message, error=False):
        self.status.setText(message)
        self.status.setStyleSheet("color: #DC143C;" if error else "color: #D7B282;")

    def reload(self):
        try:
            self.populate(load_app_settings())
            self.show_status("Settings loaded.")
        except (OSError, ValueError) as error:
            self.show_status("Load failed: " + str(error), True)

    def restore_defaults(self):
        self.populate(DEFAULTS)
        self.show_status("Defaults loaded. Select Save Settings to persist.")

    def save(self):
        try:
            save_app_settings({"startup_tab": self.startup.currentText(), "irc_server": self.server.text(), "irc_nickname": self.nickname.text(), "irc_channel": self.channel.text()})
            self.show_status("Settings saved. Restart The Network to apply defaults.")
        except (OSError, ValueError) as error:
            self.show_status("Save failed: " + str(error), True)
