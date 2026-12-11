# -*- coding: utf-8 -*-
"""
MasaustuWidget - Kurulumsuz, tek .exe'ye derlenebilen modüler masaüstü widget uygulaması.

Gereksinim : Python 3.10+  ve  PyQt6
Çalıştırma : python main.py
İkon üretme: python main.py --make-ico   (MasaustuWidget.ico dosyasını üretir, derleme için)

Tüm stil (QSS), ikon (kodla çizilir) ve veri yapıları bu dosyanın içindedir.
Kullanıcı verileri: %LOCALAPPDATA%\\MasaustuWidget\\config.json
"""
from __future__ import annotations

import calendar
import copy
import json
import os
import sys
import tempfile
import traceback
from datetime import date, datetime, timedelta
from decimal import Decimal, DivisionByZero, InvalidOperation, getcontext

from PyQt6.QtCore import QLockFile, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QAction,
    QActionGroup,
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "MasaustuWidget"
APP_TITLE = "Masaüstü Widget"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

getcontext().prec = 28

MONTHS_TR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
             "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
DAYS_TR = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
DAYS_SHORT_TR = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


# ----------------------------------------------------------------------------
# Yardımcılar: yollar, günlük (log), otomatik başlatma
# ----------------------------------------------------------------------------
def config_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, APP_NAME)


def log_error(message: str) -> None:
    try:
        os.makedirs(config_dir(), exist_ok=True)
        with open(os.path.join(config_dir(), "errors.log"), "a", encoding="utf-8") as fh:
            fh.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}\n")
    except OSError:
        pass


def _autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{sys.executable}" "{os.path.abspath(__file__)}"'


def is_autostart() -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except Exception:
        return False


def set_autostart(enabled: bool) -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, _autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception as exc:  # Windows dışı sistemlerde winreg yoktur
        log_error(f"Otomatik başlatma ayarlanamadı: {exc}")
        return False


# ----------------------------------------------------------------------------
# Temalar ve QSS
# ----------------------------------------------------------------------------
THEMES = {
    "Koyu Mod": dict(bg="#1e2028", surface="#2a2d38", fg="#eceef4", muted="#8d92a3",
                     accent="#5b9bff", accent_fg="#0d1220", border="#3b3f4e", danger="#ff5d6c"),
    "Açık Mod": dict(bg="#f7f8fc", surface="#e8ebf4", fg="#1d2130", muted="#697089",
                     accent="#3b6fe0", accent_fg="#ffffff", border="#d2d6e4", danger="#d93a4a"),
    "Neon / Siber": dict(bg="#0a0a18", surface="#16163a", fg="#e8fffb", muted="#8083b8",
                         accent="#00f5d4", accent_fg="#04141a", border="#ff2bd6", danger="#ff3860"),
    "Pastel": dict(bg="#fff5fa", surface="#f4e8ff", fg="#4b3f5e", muted="#9b8db3",
                   accent="#f27ab4", accent_fg="#ffffff", border="#e6d3fa", danger="#e25577"),
}
DEFAULT_THEME = "Koyu Mod"


def build_qss(t: dict) -> str:
    return f"""
    QLabel {{ color: {t['fg']}; background: transparent; }}
    QLabel#title {{ color: {t['muted']}; font-size: 9pt; font-weight: 600; }}
    QLabel#muted {{ color: {t['muted']}; font-size: 8pt; }}
    QLabel#accent {{ color: {t['accent']}; font-weight: 600; }}
    QToolTip {{ background: {t['surface']}; color: {t['fg']}; border: 1px solid {t['border']}; padding: 3px; }}

    QPushButton#hdrBtn {{
        background: transparent; color: {t['muted']}; border: none; border-radius: 6px;
        padding: 2px 7px; font-size: 9pt; font-weight: 600;
    }}
    QPushButton#hdrBtn:hover {{ background: {t['surface']}; color: {t['fg']}; }}
    QPushButton#hdrBtn[close="true"]:hover {{ background: {t['danger']}; color: #ffffff; }}

    QPushButton#navBtn {{
        background: {t['surface']}; color: {t['fg']}; border: none; border-radius: 6px;
        padding: 2px 10px; font-size: 11pt; font-weight: 700;
    }}
    QPushButton#navBtn:hover {{ background: {t['accent']}; color: {t['accent_fg']}; }}

    QPushButton[kind] {{ border: 1px solid transparent; border-radius: 8px; font-size: 12pt; }}
    QPushButton[kind="num"] {{ background: {t['surface']}; color: {t['fg']}; }}
    QPushButton[kind="fn"]  {{ background: {t['border']}; color: {t['fg']}; }}
    QPushButton[kind="op"]  {{ background: {t['surface']}; color: {t['accent']}; font-weight: 700; }}
    QPushButton[kind="eq"]  {{ background: {t['accent']}; color: {t['accent_fg']}; font-weight: 700; }}
    QPushButton[kind]:hover {{ border: 1px solid {t['accent']}; }}
    QPushButton[kind]:pressed {{ background: {t['accent']}; color: {t['accent_fg']}; }}

    QPlainTextEdit {{
        background: transparent; color: {t['fg']}; border: none;
        selection-background-color: {t['accent']}; selection-color: {t['accent_fg']};
    }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t['border']}; border-radius: 4px; min-height: 24px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    """


def build_dialog_qss(t: dict) -> str:
    return f"""
    QDialog {{ background: {t['bg']}; }}
    QLabel {{ color: {t['fg']}; }}
    QLabel#muted {{ color: {t['muted']}; }}
    QCheckBox {{ color: {t['fg']}; spacing: 8px; }}
    QComboBox {{
        background: {t['surface']}; color: {t['fg']}; border: 1px solid {t['border']};
        border-radius: 6px; padding: 4px 8px; min-height: 22px;
    }}
    QComboBox QAbstractItemView {{
        background: {t['surface']}; color: {t['fg']}; border: 1px solid {t['border']};
        selection-background-color: {t['accent']}; selection-color: {t['accent_fg']};
    }}
    QSlider::groove:horizontal {{ height: 6px; background: {t['border']}; border-radius: 3px; }}
    QSlider::sub-page:horizontal {{ background: {t['accent']}; border-radius: 3px; }}
    QSlider::handle:horizontal {{ background: {t['fg']}; width: 16px; margin: -5px 0; border-radius: 8px; }}
    QPushButton {{
        background: {t['surface']}; color: {t['fg']}; border: 1px solid {t['border']};
        border-radius: 6px; padding: 6px 14px;
    }}
    QPushButton:hover {{ background: {t['accent']}; color: {t['accent_fg']}; }}
    """


