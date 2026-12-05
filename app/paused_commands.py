"""Owner commands for a deployment with collection disabled."""
import logging
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from app.bot_db import Database
from app.bot_http import BotAPI, TelegramError
from app.bot_runtime import owner_stop


def main():
    owner = int(os.environ["BOT_OWNER_ID"])
    if owner <= 0:
        raise ValueError("A positive BOT_OWNER_ID is required")
    api = BotAPI(os.environ["BOT_TOKEN"])
    if api.call("getMe")["username"].lower() != "casting_radar_assist_bot":
        raise RuntimeError("Unexpected Telegram bot")
    db = Database(Path(os.getenv("SQLITE_PATH", "/data/castings.db")))
    db.pause_collection()
    last_poll = 0.0

    class Health(BaseHTTPRequestHandler):
        def do_GET(self):
            ready = last_poll > 0 and time.monotonic() - last_poll < 60
            self.send_response(200 if self.path == "/healthz" and ready else 503)
            self.end_headers()

    server = HTTPServer(("", int(os.getenv("PORT", "8080"))), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        while True:
            try:
                updates = api.call("getUpdates", offset=db.cursor() + 1,
                                   allowed_updates=["message"], timeout=10)
                last_poll = time.monotonic()
                for update in updates:
                    if owner_stop(update, owner):
                        api.send(owner, "Сбор и рассылка кастингов в этом проекте остановлены.")
                    db.advance(update["update_id"])
            except (OSError, TelegramError) as exc:
                logging.warning("Owner command polling failed: %s", getattr(exc, "code", type(exc).__name__))
                time.sleep(max(5, getattr(exc, "retry_after", 0)))
    finally:
        server.shutdown()
        server.server_close()
        db.close()


if __name__ == "__main__":
    main()
