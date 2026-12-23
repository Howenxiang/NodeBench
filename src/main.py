import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from nodebench.window import Window

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    win = Window()
    win.show()
    sys.exit(app.exec())