# ----------------------------------------------------------------------------
# Uygulama ikonu (kodla çizilir, harici dosya gerekmez)
# ----------------------------------------------------------------------------
def make_app_pixmap(size: int = 64) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = float(size)
    grad = QLinearGradient(0, 0, s, s)
    grad.setColorAt(0.0, QColor("#5b9bff"))
    grad.setColorAt(1.0, QColor("#a86bff"))
    p.setBrush(QBrush(grad))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(s * 0.04, s * 0.04, s * 0.92, s * 0.92), s * 0.22, s * 0.22)
    p.setBrush(QColor(255, 255, 255, 235))
    gap = s * 0.12
    cell = (s - 2 * s * 0.2 - gap) / 2
    for r in range(2):
        for c in range(2):
            x = s * 0.2 + c * (cell + gap)
            y = s * 0.2 + r * (cell + gap)
            p.drawRoundedRect(QRectF(x, y, cell, cell), cell * 0.25, cell * 0.25)
    p.end()
    return pm


def make_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(make_app_pixmap(size))
    return icon


# ----------------------------------------------------------------------------
# Widget tabanı: çerçevesiz, sürüklenebilir, boyutlandırılabilir, temalı
# ----------------------------------------------------------------------------
EDGE_L, EDGE_R, EDGE_T, EDGE_B = 1, 2, 4, 8


class WidgetBase(QWidget):
    TYPE = ""
    TITLE = ""
    MIN_SIZE = (180, 140)
    DEFAULT_SIZE = (280, 240)
    RESIZE_MARGIN = 6
    CONTENT_MARGIN = 10
    RADIUS = 14

    changed = pyqtSignal()
    closeRequested = pyqtSignal(str)

    def __init__(self, wid: str, state: dict | None, theme: dict, opacity: float, on_top: bool):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)

        self.wid = wid
        self.state: dict = dict(state or {})
        self.theme = theme
        self._opacity = opacity
        self._mode: str | None = None
        self._edges = 0
        self._press_global = QPoint()
        self._start_geom = QRect()
        self._built = False

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setWindowTitle(self.TITLE)
        self.setMinimumSize(*self.MIN_SIZE)
        self.resize(*self.DEFAULT_SIZE)

        root = QVBoxLayout(self)
        m = self.CONTENT_MARGIN
        root.setContentsMargins(m, m, m, m)
        root.setSpacing(6)

        self._header = QHBoxLayout()
        self._header.setSpacing(2)
        self.title_label = QLabel(self.TITLE)
        self.title_label.setObjectName("title")
        self._header.addWidget(self.title_label)
        self._header.addStretch(1)
        root.addLayout(self._header)

        self.body = QVBoxLayout()
        self.body.setSpacing(6)
        root.addLayout(self.body, 1)

        self.build_content(self.body)

        close_btn = QPushButton("✕")
        close_btn.setObjectName("hdrBtn")
        close_btn.setProperty("close", True)
        close_btn.setToolTip("Widget'ı kapat")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close_btn.clicked.connect(self._request_close)
        self._header.addWidget(close_btn)

        self.apply_theme(theme, opacity)
        self._built = True
        self.on_resize()

    # ---- alt sınıfların kullanacağı kancalar ----
    def build_content(self, layout: QVBoxLayout) -> None:
        pass

    def on_theme(self) -> None:
        pass

    def on_resize(self) -> None:
        pass

    def confirm_close(self) -> bool:
        return True

    def get_state(self) -> dict:
        return dict(self.state)

    def add_header_button(self, text: str, tooltip: str, callback) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("hdrBtn")
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn.clicked.connect(lambda _checked=False: callback())
        self._header.addWidget(btn)
        return btn

    # ---- tema / şeffaflık / katman ----
    def apply_theme(self, theme: dict, opacity: float) -> None:
        self.theme = theme
        self._opacity = opacity
        self.setStyleSheet(build_qss(theme))
        self.on_theme()
        self.update()

    def set_always_on_top(self, on_top: bool) -> None:
        geo = self.geometry()
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on_top)
        self.setGeometry(geo)
        if was_visible:
            self.show()

    def to_config(self) -> dict:
        g = self.geometry()
        return {
            "id": self.wid,
            "type": self.TYPE,
            "x": g.x(),
            "y": g.y(),
            "width": g.width(),
            "height": g.height(),
            "state": self.get_state(),
        }

    def _request_close(self) -> None:
        if self.confirm_close():
            self.closeRequested.emit(self.wid)

    # ---- çizim ----
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = QColor(self.theme["bg"])
        bg.setAlphaF(self._opacity)
        border = QColor(self.theme["border"])
        border.setAlphaF(min(1.0, self._opacity + 0.25))
        p.setBrush(bg)
        p.setPen(QPen(border, 1.0))
        p.drawRoundedRect(rect, self.RADIUS, self.RADIUS)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._built:
            self.on_resize()

    # ---- fare: sürükleme ve kenar boyutlandırma ----
    def _edges_at(self, pos: QPoint) -> int:
        m = self.RESIZE_MARGIN
        edges = 0
        if pos.x() < m:
            edges |= EDGE_L
        elif pos.x() >= self.width() - m:
            edges |= EDGE_R
        if pos.y() < m:
            edges |= EDGE_T
        elif pos.y() >= self.height() - m:
            edges |= EDGE_B
        return edges

    def _update_cursor(self, edges: int) -> None:
        if edges in (EDGE_L | EDGE_T, EDGE_R | EDGE_B):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edges in (EDGE_R | EDGE_T, EDGE_L | EDGE_B):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif edges in (EDGE_L, EDGE_R):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edges in (EDGE_T, EDGE_B):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.unsetCursor()

    @staticmethod
    def _bounds_at(point: QPoint) -> QRect:
        screen = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        self._press_global = event.globalPosition().toPoint()
        self._start_geom = self.geometry()
        self._edges = self._edges_at(event.position().toPoint())
        self._mode = "resize" if self._edges else "move"
        event.accept()

    def mouseMoveEvent(self, event) -> None:
        gp = event.globalPosition().toPoint()
        if self._mode == "move":
            self._do_move(gp)
        elif self._mode == "resize":
            self._do_resize(gp)
        else:
            self._update_cursor(self._edges_at(event.position().toPoint()))
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if self._mode is not None:
            self._mode = None
            self.changed.emit()
        self._update_cursor(self._edges_at(event.position().toPoint()))
        event.accept()

    def leaveEvent(self, event) -> None:
        if self._mode is None:
            self.unsetCursor()
        super().leaveEvent(event)

    def _do_move(self, global_pos: QPoint) -> None:
        delta = global_pos - self._press_global
        top_left = self._start_geom.topLeft() + delta
        b = self._bounds_at(global_pos)
        w, h = self.width(), self.height()
        x = b.left() if w >= b.width() else max(b.left(), min(top_left.x(), b.right() - w + 1))
        y = b.top() if h >= b.height() else max(b.top(), min(top_left.y(), b.bottom() - h + 1))
        self.move(x, y)

    def _do_resize(self, global_pos: QPoint) -> None:
        delta = global_pos - self._press_global
        dx, dy = delta.x(), delta.y()
        g = QRect(self._start_geom)
        e = self._edges
        b = self._bounds_at(self._start_geom.center())
        min_w, min_h = self.MIN_SIZE

        if e & EDGE_L:
            g.setLeft(max(b.left(), g.left() + dx))
        if e & EDGE_R:
            g.setRight(min(b.right(), g.right() + dx))
        if e & EDGE_T:
            g.setTop(max(b.top(), g.top() + dy))
        if e & EDGE_B:
            g.setBottom(min(b.bottom(), g.bottom() + dy))

        if g.width() < min_w:
            if e & EDGE_L:
                g.setLeft(g.right() - min_w + 1)
            else:
                g.setWidth(min_w)
        if g.height() < min_h:
            if e & EDGE_T:
                g.setTop(g.bottom() - min_h + 1)
            else:
                g.setHeight(min_h)
        self.setGeometry(g)


