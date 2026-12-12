import asyncio
import http.server
import os
import tempfile
import threading
import unittest
from unittest.mock import patch

import config
from automation.camoufox_bot import CamoufoxBot, HumanVerificationError
from core.sender import CamoufoxSender, SenderFactory


class _MockPageHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/gts_messages":
            html = """
            <html><head><title>GTS Messages</title></head>
            <body><textarea id="textarea-sandi"></textarea></body></html>
            """
        elif self.path == "/cf":
            html = """
            <html><head><title>Just a moment...</title></head>
            <body>Checking browser...</body></html>
            """
        else:
            html = """
            <html><head><title>Login</title></head>
            <body>
              <div id="app"></div>
              <script>
                setTimeout(() => {
                  document.getElementById('app').innerHTML = `
                    <input id="login-email" />
                    <input id="login-password" type="password" />
                    <button type="submit" onclick="window.location='/gts_messages'">Login</button>
                  `;
                }, 400);
              </script>
            </body></html>
            """
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def log_message(self, format, *args):
        return


class TestCamoufoxBot(unittest.TestCase):
    def test_sender_factory_returns_camoufox(self):
        sender = SenderFactory.create()
        self.assertIsInstance(sender, CamoufoxSender)

    def test_human_verification_stops_without_retry(self):
        bot = CamoufoxBot()
        calls = 0

        async def fake_execute(*args, **kwargs):
            nonlocal calls
            calls += 1
            raise HumanVerificationError("Verifikasi manual dibutuhkan")

        with patch("utils.credentials.get_credentials", return_value=("u", "p")), \
             patch.object(bot, "_execute_batch_session", side_effect=fake_execute):
            res = asyncio.run(bot.send("SAID31 WAPP 090000\nMETAR WAPP 090000Z=", log_id=1))

        self.assertFalse(res.success)
        self.assertEqual(calls, 1)
        self.assertIn("Verifikasi manual", res.error_message)

    def test_mid_batch_error_retries_only_remaining_items(self):
        bot = CamoufoxBot()
        seen_batches = []

        async def fake_session(items, username, password, retry_count):
            seen_batches.append([it["id"] for it in items])
            if len(items) == 3:
                # Item 1 succeeds, item 2 fails mid-batch -> returns 1 completed item
                from core.sender import SendResult
                return 1, [SendResult(True, 200, "ok", 0, "", 100)]
            if retry_count == 0:
                raise TimeoutError("Simulated timeout on item 2")
            from core.sender import SendResult
            return len(items), [SendResult(True, 200, "ok", retry_count, "", 100) for _ in items]

        items = [
            {"id": 1, "isi_sandi": "METAR 1="},
            {"id": 2, "isi_sandi": "SYNOP 2="},
            {"id": 3, "isi_sandi": "TAF 3="},
        ]
        with patch("utils.credentials.get_credentials", return_value=("u", "p")), \
             patch.object(bot, "_execute_batch_session", side_effect=fake_session), \
             patch("asyncio.sleep", return_value=None):
            results = asyncio.run(bot.send_batch(items))

        self.assertEqual(len(results), 3)
        self.assertTrue(all(r.success for r in results))
        self.assertEqual(seen_batches, [[1, 2, 3], [2, 3], [2, 3]])

    def test_live_camoufox_login_paste_and_verify(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockPageHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        with tempfile.TemporaryDirectory() as tmp_profile:
            try:
                bot = CamoufoxBot()
                with patch.object(config, "CMSS_LOGIN_URL", f"http://127.0.0.1:{port}/"), \
                     patch.object(config, "CMSS_GTS_URL", f"http://127.0.0.1:{port}/gts_messages"), \
                     patch.object(config, "CAMOUFOX_USER_DATA_DIR", tmp_profile), \
                     patch.object(config, "HEADLESS_MODE", True), \
                     patch.object(config, "CMSS_TIMEOUT_MS", 15000), \
                     patch("utils.credentials.get_credentials", return_value=("tester", "secret")):
                    res = asyncio.run(bot.send("SAID31 WAPP 090000\nMETAR WAPP 090000Z=", log_id=99))
                    self.assertTrue(res.success, msg=res.error_message)
                    self.assertIn("tombol Send tidak ditekan", res.confirm_text)

                    import pyperclip
                    self.assertEqual(pyperclip.paste(), "")

                    # Verify same-hour batch opens browser/login only once for multiple sandi
                    open_calls = 0
                    orig_open = bot._open_gts_page

                    async def counted_open(*args, **kwargs):
                        nonlocal open_calls
                        open_calls += 1
                        return await orig_open(*args, **kwargs)

                    with patch.object(bot, "_open_gts_page", side_effect=counted_open):
                        batch_res = asyncio.run(bot.send_batch([
                            {"id": 101, "isi_sandi": "SAID31 WAPP 090000\nMETAR WAPP 090000Z="},
                            {"id": 102, "isi_sandi": "SNID54 WAPP 090000\nAAXX 09004="},
                        ]))
                    self.assertEqual(open_calls, 1)
                    self.assertEqual(len(batch_res), 2)
                    self.assertTrue(all(r.success for r in batch_res))
                    self.assertEqual(pyperclip.paste(), "")

                    # Also verify human verification guard triggers on "Just a moment..."
                    with patch.object(config, "CMSS_LOGIN_URL", f"http://127.0.0.1:{port}/cf"):
                        cf_res = asyncio.run(bot.send("METAR WAPP 090000Z=", log_id=100))
                        self.assertFalse(cf_res.success)
                        self.assertIn("Cloudflare", cf_res.error_message)
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
