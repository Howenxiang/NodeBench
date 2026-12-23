import ctypes as ct
import json

from PySide6.QtCore import QByteArray, QSettings, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QLineEdit


class Blob(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("data", ct.c_void_p)]


def protect(data, decode=False):
    raw = ct.create_string_buffer(data)
    src = Blob(len(data), ct.addressof(raw))
    dst = Blob()
    call = (
        ct.windll.crypt32.CryptUnprotectData
        if decode
        else ct.windll.crypt32.CryptProtectData
    )
    if not call(ct.byref(src), None, None, None, None, 1, ct.byref(dst)):
        raise OSError("无法使用 Windows 用户加密")
    try:
        return ct.string_at(dst.data, dst.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(dst.data))


def save(conf, rows, remember):
    if remember:
        conf.setValue("feeds2", QByteArray(protect(json.dumps(rows).encode())))
    else:
        conf.remove("feeds2")
    conf.sync()
    if conf.status() != QSettings.NoError:
        raise OSError()


def load(conf):
    return (
        json.loads(protect(bytes(conf.value("feeds2")), True))
        if conf.contains("feeds2")
        else []
    )


class Address(QLineEdit):
    multiple = Signal(list)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Paste):
            lines = [
                v.strip()
                for v in QApplication.clipboard().text().splitlines()
                if v.strip()
            ]
            if len(lines) > 1:
                self.multiple.emit(lines)
                return
        super().keyPressEvent(event)