# ----------------------------------------------------------------------------
# 1) Saat widget'ı
# ----------------------------------------------------------------------------
class AnalogFace(QWidget):
    def __init__(self, theme: dict):
        super().__init__()
        self.theme = theme
        self.now = datetime.now()
        self.setMinimumSize(80, 80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_time(self, dt: datetime) -> None:
        self.now = dt
        self.update()

    def paintEvent(self, event) -> None:
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(side / 200.0, side / 200.0)

        face = QColor(t["surface"])
        face.setAlpha(170)
        p.setBrush(face)
        p.setPen(QPen(QColor(t["border"]), 2))
        p.drawEllipse(QPointF(0, 0), 96, 96)

        for i in range(60):
            major = i % 5 == 0
            p.save()
            p.rotate(i * 6)
            p.setPen(QPen(QColor(t["fg"] if major else t["muted"]), 3 if major else 1.2,
                          Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0, -88), QPointF(0, -88 + (10 if major else 4)))
            p.restore()

        now = self.now
        hour_angle = (now.hour % 12 + now.minute / 60.0) * 30
        min_angle = (now.minute + now.second / 60.0) * 6
        sec_angle = now.second * 6

        def hand(angle: float, length: float, width: float, color: str, tail: float = 8) -> None:
            p.save()
            p.rotate(angle)
            p.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0, tail), QPointF(0, -length))
            p.restore()

        hand(hour_angle, 50, 6, t["fg"])
        hand(min_angle, 72, 4, t["fg"])
        hand(sec_angle, 82, 2, t["accent"], tail=14)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t["accent"]))
        p.drawEllipse(QPointF(0, 0), 5, 5)


class ClockWidget(WidgetBase):
    TYPE = "clock"
    TITLE = "Saat"
    MIN_SIZE = (180, 150)
    DEFAULT_SIZE = (280, 230)

    def build_content(self, layout: QVBoxLayout) -> None:
        mode = self.state.get("mode")
        self.mode = mode if mode in ("digital", "analog") else "digital"

        self.time_label = QLabel("00:00:00")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.face = AnalogFace(self.theme)
        self.day_label = QLabel("")
        self.day_label.setObjectName("accent")
        self.day_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.date_label = QLabel("")
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.time_label, 1)
        layout.addWidget(self.face, 1)
        layout.addWidget(self.day_label)
        layout.addWidget(self.date_label)

        self.add_header_button("⇄", "Dijital / Analog görünüm", self.toggle_mode)
        self._apply_mode()

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._tick()

    def _apply_mode(self) -> None:
        self.time_label.setVisible(self.mode == "digital")
        self.face.setVisible(self.mode == "analog")

    def toggle_mode(self) -> None:
        self.mode = "analog" if self.mode == "digital" else "digital"
        self.state["mode"] = self.mode
        self._apply_mode()
        self._tick()
        self.on_resize()
        self.changed.emit()

    def _tick(self) -> None:
        now = datetime.now()
        if self.mode == "digital":
            self.time_label.setText(now.strftime("%H:%M:%S"))
        else:
            self.face.set_time(now)
        self.day_label.setText(DAYS_TR[now.weekday()])
        self.date_label.setText(f"{now.day} {MONTHS_TR[now.month - 1]} {now.year}")

    def on_theme(self) -> None:
        self.face.theme = self.theme
        self.face.update()

    def on_resize(self) -> None:
        w = max(1, self.width() - 2 * self.CONTENT_MARGIN)
        h = max(1, self.height() - 2 * self.CONTENT_MARGIN)
        big = max(18, min(int(w / 5.0), int(h * 0.38)))
        f = QFont(self.time_label.font())
        f.setPixelSize(big)
        f.setBold(True)
        self.time_label.setFont(f)
        small = max(11, min(int(w / 12), int(h / 9)))
        f2 = QFont(self.day_label.font())
        f2.setPixelSize(small + 2)
        f2.setBold(True)
        self.day_label.setFont(f2)
        f3 = QFont(self.date_label.font())
        f3.setPixelSize(small)
        self.date_label.setFont(f3)


