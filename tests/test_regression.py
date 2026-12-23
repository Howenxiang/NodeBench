import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QSettings

from scripts.get_mihomo import install
from src.nodebench import engine, feeds
from src.nodebench.window import Task


class RegressionTests(unittest.TestCase):
    def test_duplicate_node_names_are_scoped_to_feed(self):
        task = Task(
            ({"A": b"a", "B": b"b"}, "Cloudflare", 1, 1, "speed"),
            [{("A", "same"), ("B", "same"), ("A", "extra")}],
        )
        with patch.object(engine, "run", return_value="测速完成") as run:
            task.run()
        self.assertEqual(
            [(c.args[0], c.args[-2], c.args[-1]) for c in run.call_args_list],
            [(b"a", {"same", "extra"}, "A"), (b"b", {"same"}, "B")],
        )

    def query(self, text):
        response = MagicMock()
        response.__enter__.return_value.raw.read.return_value = text.encode()
        with patch.object(engine, "get", return_value=response):
            return engine.ping0(None)

    def test_ipv6(self):
        result = self.query("2001:db8::1\n测试地区\nAS64500\nExample\n")
        self.assertEqual(result, ("2001:db8::1", "测试地区", "AS64500", "Example", ""))

    def test_invalid_response(self):
        with self.assertRaises(engine.Problem):
            self.query("<html>unavailable</html>")

    def test_bad_archive_does_not_write_binary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mihomo.exe"
            with self.assertRaises(ValueError):
                install(b"invalid", path)
            self.assertFalse(path.exists())

    @unittest.skipUnless(sys.platform == "win32", "Windows DPAPI")
    def test_remember_and_forget(self):
        with tempfile.TemporaryDirectory() as folder:
            conf = QSettings(str(Path(folder) / "test.ini"), QSettings.IniFormat)
            rows = [["示例", "https://example.invalid/feed", True]]
            feeds.save(conf, rows, True)
            self.assertEqual(feeds.load(conf), rows)
            feeds.save(conf, [], False)
            self.assertEqual(feeds.load(conf), [])
            del conf
