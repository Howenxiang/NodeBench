import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtWidgets import QApplication

from src.nodebench.window import Window


class SubscriptionLayout(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def test_subscription_card_tracks_visible_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = QSettings(str(Path(folder) / "layout.ini"), QSettings.IniFormat)
            with patch("src.nodebench.window.QSettings", return_value=settings):
                win = Window()
            win.setAttribute(Qt.WA_DontShowOnScreen)
            win.show()
            try:
                self.app.processEvents()
                win.plus.click()
                self.assert_rows(win, 2)
                for h in (680, 720, 795, 820):
                    win.resize(1010, h)
                    self.app.processEvents()
                    self.assert_rows(win, 2)
                win.plus.click()
                self.assert_rows(win, 3)
                for _ in range(4):
                    win.plus.click()
                for h in (680, 820):
                    win.resize(1010, h)
                    self.app.processEvents()
                    self.assert_rows(win, 2 if h == 680 else 3)
                while len(win.entries) > 1:
                    win.removeFeed(win.entries[-1])
                self.app.processEvents()
                self.assert_rows(win, 1)
            finally:
                win.close()

    def assert_rows(self, win, count):
        viewport = win.area.viewport()
        end = viewport.mapTo(win.feedsBox, QPoint(0, viewport.height())).y()
        self.assertLessEqual(end, win.feedsBox.height() - 10)
        for row, *_ in win.entries[-count:]:
            top = row.mapTo(viewport, QPoint(0, 0)).y()
            self.assertGreaterEqual(top, 0)
            self.assertLessEqual(top + row.height(), viewport.height())