# ----------------------------------------------------------------------------
# 2) Takvim widget'ı
# ----------------------------------------------------------------------------
class MonthGrid(QWidget):
    daySelected = pyqtSignal(object)
    monthStep = pyqtSignal(int)

    def __init__(self, theme: dict, year: int, month: int, selected: date):
        super().__init__()
        self.theme = theme
        self.year = year
        self.month = month
        self.selected = selected
        self.cells: list[date] = []
        self.setMinimumSize(140, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.set_month(year, month)

    def set_month(self, year: int, month: int) -> None:
        self.year, self.month = year, month
        first = date(year, month, 1)
        start = first - timedelta(days=first.weekday())
        self.cells = [start + timedelta(days=i) for i in range(42)]
        self.update()

    def paintEvent(self, event) -> None:
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cw = self.width() / 7.0
        ch = self.height() / 7.0
        font = QFont(p.font())
        font.setPixelSize(int(max(9, min(cw, ch) * 0.42)))
        p.setFont(font)
        center = Qt.AlignmentFlag.AlignCenter

        p.setPen(QColor(t["muted"]))
        for i, name in enumerate(DAYS_SHORT_TR):
            p.drawText(QRectF(i * cw, 0, cw, ch), center, name)

        today = date.today()
        dia = min(cw, ch) * 0.86
        for idx, d in enumerate(self.cells):
            row, col = idx // 7 + 1, idx % 7
            cell = QRectF(col * cw, row * ch, cw, ch)
            circle = QRectF(0, 0, dia, dia)
            circle.moveCenter(cell.center())
            in_month = d.month == self.month

            bold_font = QFont(font)
            if d == self.selected:
                p.setBrush(QColor(t["accent"]))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(circle)
                text_color = QColor(t["accent_fg"])
                bold_font.setBold(True)
            else:
                if d == today:
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(QColor(t["accent"]), 1.6))
                    p.drawEllipse(circle)
                    bold_font.setBold(True)
                if in_month:
                    text_color = QColor(t["accent"] if col == 6 else t["fg"])
                else:
                    text_color = QColor(t["muted"])
                    text_color.setAlpha(120)
            p.setFont(bold_font)
            p.setPen(text_color)
            p.drawText(cell, center, str(d.day))

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        pos = event.position()
        col = int(pos.x() // (self.width() / 7.0))
        row = int(pos.y() // (self.height() / 7.0))
        if 1 <= row <= 6 and 0 <= col <= 6:
            self.daySelected.emit(self.cells[(row - 1) * 7 + col])
        event.accept()

    def wheelEvent(self, event) -> None:
        dy = event.angleDelta().y()
        if dy:
            self.monthStep.emit(-1 if dy > 0 else 1)
        event.accept()


class CalendarWidget(WidgetBase):
    TYPE = "calendar"
    TITLE = "Takvim"
    MIN_SIZE = (220, 240)
    DEFAULT_SIZE = (290, 320)

    def build_content(self, layout: QVBoxLayout) -> None:
        today = date.today()
        try:
            self.selected = date.fromisoformat(str(self.state.get("selected", "")))
        except ValueError:
            self.selected = today
        try:
            y, m = str(self.state.get("view", "")).split("-")
            self.view_year, self.view_month = int(y), int(m)
            date(self.view_year, self.view_month, 1)
        except (ValueError, TypeError):
            self.view_year, self.view_month = self.selected.year, self.selected.month

        nav = QHBoxLayout()
        self.prev_btn = QPushButton("‹")
        self.next_btn = QPushButton("›")
        for b in (self.prev_btn, self.next_btn):
            b.setObjectName("navBtn")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.prev_btn.clicked.connect(lambda: self.step_month(-1))
        self.next_btn.clicked.connect(lambda: self.step_month(1))
        self.month_label = QLabel("")
        self.month_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont(self.month_label.font())
        f.setBold(True)
        f.setPointSize(11)
        self.month_label.setFont(f)
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.month_label, 1)
        nav.addWidget(self.next_btn)
        layout.addLayout(nav)

        self.grid = MonthGrid(self.theme, self.view_year, self.view_month, self.selected)
        self.grid.daySelected.connect(self.select_day)
        self.grid.monthStep.connect(self.step_month)
        layout.addWidget(self.grid, 1)

        self.info_label = QLabel("")
        self.info_label.setObjectName("muted")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.info_label)

        self.add_header_button("Bugün", "Bugüne git", self.go_today)

        self._refresh_labels()
        self._timer = QTimer(self)
        self._timer.setInterval(60000)
        self._timer.timeout.connect(self.grid.update)
        self._timer.start()

    def _refresh_labels(self) -> None:
        self.month_label.setText(f"{MONTHS_TR[self.view_month - 1]} {self.view_year}")
        s = self.selected
        self.info_label.setText(f"Seçili: {s.day} {MONTHS_TR[s.month - 1]} {s.year}, {DAYS_TR[s.weekday()]}")
        self.state["selected"] = s.isoformat()
        self.state["view"] = f"{self.view_year:04d}-{self.view_month:02d}"

    def step_month(self, step: int) -> None:
        y, m = self.view_year, self.view_month + step
        if m < 1:
            y, m = y - 1, 12
        elif m > 12:
            y, m = y + 1, 1
        if not 1 <= y <= 9998:
            return
        self.view_year, self.view_month = y, m
        self.grid.set_month(y, m)
        self._refresh_labels()
        self.changed.emit()

    def select_day(self, d: date) -> None:
        self.selected = d
        self.grid.selected = d
        if (d.year, d.month) != (self.view_year, self.view_month):
            self.view_year, self.view_month = d.year, d.month
            self.grid.set_month(d.year, d.month)
        self.grid.update()
        self._refresh_labels()
        self.changed.emit()

    def go_today(self) -> None:
        self.select_day(date.today())

    def on_theme(self) -> None:
        self.grid.theme = self.theme
        self.grid.update()


