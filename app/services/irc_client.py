from __future__ import annotations

import json
import queue
import socket
import ssl
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QThread, Signal


DEFAULT_CHAT_CONFIG = Path("config/chat.json")


@dataclass(frozen=True, slots=True)
class ChatConfig:
    server: str
    port: int
    tls: bool
    verify_certificate: bool
    channel: str
    nickname_prefix: str

    def __post_init__(self):
        if not self.server.strip():
            raise ValueError("IRC server cannot be empty.")

        if not 1 <= int(self.port) <= 65535:
            raise ValueError("IRC port must be between 1 and 65535.")

        if not self.channel.startswith("#"):
            raise ValueError("IRC channel must begin with #.")

        if not self.nickname_prefix.strip():
            raise ValueError("Nickname prefix cannot be empty.")


@dataclass(frozen=True, slots=True)
class IRCMessage:
    prefix: str
    command: str
    parameters: tuple[str, ...]

    @classmethod
    def parse(cls, line: str) -> "IRCMessage":
        line = line.strip("\r\n ")

        if not line:
            raise ValueError("IRC message cannot be empty.")

        prefix = ""

        if line.startswith(":"):
            prefix, separator, line = line[1:].partition(" ")

            if not separator:
                raise ValueError("Malformed IRC prefix.")

        trailing = None

        if " :" in line:
            line, trailing = line.split(" :", 1)

        parts = line.split()

        if not parts:
            raise ValueError("IRC command is missing.")

        command = parts.pop(0).upper()
        parameters = parts

        if trailing is not None:
            parameters.append(trailing)

        return cls(
            prefix=prefix,
            command=command,
            parameters=tuple(parameters),
        )

    @property
    def nickname(self) -> str:
        if not self.prefix:
            return ""

        return self.prefix.split("!", 1)[0]


def load_chat_config(
    path: Path = DEFAULT_CHAT_CONFIG,
) -> ChatConfig:
    if not path.exists():
        raise FileNotFoundError(
            f"Chat configuration not found: {path}"
        )

    with path.open("r", encoding="utf-8-sig") as file:
        raw_config = json.load(file)

    if not isinstance(raw_config, dict):
        raise ValueError(
            "Chat configuration must contain a JSON object."
        )

    return ChatConfig(**raw_config)


