import json
import tempfile
import unittest
from pathlib import Path

from app.services.irc_client import (
    IRCClientThread,
    IRCMessage,
    load_chat_config,
)


class IRCMessageTests(unittest.TestCase):
    def test_parse_channel_message(self):
        message = IRCMessage.parse(
            ":alice!user@example PRIVMSG #the-network :Hello there"
        )

        self.assertEqual(message.nickname, "alice")
        self.assertEqual(message.command, "PRIVMSG")
        self.assertEqual(
            message.parameters,
            ("#the-network", "Hello there"),
        )

    def test_parse_ping(self):
        message = IRCMessage.parse(
            "PING :server-token"
        )

        self.assertEqual(message.command, "PING")
        self.assertEqual(
            message.parameters,
            ("server-token",),
        )

    def test_sanitize_text_removes_line_breaks(self):
        result = IRCClientThread.sanitize_text(
            "hello\r\nQUIT"
        )

        self.assertEqual(result, "helloQUIT")

    def test_sanitize_nickname(self):
        result = IRCClientThread.sanitize_token(
            "ghost0mod3! invalid"
        )

        self.assertEqual(result, "ghost0mod3invalid")

    def test_load_chat_config(self):
        raw_config = {
            "server": "testnet.ergo.chat",
            "port": 6697,
            "tls": True,
            "verify_certificate": True,
            "channel": "#the-network-test",
            "nickname_prefix": "network_",
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "chat.json"
            path.write_text(
                json.dumps(raw_config),
                encoding="utf-8",
            )

            config = load_chat_config(path)

        self.assertEqual(
            config.server,
            "testnet.ergo.chat",
        )
        self.assertEqual(
            config.channel,
            "#the-network-test",
        )


if __name__ == "__main__":
    unittest.main()