# ----------------------------------------------------------------------------
# 3) Notlar widget'ı
# ----------------------------------------------------------------------------
class NotesWidget(WidgetBase):
    TYPE = "notes"
    TITLE = "Notlar"
    MIN_SIZE = (200, 140)
    DEFAULT_SIZE = (300, 260)

    def build_content(self, layout: QVBoxLayout) -> None:
        try:
            self.font_px = max(10, min(32, int(self.state.get("font_px", 14))))
        except (TypeError, ValueError):
            self.font_px = 14

        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("Notunuzu buraya yazın…")
        self.editor.setPlainText(str(self.state.get("text", "")))
        self.editor.setFrameShape(QPlainTextEdit.Shape.NoFrame)
        self._apply_font()
        layout.addWidget(self.editor, 1)

        self.status = QLabel("Hazır")
        self.status.setObjectName("muted")
        layout.addWidget(self.status)

        self.add_header_button("A−", "Yazıyı küçült", lambda: self._change_font(-1))
        self.add_header_button("A+", "Yazıyı büyüt", lambda: self._change_font(1))

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(700)
        self._save_timer.timeout.connect(self._autosave)
        self.editor.textChanged.connect(self._on_text_changed)

    def _apply_font(self) -> None:
        f = QFont(self.editor.font())
        f.setPixelSize(self.font_px)
        self.editor.setFont(f)

    def _change_font(self, step: int) -> None:
        self.font_px = max(10, min(32, self.font_px + step * 2))
        self.state["font_px"] = self.font_px
        self._apply_font()
        self.changed.emit()

    def _on_text_changed(self) -> None:
        self.status.setText("Düzenleniyor…")
        self._save_timer.start()

    def _autosave(self) -> None:
        self.state["text"] = self.editor.toPlainText()
        self.status.setText(f"Otomatik kaydedildi • {datetime.now():%H:%M:%S}")
        self.changed.emit()

    def get_state(self) -> dict:
        self.state["text"] = self.editor.toPlainText()
        self.state["font_px"] = self.font_px
        return dict(self.state)

    def confirm_close(self) -> bool:
        if not self.editor.toPlainText().strip():
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Notları sil")
        box.setText("Bu not widget'ı kapatılırsa içindeki not silinir.\nDevam edilsin mi?")
        yes = box.addButton("Sil ve kapat", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Vazgeç", QMessageBox.ButtonRole.RejectRole)
        box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        box.exec()
        return box.clickedButton() is yes


# ----------------------------------------------------------------------------
# 4) Hesap makinesi widget'ı
# ----------------------------------------------------------------------------
def fmt_decimal(d: Decimal) -> str:
    if d == 0:
        return "0"
    if abs(d) >= Decimal("1e15") or abs(d) < Decimal("1e-12"):
        return f"{float(d):.8g}"
    d = round(d, 12)
    if d == 0:
        return "0"
    return format(d.normalize(), "f")


class CalculatorWidget(WidgetBase):
    TYPE = "calculator"
    TITLE = "Hesap Makinesi"
    MIN_SIZE = (210, 290)
    DEFAULT_SIZE = (250, 360)

    def build_content(self, layout: QVBoxLayout) -> None:
        self.cur = "0"
        self.acc: Decimal | None = None
        self.op: str | None = None
        self.fresh = True
        self.error = False

        self.expr_label = QLabel("")
        self.expr_label.setObjectName("muted")
        self.expr_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.display = QLabel("0")
        self.display.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.display.setMinimumHeight(40)
        self.display.setMaximumHeight(64)
        self.display.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.expr_label)
        layout.addWidget(self.display, 1)

        rows = [
            [("C", "fn", self.clear), ("⌫", "fn", self.backspace), ("%", "fn", self.percent),
             ("÷", "op", lambda: self.operator("÷"))],
            [("7", "num", lambda: self.digit("7")), ("8", "num", lambda: self.digit("8")),
             ("9", "num", lambda: self.digit("9")), ("×", "op", lambda: self.operator("×"))],
            [("4", "num", lambda: self.digit("4")), ("5", "num", lambda: self.digit("5")),
             ("6", "num", lambda: self.digit("6")), ("−", "op", lambda: self.operator("−"))],
            [("1", "num", lambda: self.digit("1")), ("2", "num", lambda: self.digit("2")),
             ("3", "num", lambda: self.digit("3")), ("+", "op", lambda: self.operator("+"))],
            [("±", "fn", self.negate), ("0", "num", lambda: self.digit("0")),
             (",", "num", self.dot), ("=", "eq", self.equals)],
        ]
        grid = QGridLayout()
        grid.setSpacing(5)
        for r, row in enumerate(rows):
            for c, (text, kind, handler) in enumerate(row):
                btn = QPushButton(text)
                btn.setProperty("kind", kind)
                btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setMinimumHeight(26)
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
                btn.clicked.connect(lambda _checked=False, h=handler: h())
                grid.addWidget(btn, r, c)
        for r in range(5):
            grid.setRowStretch(r, 1)
        for c in range(4):
            grid.setColumnStretch(c, 1)
        layout.addLayout(grid, 5)
        self._update_display()

    # ---- hesaplama mantığı ----
    def _dec(self) -> Decimal:
        try:
            return Decimal(self.cur)
        except InvalidOperation:
            return Decimal(0)

    def _guard(self) -> None:
        if self.error:
            self.clear()

    def _set_error(self, message: str) -> None:
        self.error = True
        self.cur = message
        self.acc = None
        self.op = None
        self.fresh = True
        self.expr_label.setText("")
        self._update_display()

    def digit(self, d: str) -> None:
        self._guard()
        if self.fresh:
            self.cur = d
            self.fresh = False
        elif self.cur == "0":
            self.cur = d
        elif self.cur == "-0":
            self.cur = "-" + d
        elif len(self.cur.replace("-", "").replace(".", "")) < 15:
            self.cur += d
        self._update_display()

    def dot(self) -> None:
        self._guard()
        if self.fresh:
            self.cur = "0."
            self.fresh = False
        elif "." not in self.cur:
            self.cur += "."
        self._update_display()

    def negate(self) -> None:
        self._guard()
        if self.cur in ("0", "0."):
            return
        self.cur = self.cur[1:] if self.cur.startswith("-") else "-" + self.cur
        self._update_display()

    def backspace(self) -> None:
        self._guard()
        if self.fresh:
            return
        self.cur = self.cur[:-1]
        if self.cur in ("", "-", "-0"):
            self.cur = "0"
            self.fresh = True
        self._update_display()

    def clear(self) -> None:
        self.cur = "0"
        self.acc = None
        self.op = None
        self.fresh = True
        self.error = False
        self.expr_label.setText("")
        self._update_display()

    def percent(self) -> None:
        self._guard()
        value = self._dec()
        if self.acc is not None and self.op in ("+", "−"):
            value = self.acc * value / Decimal(100)
        else:
            value = value / Decimal(100)
        self.cur = fmt_decimal(value)
        self.fresh = True
        self._update_display()

    @staticmethod
    def _apply(a: Decimal, op: str, b: Decimal) -> Decimal:
        if op == "+":
            return a + b
        if op == "−":
            return a - b
        if op == "×":
            return a * b
        if b == 0:
            raise DivisionByZero()
        return a / b

    def operator(self, op: str) -> None:
        self._guard()
        try:
            if self.op is not None and not self.fresh and self.acc is not None:
                self.acc = self._apply(self.acc, self.op, self._dec())
                self.cur = fmt_decimal(self.acc)
            else:
                self.acc = self._dec()
        except (DivisionByZero, InvalidOperation):
            self._set_error("Sıfıra bölünemez")
            return
        self.op = op
        self.fresh = True
        self.expr_label.setText(f"{fmt_decimal(self.acc).replace('.', ',')} {op}")
        self._update_display()

    def equals(self) -> None:
        self._guard()
        if self.op is None or self.acc is None:
            return
        b = self._dec()
        try:
            result = self._apply(self.acc, self.op, b)
        except (DivisionByZero, InvalidOperation):
            self._set_error("Sıfıra bölünemez")
            return
        left = fmt_decimal(self.acc).replace(".", ",")
        self.expr_label.setText(f"{left} {self.op} {fmt_decimal(b).replace('.', ',')} =")
        self.cur = fmt_decimal(result)
        self.acc = None
        self.op = None
        self.fresh = True
        self._update_display()

    # ---- gösterge ----
    def _update_display(self) -> None:
        self.display.setText(self.cur.replace(".", ","))
        self._fit_display()

    def _fit_display(self) -> None:
        text = self.display.text()
        avail = max(40, self.display.width() - 8)
        size = max(14, min(40, self.display.height() - 6))
        font = QFont(self.display.font())
        font.setBold(True)
        while size > 14:
            font.setPixelSize(size)
            if QFontMetrics(font).horizontalAdvance(text) <= avail:
                break
            size -= 2
        font.setPixelSize(size)
        self.display.setFont(font)

    def on_resize(self) -> None:
        self._fit_display()

    # ---- klavye desteği ----
    def keyPressEvent(self, event) -> None:
        key = event.key()
        txt = event.text()
        if txt and txt in tuple("0123456789"):
            self.digit(txt)
        elif txt in (".", ","):
            self.dot()
        elif txt == "+":
            self.operator("+")
        elif txt == "-":
            self.operator("−")
        elif txt == "*":
            self.operator("×")
        elif txt == "/":
            self.operator("÷")
        elif txt == "%":
            self.percent()
        elif txt == "=" or key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.equals()
        elif key == Qt.Key.Key_Backspace:
            self.backspace()
        elif key in (Qt.Key.Key_Escape, Qt.Key.Key_Delete):
            self.clear()
        else:
            super().keyPressEvent(event)

    def get_state(self) -> dict:
        return {}


