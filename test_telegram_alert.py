import io
import json
import os
import ssl
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import telegram_alert


class TelegramAlertTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, CREDENTIALS_DIRECTORY=directory.name)
        env.start()
        self.addCleanup(env.stop)
        self.file = Path(directory.name) / "telegram.json"
        self.config = {"token": "123:fake_Token-1", "chat_id": "-987654"}
        self.file.write_text(json.dumps(self.config))

        transport = patch("http.client.HTTPSConnection")
        self.https = transport.start()
        self.addCleanup(transport.stop)
        self.connection = self.https.return_value
        self.response = self.connection.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"ok":true}'

    def run_alert(self, error=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = telegram_alert.main()
        self.assertEqual(status, 1 if error else 0)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), error + "\n" if error else "")

    def test_only_fixed_message_and_destination_sent_over_verified_tls(self):
        for chat_id in ("-987654", -987654, "987654", 987654):
            with self.subTest(chat_id=chat_id):
                self.https.reset_mock()
                self.file.write_text(json.dumps(dict(self.config, chat_id=chat_id)))
                self.run_alert()
                self.https.assert_called_once()
                args, options = self.https.call_args
                self.assertEqual(args, ("api.telegram.org",))
                self.assertTrue(0 < options["timeout"] <= 15)
                self.assertTrue(options["context"].check_hostname)
                self.assertEqual(options["context"].verify_mode, ssl.CERT_REQUIRED)
                self.connection.request.assert_called_once()
                method, path, body, headers = self.connection.request.call_args.args
                self.assertEqual((method, path), ("POST", "/bot123:fake_Token-1/sendMessage"))
                self.assertEqual(headers, {"Content-Type": "application/json"})
                self.assertEqual(json.loads(body), {
                    "chat_id": chat_id, "text": "Honey Game: first move played."})

    def test_bad_credentials_never_connect(self):
        error = "Honey Game: invalid Telegram configuration."
        self.file.unlink()
        self.run_alert(error)
        self.file.write_text('{"token":"123:fake_Token-1"')
        self.run_alert(error)
        for config in [None, {}, {"token": self.config["token"]},
                       dict(self.config, token="123:fake/other"),
                       dict(self.config, token=None), dict(self.config, chat_id=True),
                       dict(self.config, chat_id=1.5), dict(self.config, chat_id="@name")]:
            with self.subTest(config=config):
                self.file.write_text(json.dumps(config))
                self.run_alert(error)
        self.https.assert_not_called()

    def test_rejections_and_invalid_responses_are_private_and_not_retried(self):
        for status, data in [(302, b'{"ok":true}'), (403, b'{"ok":true}'),
                             (200, b'{"ok":false,"description":"private error"}'),
                             (200, b'{"ok":1}'), (200, b'private error'),
                             (200, b'{"ok":true}' + b' ' * telegram_alert.RESPONSE_LIMIT)]:
            with self.subTest(status=status, size=len(data)):
                self.https.reset_mock()
                self.response.status = status
                self.response.read.return_value = data
                self.run_alert("Honey Game: Telegram alert failed.")
                self.https.assert_called_once()
                self.connection.request.assert_called_once()
                if status == 200:
                    self.response.read.assert_called_once_with(telegram_alert.RESPONSE_LIMIT + 1)

    def test_transport_exception_never_reaches_logs(self):
        self.connection.request.side_effect = TimeoutError(
            "https://api.telegram.org/bot123:fake_Token-1/sendMessage chat_id=-987654")
        self.run_alert("Honey Game: Telegram alert failed.")
        self.connection.close.assert_called_once()