class IRCClientThread(QThread):
    connected = Signal()
    disconnected = Signal(str)
    status_changed = Signal(str)
    message_received = Signal(str, str, str)
    user_list_received = Signal(list)
    client_error = Signal(str)

    def __init__(
        self,
        config: ChatConfig,
        nickname: str,
        parent=None,
    ):
        super().__init__(parent)

        self.config = config
        self.nickname = self.sanitize_token(nickname)
        self.socket = None

        self._stop_requested = False
        self._registered = False
        self._joined = False
        self._outgoing = queue.Queue()

        if not self.nickname:
            raise ValueError("Nickname cannot be empty.")

    def run(self):
        reason = "Disconnected"

        try:
            self.status_changed.emit("Connecting securely...")
            self.socket = self.create_socket()

            self.send_immediately(
                f"NICK {self.nickname}"
            )
            self.send_immediately(
                f"USER {self.nickname} 0 * :The Network user"
            )

            self.read_loop()

        except Exception as error:
            reason = str(error)
            self.client_error.emit(reason)

        finally:
            self.close_socket()
            self.disconnected.emit(reason)

    def create_socket(self):
        raw_socket = socket.create_connection(
            (
                self.config.server,
                self.config.port,
            ),
            timeout=12,
        )

        raw_socket.settimeout(1.0)

        if not self.config.tls:
            return raw_socket

        if self.config.verify_certificate:
            context = ssl.create_default_context()
        else:
            context = ssl._create_unverified_context()

        return context.wrap_socket(
            raw_socket,
            server_hostname=(
                self.config.server
                if self.config.verify_certificate
                else None
            ),
        )

    def read_loop(self):
        receive_buffer = ""

        while not self._stop_requested:
            self.flush_outgoing_messages()

            try:
                chunk = self.socket.recv(4096)
            except socket.timeout:
                continue

            if not chunk:
                raise ConnectionError(
                    "The IRC server closed the connection."
                )

            receive_buffer += chunk.decode(
                "utf-8",
                errors="replace",
            )

            while "\r\n" in receive_buffer:
                line, receive_buffer = receive_buffer.split(
                    "\r\n",
                    1,
                )

                if line:
                    self.handle_line(line)

        reason = "Client disconnected"
        self.send_immediately(
            f"QUIT :{reason}",
            ignore_errors=True,
        )

    def handle_line(self, line: str):
        message = IRCMessage.parse(line)

        if message.command == "PING":
            token = (
                message.parameters[-1]
                if message.parameters
                else ""
            )
            self.send_immediately(
                f"PONG :{token}"
            )
            return

        if message.command == "001":
            self._registered = True
            self.status_changed.emit(
                "Registered. Joining channel..."
            )
            self.send_immediately(
                f"JOIN {self.config.channel}"
            )
            return

        if message.command == "433":
            raise RuntimeError(
                "Nickname is already in use."
            )

        if message.command == "JOIN":
            channel = (
                message.parameters[-1]
                if message.parameters
                else self.config.channel
            )

            if message.nickname.casefold() == self.nickname.casefold():
                self._joined = True
                self.connected.emit()
                self.status_changed.emit(
                    f"Connected to {channel}"
                )

            self.message_received.emit(
                channel,
                "System",
                f"{message.nickname} joined",
            )
            return

        if message.command == "PART":
            channel = (
                message.parameters[0]
                if message.parameters
                else self.config.channel
            )

            self.message_received.emit(
                channel,
                "System",
                f"{message.nickname} left",
            )
            return

        if message.command == "QUIT":
            self.message_received.emit(
                self.config.channel,
                "System",
                f"{message.nickname} disconnected",
            )
            return

        if message.command == "PRIVMSG":
            if len(message.parameters) < 2:
                return

            target = message.parameters[0]
            text = message.parameters[1]

            self.message_received.emit(
                target,
                message.nickname,
                text,
            )
            return

        if message.command == "353":
            if not message.parameters:
                return

            names = message.parameters[-1].split()
            cleaned_names = [
                name.lstrip("@+%&~")
                for name in names
                if name
            ]

            self.user_list_received.emit(cleaned_names)

    def send_channel_message(self, message: str):
        message = self.sanitize_text(message)

        if not message or not self._joined:
            return

        self._outgoing.put(
            f"PRIVMSG {self.config.channel} :{message}"
        )

    @staticmethod
    def validate_channel(channel):
        channel = str(channel or "").strip()

        if (
            not channel.startswith("#")
            or len(channel) < 2
            or len(channel) > 100
            or any(
                character.isspace()
                or character in ",:"
                for character in channel
            )
        ):
            raise ValueError(
                "Invalid IRC channel name."
            )

        return channel

    def join_channel(self, channel):
        channel = self.validate_channel(channel)

        if not self._registered:
            return False

        self._outgoing.put(
            f"JOIN {channel}"
        )

        return True

    def leave_channel(self, channel):
        channel = self.validate_channel(channel)

        if not self._registered:
            return False

        self._outgoing.put(
            f"PART {channel}"
        )

        return True

    def request_disconnect(self):
        self._stop_requested = True

    def flush_outgoing_messages(self):
        while True:
            try:
                command = self._outgoing.get_nowait()
            except queue.Empty:
                break

            self.send_immediately(command)

    def send_immediately(
        self,
        command: str,
        ignore_errors: bool = False,
    ):
        if self.socket is None:
            return

        command = self.sanitize_command(command)

        if not command:
            return

        try:
            self.socket.sendall(
                (command + "\r\n").encode("utf-8")
            )
        except OSError:
            if not ignore_errors:
                raise

    def close_socket(self):
        if self.socket is None:
            return

        try:
            self.socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

        try:
            self.socket.close()
        except OSError:
            pass

        self.socket = None

    @staticmethod
    def sanitize_command(value: str) -> str:
        return str(value or "").replace(
            "\r",
            "",
        ).replace(
            "\n",
            "",
        ).strip()

    @staticmethod
    def sanitize_text(value: str) -> str:
        sanitized = IRCClientThread.sanitize_command(value)
        return sanitized[:400]

    @staticmethod
    def sanitize_token(value: str) -> str:
        value = IRCClientThread.sanitize_command(value)

        allowed = []

        for character in value:
            if character.isalnum() or character in "_-[]{}":
                allowed.append(character)

        return "".join(allowed)[:24]