# ----------------------------------------------------------------------------
# Widget kayıt defteri (yeni widget eklemek için yalnızca buraya eklemek yeterli)
# ----------------------------------------------------------------------------
WIDGET_TYPES: dict[str, type[WidgetBase]] = {
    ClockWidget.TYPE: ClockWidget,
    CalendarWidget.TYPE: CalendarWidget,
    NotesWidget.TYPE: NotesWidget,
    CalculatorWidget.TYPE: CalculatorWidget,
}


# ----------------------------------------------------------------------------
# Yapılandırma (config.json)
# ----------------------------------------------------------------------------
DEFAULT_CONFIG = {
    "version": 1,
    "theme": DEFAULT_THEME,
    "opacity": 0.92,
    "always_on_top": True,
    "widgets": [
        {"id": "clock-1", "type": "clock", "state": {}},
        {"id": "calendar-1", "type": "calendar", "state": {}},
        {"id": "notes-1", "type": "notes", "state": {}},
        {"id": "calculator-1", "type": "calculator", "state": {}},
    ],
}


class Config:
    def __init__(self) -> None:
        self.dir = config_dir()
        self.path = os.path.join(self.dir, "config.json")
        self.data = self._load()

    def _load(self) -> dict:
        existed = False
        raw = None
        try:
            os.makedirs(self.dir, exist_ok=True)
        except OSError as exc:
            log_error(f"Yapılandırma klasörü oluşturulamadı: {exc}")
        if os.path.isfile(self.path):
            existed = True
            try:
                with open(self.path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
            except (OSError, ValueError) as exc:
                log_error(f"config.json okunamadı, varsayılanlar kullanılıyor: {exc}")
                try:
                    os.replace(self.path, self.path + ".bak")
                except OSError:
                    pass
                raw = None
        data = self._sanitize(raw)
        if not existed or raw is None:
            self.data = data
            self.save()
        return data

    @staticmethod
    def _sanitize(raw) -> dict:
        data = copy.deepcopy(DEFAULT_CONFIG)
        if not isinstance(raw, dict):
            return data
        if raw.get("theme") in THEMES:
            data["theme"] = raw["theme"]
        try:
            data["opacity"] = max(0.2, min(1.0, float(raw.get("opacity", data["opacity"]))))
        except (TypeError, ValueError):
            pass
        if isinstance(raw.get("always_on_top"), bool):
            data["always_on_top"] = raw["always_on_top"]

        items = raw.get("widgets")
        if isinstance(items, list):
            valid, seen = [], set()
            for item in items:
                if not isinstance(item, dict) or item.get("type") not in WIDGET_TYPES:
                    continue
                wtype = item["type"]
                wid = item.get("id")
                if not isinstance(wid, str) or not wid or wid in seen:
                    n = 1
                    while f"{wtype}-{n}" in seen:
                        n += 1
                    wid = f"{wtype}-{n}"
                seen.add(wid)
                entry = {"id": wid, "type": wtype,
                         "state": item["state"] if isinstance(item.get("state"), dict) else {}}
                for key in ("x", "y", "width", "height"):
                    val = item.get(key)
                    if isinstance(val, int) and not isinstance(val, bool):
                        entry[key] = val
                valid.append(entry)
            data["widgets"] = valid
        return data

    def save(self) -> None:
        tmp = self.path + ".tmp"
        try:
            os.makedirs(self.dir, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError as exc:
            log_error(f"config.json kaydedilemedi: {exc}")


# ----------------------------------------------------------------------------
# Widget yöneticisi: ekleme / çıkarma / tema / şeffaflık / katman / kayıt
# ----------------------------------------------------------------------------
class WidgetManager(QObject):
    def __init__(self, cfg: Config):
        super().__init__()
        self.cfg = cfg
        self.widgets: dict[str, WidgetBase] = {}
        self.visible = True
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(500)
        self._save_timer.timeout.connect(self.save_now)

    # ---- özellikler ----
    @property
    def theme_name(self) -> str:
        return self.cfg.data["theme"]

    @property
    def theme(self) -> dict:
        return THEMES[self.cfg.data["theme"]]

    @property
    def opacity(self) -> float:
        return float(self.cfg.data["opacity"])

    @property
    def always_on_top(self) -> bool:
        return bool(self.cfg.data["always_on_top"])

    # ---- oluşturma / silme ----
    def restore(self) -> None:
        for entry in self.cfg.data["widgets"]:
            geom = None
            if all(k in entry for k in ("x", "y", "width", "height")):
                geom = QRect(entry["x"], entry["y"], entry["width"], entry["height"])
            self._create(entry["type"], entry["id"], entry.get("state"), geom)

    def _create(self, wtype: str, wid: str, state: dict | None, geom: QRect | None) -> WidgetBase:
        cls = WIDGET_TYPES[wtype]
        w = cls(wid, state, self.theme, self.opacity, self.always_on_top)
        w.changed.connect(self.schedule_save)
        w.closeRequested.connect(self.remove_widget)
        if geom is not None:
            w.resize(max(geom.width(), cls.MIN_SIZE[0]), max(geom.height(), cls.MIN_SIZE[1]))
            w.move(geom.x(), geom.y())
            self._ensure_on_screen(w)
        else:
            self._auto_position(w)
        self.widgets[wid] = w
        if self.visible:
            w.show()
        return w

    def add_widget(self, wtype: str) -> None:
        if wtype not in WIDGET_TYPES:
            return
        n = 1
        while f"{wtype}-{n}" in self.widgets:
            n += 1
        self.visible = True
        for existing in self.widgets.values():
            existing.show()
        w = self._create(wtype, f"{wtype}-{n}", {}, None)
        w.raise_()
        self.schedule_save()

    def remove_widget(self, wid: str) -> None:
        w = self.widgets.pop(wid, None)
        if w is not None:
            w.close()
        self.schedule_save()

    def display_name(self, wid: str) -> str:
        w = self.widgets[wid]
        same = [k for k, v in self.widgets.items() if v.TYPE == w.TYPE]
        return w.TITLE if len(same) == 1 else f"{w.TITLE} ({same.index(wid) + 1})"

    # ---- konumlandırma ----
    @staticmethod
    def _ensure_on_screen(w: QWidget) -> None:
        g = w.geometry()
        screen = QGuiApplication.screenAt(g.center()) or QGuiApplication.primaryScreen()
        b = screen.availableGeometry()
        width = min(g.width(), b.width())
        height = min(g.height(), b.height())
        x = max(b.left(), min(g.x(), b.right() - width + 1))
        y = max(b.top(), min(g.y(), b.bottom() - height + 1))
        w.setGeometry(x, y, width, height)

    def _auto_position(self, w: WidgetBase) -> None:
        b = QGuiApplication.primaryScreen().availableGeometry()
        width, height = w.width(), w.height()
        taken = [o.geometry() for o in self.widgets.values()]
        margin, step = 24, 20
        x = b.right() - width - margin
        while x >= b.left() + margin:
            y = b.top() + margin
            while y + height <= b.bottom() - margin + 1:
                if not any(QRect(x, y, width, height).intersects(t) for t in taken):
                    w.move(x, y)
                    return
                y += step
            x -= step
        offset = 28 * (len(self.widgets) % 8)
        w.move(b.left() + margin + offset, b.top() + margin + offset)
        self._ensure_on_screen(w)

    # ---- ayarlar ----
    def set_theme(self, name: str) -> None:
        if name not in THEMES:
            return
        self.cfg.data["theme"] = name
        for w in self.widgets.values():
            w.apply_theme(self.theme, self.opacity)
        self.schedule_save()

    def set_opacity(self, value: float) -> None:
        self.cfg.data["opacity"] = max(0.2, min(1.0, float(value)))
        for w in self.widgets.values():
            w.apply_theme(self.theme, self.opacity)
        self.schedule_save()

    def set_always_on_top(self, on_top: bool) -> None:
        self.cfg.data["always_on_top"] = bool(on_top)
        for w in self.widgets.values():
            w.set_always_on_top(bool(on_top))
        self.schedule_save()

    def toggle_visible(self) -> None:
        self.visible = not self.visible
        for w in self.widgets.values():
            w.setVisible(self.visible)

    def raise_all(self) -> None:
        self.visible = True
        for w in self.widgets.values():
            w.show()
            w.raise_()

    # ---- kayıt ----
    def schedule_save(self) -> None:
        self._save_timer.start()

    def save_now(self) -> None:
        self.cfg.data["widgets"] = [w.to_config() for w in self.widgets.values()]
        self.cfg.save()


# ----------------------------------------------------------------------------
# Ayarlar penceresi
# ----------------------------------------------------------------------------
class SettingsDialog(QDialog):
    def __init__(self, manager: WidgetManager):
        flags = (Qt.WindowType.Tool | Qt.WindowType.WindowTitleHint |
                 Qt.WindowType.WindowCloseButtonHint | Qt.WindowType.WindowStaysOnTopHint)
        super().__init__(None, flags)
        self.manager = manager
        self.setWindowTitle(f"{APP_TITLE} - Ayarlar")
        self.setMinimumWidth(340)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        lay.addWidget(QLabel("Tema"))
        self.theme_box = QComboBox()
        self.theme_box.addItems(list(THEMES.keys()))
        self.theme_box.setCurrentText(manager.theme_name)
        self.theme_box.currentTextChanged.connect(self._on_theme)
        lay.addWidget(self.theme_box)

        self.opacity_label = QLabel("")
        lay.addWidget(self.opacity_label)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(20, 100)
        self.slider.setValue(int(round(manager.opacity * 100)))
        self.slider.valueChanged.connect(self._on_opacity)
        lay.addWidget(self.slider)
        self._on_opacity(self.slider.value(), apply=False)

        self.top_check = QCheckBox("Widget'lar her zaman üstte dursun")
        self.top_check.setChecked(manager.always_on_top)
        self.top_check.toggled.connect(manager.set_always_on_top)
        lay.addWidget(self.top_check)

        self.auto_check = QCheckBox("Windows ile birlikte başlat")
        self.auto_check.setChecked(is_autostart())
        self.auto_check.toggled.connect(self._on_autostart)
        lay.addWidget(self.auto_check)

        folder_btn = QPushButton("Yapılandırma klasörünü aç")
        folder_btn.clicked.connect(self._open_folder)
        lay.addWidget(folder_btn)

        close_btn = QPushButton("Kapat")
        close_btn.clicked.connect(self.close)
        lay.addWidget(close_btn)

        self.setStyleSheet(build_dialog_qss(manager.theme))

    def _on_theme(self, name: str) -> None:
        self.manager.set_theme(name)
        self.setStyleSheet(build_dialog_qss(self.manager.theme))

    def _on_opacity(self, value: int, apply: bool = True) -> None:
        self.opacity_label.setText(f"Şeffaflık (opaklık): %{value}")
        if apply:
            self.manager.set_opacity(value / 100.0)

    def _on_autostart(self, enabled: bool) -> None:
        if not set_autostart(enabled):
            self.auto_check.blockSignals(True)
            self.auto_check.setChecked(is_autostart())
            self.auto_check.blockSignals(False)

    def _open_folder(self) -> None:
        try:
            os.makedirs(config_dir(), exist_ok=True)
            os.startfile(config_dir())  # type: ignore[attr-defined]
        except (AttributeError, OSError) as exc:
            log_error(f"Klasör açılamadı: {exc}")


# ----------------------------------------------------------------------------
# Sistem tepsisi
# ----------------------------------------------------------------------------
class TrayController(QObject):
    def __init__(self, app: QApplication, manager: WidgetManager, icon: QIcon):
        super().__init__()
        self.app = app
        self.manager = manager
        self._dialog: SettingsDialog | None = None

        self.tray = QSystemTrayIcon(icon)
        self.tray.setToolTip(APP_TITLE)
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self._rebuild_menu)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_activated)
        self._rebuild_menu()
        self.tray.show()

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.manager.raise_all()

    def _rebuild_menu(self) -> None:
        m = self.manager
        menu = self.menu
        menu.clear()

        add_menu = menu.addMenu("Widget Ekle")
        for wtype, cls in WIDGET_TYPES.items():
            act = add_menu.addAction(cls.TITLE)
            act.triggered.connect(lambda _checked=False, t=wtype: m.add_widget(t))

        remove_menu = menu.addMenu("Widget Kaldır")
        if m.widgets:
            for wid in list(m.widgets.keys()):
                act = remove_menu.addAction(m.display_name(wid))
                act.triggered.connect(lambda _checked=False, i=wid: self._remove(i))
        else:
            remove_menu.setEnabled(False)

        toggle = menu.addAction("Widget'ları Gizle" if m.visible else "Widget'ları Göster")
        toggle.triggered.connect(lambda _checked=False: m.toggle_visible())
        menu.addSeparator()

        theme_menu = menu.addMenu("Tema")
        group = QActionGroup(theme_menu)
        group.setExclusive(True)
        for name in THEMES:
            act = theme_menu.addAction(name)
            act.setCheckable(True)
            act.setChecked(name == m.theme_name)
            group.addAction(act)
            act.triggered.connect(lambda _checked=False, n=name: m.set_theme(n))

        opacity_menu = menu.addMenu("Şeffaflık")
        ogroup = QActionGroup(opacity_menu)
        ogroup.setExclusive(True)
        current = int(round(m.opacity * 100))
        levels = list(range(30, 101, 10))
        nearest = min(levels, key=lambda v: abs(v - current))
        for level in levels:
            act = opacity_menu.addAction(f"%{level}")
            act.setCheckable(True)
            act.setChecked(level == nearest)
            ogroup.addAction(act)
            act.triggered.connect(lambda _checked=False, v=level: m.set_opacity(v / 100.0))

        top = menu.addAction("Her Zaman Üstte")
        top.setCheckable(True)
        top.setChecked(m.always_on_top)
        top.triggered.connect(lambda checked=False: m.set_always_on_top(checked))

        menu.addSeparator()
        settings = menu.addAction("Ayarlar…")
        settings.triggered.connect(lambda _checked=False: self.open_settings())
        menu.addSeparator()
        quit_act = menu.addAction("Çıkış")
        quit_act.triggered.connect(lambda _checked=False: self.quit())

    def _remove(self, wid: str) -> None:
        w = self.manager.widgets.get(wid)
        if w is not None and w.confirm_close():
            self.manager.remove_widget(wid)

    def open_settings(self) -> None:
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.raise_()
            self._dialog.activateWindow()
            return
        self._dialog = SettingsDialog(self.manager)
        self._dialog.show()

    def quit(self) -> None:
        self.manager.save_now()
        self.tray.hide()
        self.app.quit()


