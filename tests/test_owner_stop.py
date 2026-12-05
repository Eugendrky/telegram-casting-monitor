import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.bot_runtime import owner_stop, run


class OwnerStopTests(unittest.TestCase):
    def test_owner_private_message_only(self):
        message = {"text": "/stop", "chat": {"type": "private", "id": 7}, "from": {"id": 7}}
        self.assertTrue(owner_stop({"message": message}, 7))
        self.assertFalse(owner_stop({"message": message}, 8))
        message["chat"]["type"] = "group"
        self.assertFalse(owner_stop({"message": message}, 7))

    def test_stop_precedes_delivery_and_survives_restart(self):
        updates = [{"update_id": 8, "channel_post": {}}, {"update_id": 9, "message": {
            "text": "/stop", "chat": {"type": "private", "id": 7}, "from": {"id": 7}}}]
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "BOT_TOKEN": "test", "BOT_OWNER_ID": "7", "SQLITE_PATH": str(Path(folder)/"db")
        }, clear=True), patch("app.bot_runtime.BotAPI") as api, patch("app.bot_runtime.Receiver") as receiver, patch("app.bot_runtime.monitor_public"):
            api.return_value.get_updates.return_value = updates
            self.assertEqual(asyncio.run(run()), "stopped")
            receiver.return_value.flush.assert_not_called()
            receiver.return_value.process.assert_not_called()
            api.reset_mock()
            self.assertTrue(asyncio.run(run()))
            api.assert_not_called()
