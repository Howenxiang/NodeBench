from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygon,
    QRegion,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMenu,
    QPushButton,
    QStyledItemDelegate,
    QTableWidgetItem,
    QVBoxLayout,
)

paths = {
    "plus": '<path d="M5 12h14M12 5v14" stroke="#ffffff" stroke-width="2.5"/>',
    "minus": '<path d="M6 6l12 12M6 18L18 6"/>',
    "logo": '<rect width="24" height="24" rx="7" fill="#3264ee" stroke="none"/><path d="M5 15l5-6 4 5 5-6" stroke="white" stroke-width="2.5"/>',
    "cloud": '<path fill="#f48120" stroke="none" d="M1 17q0-5 5-5C6 3 18 3 18 12Q23 12 23 18H1Z"/><path d="M3 15h12l2-2" stroke="white" stroke-width="1.4"/>',
    "gauge": '<path d="M5 19a10 10 0 1 1 14 0M12 14l5-7" stroke="#3675ff" stroke-width="2.5"/><circle cx="12" cy="14" r="1.6" fill="#3675ff" stroke="none"/>',
    "fast": '<path fill="#e50914" stroke="none" d="M6 2h4l4 11V2h4v20l-4-.6-4-11v11L6 22Z"/>',
    "play": '<path d="M6 4l13 8-13 8Z" fill="white" stroke="none"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="2" fill="white" stroke="none"/>',
    "folder": '<path d="M2 6V4h7l3 3h10v13H2Z"/>',
    "export": '<path d="M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5"/>',
    "network": '<rect x="9" y="2" width="6" height="6" rx="1"/><path d="M12 8v4H5v4m7-4h7v4"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="16" y="16" width="6" height="6" rx="1"/>',
    "peak": '<path d="M3 18l7-8 4 4 7-9m-7 0h7v7"/>',
    "avg": '<path d="M2 12h5l3-8 5 16 3-8h4"/>',
    "data": '<path d="M7 3v17l-5-5m15 6V4l5 5"/>',
    "empty": '<circle cx="12" cy="12" r="3"/><path d="M6 6q-6 6 0 12M18 6q6 6 0 12M9 9q-3 3 0 6M15 9q3 3 0 6"/>',
}


def icon(key, color="#667793", size=44):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8">{paths[key]}</svg>'
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pix)


def line(parent, vertical=False, pad=0, gap=10):
    box = (QVBoxLayout if vertical else QHBoxLayout)()
    if isinstance(parent, QLayout):
        parent.addLayout(box)
    else:
        parent.setLayout(box)
    box.setContentsMargins(pad, pad, pad, pad)
    box.setSpacing(gap)
    return box


def add(box, w, stretch=0):
    box.addWidget(w, stretch)
    return w


def label(box, t, kind="", stretch=0):
    w = add(box, QLabel(t), stretch)
    w.setObjectName(kind)
    w.setTextFormat(Qt.PlainText)
    return w


def button(box, t, fn, key="", kind="", stretch=0):
    w = add(box, QPushButton(t), stretch)
    w.setObjectName(kind)
    w.setCursor(Qt.PointingHandCursor)
    if key:
        w.setIcon(icon(key))
    w.clicked.connect(fn)
    return w


def panel(box, stretch=0):
    w = add(box, QFrame(), stretch)
    w.setObjectName("card")
    return w


class Popup(QMenu):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setStyleSheet("""
        QMenu {padding:6px; border:none; background:white; font:13px "Microsoft YaHei UI"}
        QMenu::item {padding:8px 34px 8px 12px}
        """)
        self.chosen = None

    def clipCorners(self):
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 8, 8)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.clipCorners()

    def showEvent(self, event):
        super().showEvent(event)
        self.clipCorners()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.white)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#d5dfef"), 1))
        painter.setBrush(QColor("white"))
        painter.drawRoundedRect(
            QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 11, 11
        )
        for act in self.actions():
            box = self.actionGeometry(act).adjusted(0, 1, 0, -1)
            selected = act == self.chosen
            hover = act == self.activeAction()
            if selected or hover:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#e9f1ff" if selected else "#f1f5fb"))
                painter.drawRoundedRect(box, 6, 6)
            painter.setPen(QColor("#285edc" if selected else "#17253e"))
            painter.drawText(
                box.adjusted(11, 0, -24, 0), Qt.AlignLeft | Qt.AlignVCenter, act.text()
            )
            if selected:
                x, y = box.right() - 17, box.center().y()
                painter.setPen(
                    QPen(
                        QColor("#3264ed"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin
                    )
                )
                painter.drawPolyline(
                    QPolygon(
                        [QPoint(x - 5, y), QPoint(x - 2, y + 3), QPoint(x + 5, y - 4)]
                    )
                )
        painter.end()


class Choice(QComboBox):
    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.popup = Popup(self)
        self.popup.aboutToHide.connect(self.closed)

    def closed(self):
        self.setProperty("expanded", False)
        self.style().polish(self)
        self.update()

    def showPopup(self):
        if not self.count() or self.popup.isVisible():
            return
        menu = self.popup
        menu.clear()
        for i in range(self.count()):
            action = menu.addAction(self.itemText(i))
            if i == self.currentIndex():
                menu.chosen = action
            action.triggered.connect(lambda checked=False, i=i: self.choose(i))
        self.setProperty("expanded", True)
        self.style().polish(self)
        self.update()
        menu.setMinimumWidth(max(self.width(), 132))
        size = menu.sizeHint()
        pos = self.mapToGlobal(QPoint(0, self.height() + 5))
        screen = self.screen().availableGeometry()
        if pos.y() + size.height() > screen.bottom():
            pos.setY(self.mapToGlobal(QPoint(0, 0)).y() - size.height() - 5)
        pos.setX(max(screen.left(), min(pos.x(), screen.right() - size.width() + 1)))
        menu.popup(pos)
        menu.setActiveAction(menu.chosen)

    def choose(self, i):
        self.setCurrentIndex(i)
        self.activated.emit(i)

    def hidePopup(self):
        self.popup.close()
        super().hidePopup()

    def wheelEvent(self, event):
        event.ignore()


class Number(QTableWidgetItem):
    def __lt__(self, b):
        return (self.data(Qt.UserRole) or -1) < (b.data(Qt.UserRole) or -1)


class Bars(QStyledItemDelegate):
    def paint(self, p, opt, idx):
        super().paint(p, opt, idx)
        v = idx.data(Qt.UserRole)
        if v is None:
            return
        r = opt.rect.adjusted(9, 0, -84, 0)
        if r.width() < 10:
            return
        p.save()
        p.setPen(Qt.NoPen)
        p.setRenderHint(QPainter.Antialiasing)
        track = QRectF(r.left(), r.center().y() - 3, r.width(), 6)
        p.setBrush(QColor(128, 145, 180, 40))
        p.drawRoundedRect(track, 3, 3)
        track.setWidth(max(4, r.width() * min(1, v / max(1, self.parent().peak))))
        p.setBrush(
            QColor("#18b589" if v >= 100 else "#5186fc" if v >= 20 else "#ed9c39")
        )
        p.drawRoundedRect(track, 3, 3)
        p.restore()