# ----------------------------------------------------------------------------
# Giriş noktası
# ----------------------------------------------------------------------------
def _excepthook(exc_type, exc, tb) -> None:
    log_error("".join(traceback.format_exception(exc_type, exc, tb)))


def main() -> int:
    sys.excepthook = _excepthook

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setFont(QFont("Segoe UI", 10))
    icon = make_app_icon()
    app.setWindowIcon(icon)

    if "--make-ico" in sys.argv:
        ok = make_app_pixmap(256).save(APP_NAME + ".ico", "ICO")
        print(f"{APP_NAME}.ico {'oluşturuldu' if ok else 'oluşturulamadı'}")
        return 0 if ok else 1

    lock = QLockFile(os.path.join(tempfile.gettempdir(), APP_NAME + ".lock"))
    if not lock.tryLock(200):
        return 0  # uygulama zaten çalışıyor

    if not QSystemTrayIcon.isSystemTrayAvailable():
        log_error("Sistem tepsisi kullanılamıyor.")

    cfg = Config()
    manager = WidgetManager(cfg)
    manager.restore()
    tray = TrayController(app, manager, icon)
    app.aboutToQuit.connect(manager.save_now)

    code = app.exec()
    lock.unlock()
    del tray
    return code


if __name__ == "__main__":
    sys.exit(main())
