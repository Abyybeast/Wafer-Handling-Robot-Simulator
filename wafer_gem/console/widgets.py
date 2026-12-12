"""Painted widgets of the console: cards, KPI tiles, gauge, alarm list, wafer map, charts, 3D view with callouts."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import theme as T


def shadow(w: QWidget, blur=28, dy=6, alpha=22):
    e = QGraphicsDropShadowEffect(w)
    e.setBlurRadius(blur)
    e.setOffset(0, dy)
    e.setColor(T.qc("#5a4a3a", alpha))
    w.setGraphicsEffect(e)


class Card(QFrame):
    """White rounded card with a title row; add content to .body (a QVBoxLayout)."""

    def __init__(self, title: str = "", right: QWidget | None = None, pad=16):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(pad, pad - 2, pad, pad)
        lay.setSpacing(8)
        if title or right:
            row = QHBoxLayout()
            row.setSpacing(8)
            self.title = QLabel(title)
            self.title.setObjectName("cardTitle")
            row.addWidget(self.title)
            row.addStretch(1)
            if right is not None:
                row.addWidget(right)
            lay.addLayout(row)
        self.body = QVBoxLayout()
        self.body.setSpacing(8)
        lay.addLayout(self.body, 1)


def muted(text: str, size=9.0) -> QLabel:
    lab = QLabel(text)
    lab.setObjectName("muted")
    lab.setFont(T.font(size))
    return lab


class Bar(QWidget):
    """Progress bar with an optional limit marker. kind: 'accent' fill, 'grad' blue gradient, 'ok' green."""

    def __init__(self, kind="accent"):
        super().__init__()
        self.kind, self.frac, self.mark, self.bad = kind, 0.0, None, False
        self.setFixedHeight(10)

    def set(self, frac, mark=None, bad=False):
        self.frac, self.mark, self.bad = max(0.0, min(1.0, frac)), mark, bad
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 2, self.width(), 6)
        p.setPen(Qt.NoPen)
        p.setBrush(T.qc("#efebe6"))
        p.drawRoundedRect(r, 3, 3)
        col = T.BAD if self.bad else {"accent": T.ACCENT, "ok": T.OK, "grad": T.INFO}[self.kind]
        w = r.width() * self.frac
        if w > 0:
            p.setBrush(T.qc(col))
            p.drawRoundedRect(QRectF(0, 2, max(6, w), 6), 3, 3)
        if self.mark is not None:
            x = r.width() * max(0.0, min(1.0, self.mark))
            p.setBrush(T.qc(T.INK))
            p.drawRoundedRect(QRectF(x - 1.5, 0, 3, 10), 1.5, 1.5)


class KpiCard(Card):
    """Title, big value with unit, a context line and a bar."""

    def __init__(self, title, unit, note="", bar_kind="accent"):
        super().__init__(title, pad=13)
        self.body.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.value = QLabel("–")
        self.value.setFont(T.font(20, 500))
        self.unit = muted(unit, 10)
        row.addWidget(self.value)
        row.addWidget(self.unit, 0, Qt.AlignBottom)
        row.addStretch(1)
        self.body.addLayout(row)
        foot = QHBoxLayout()
        self.left = muted(note, 8.5)
        self.right = muted("", 8.5)
        foot.addWidget(self.left)
        foot.addStretch(1)
        foot.addWidget(self.right)
        self.body.addLayout(foot)
        self.bar = Bar(bar_kind)
        self.body.addWidget(self.bar)

    def set(self, value: str, left: str = None, right: str = None, frac=0.0, mark=None, bad=False):
        self.value.setText(value)
        self.value.setStyleSheet(f"color: {T.BAD};" if bad else "")
        if left is not None:
            self.left.setText(left)
        if right is not None:
            self.right.setText(right)
        self.bar.set(frac, mark, bad)


class Gauge(QWidget):
    """Segmented arc gauge (0..1) with the value in the middle."""

    def __init__(self):
        super().__init__()
        self.frac, self.text, self.sub = 0.0, "0 %", ""
        self.setMinimumSize(QSize(200, 96))

    def set(self, frac, text, sub):
        self.frac, self.text, self.sub = max(0.0, min(1.0, frac)), text, sub
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        R = min(w / 2 - 10, h - 8)
        cx, cy = w / 2, h - 4
        n = 44
        on = round(self.frac * n)
        for i in range(n):
            a = math.pi * (1 - i / (n - 1))
            c, s = math.cos(a), math.sin(a)
            col = T.qc(T.ACCENT) if i < on else T.qc("#ebe6df")
            p.setPen(QPen(col, 3.6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(cx + (R - 14) * c, cy - (R - 14) * s), QPointF(cx + R * c, cy - R * s))
        p.setPen(T.qc(T.INK))
        p.setFont(T.font(20, 500))
        p.drawText(QRectF(0, cy - R * 0.62 - 6, w, 34), Qt.AlignCenter, self.text)
        p.setPen(T.qc(T.MUTED))
        p.setFont(T.font(8.5))
        p.drawText(QRectF(0, cy - R * 0.62 + 26, w, 18), Qt.AlignCenter, self.sub)


class InfoRow(QWidget):
    def __init__(self, label: str, glyph: str = "•"):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 3, 4, 3)
        g = QLabel(glyph)
        g.setFixedWidth(18)
        g.setStyleSheet(f"color: {T.MUTED};")
        self.label = QLabel(label)
        self.label.setFont(T.font(9.5))
        self.value = QLabel("–")
        self.value.setFont(T.font(9.5, 600))
        lay.addWidget(g)
        lay.addWidget(self.label)
        lay.addStretch(1)
        lay.addWidget(self.value)

    def set(self, v: str, colour: str | None = None):
        self.value.setText(v)
        self.value.setStyleSheet(f"color: {colour};" if colour else "")


class EventList(QWidget):
    """Alarms and events as small tinted cards, newest first."""

    COLS = {"alarm": (T.BAD, "#fdf0ee"), "warn": (T.WARN, "#fdf6e6"), "ok": (T.OK, "#eef8f1"), "info": (T.INFO, "#eef4fb"),
            "accent": (T.ACCENT, "#fef1e8")}

    def __init__(self, max_items=6):
        super().__init__()
        self.items: list[tuple[str, str, str, str]] = []
        self.max_items = max_items
        self.setMinimumHeight(60)

    def push(self, kind, title, sub, when=""):
        self.items.insert(0, (kind, title, sub, when))
        del self.items[60:]
        self.update()

    def clear(self):
        self.items = []
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y, w = 0.0, self.width()
        hh = 50
        if not self.items:
            p.setPen(T.qc(T.MUTED))
            p.setFont(T.font(9))
            p.drawText(QRectF(0, 0, w, 40), Qt.AlignLeft | Qt.AlignVCenter, "No events yet. Start a lot.")
        for kind, title, sub, when in self.items:
            if y + hh > self.height():
                break
            fg, bg = self.COLS.get(kind, self.COLS["info"])
            r = QRectF(0, y, w, hh - 7)
            p.setPen(Qt.NoPen)
            p.setBrush(T.qc(bg))
            p.drawRoundedRect(r, 9, 9)
            p.setBrush(T.qc(fg))
            p.drawRoundedRect(QRectF(10, y + 10, 8, 8), 2, 2)
            p.setPen(T.qc(T.INK))
            p.setFont(T.font(9.5, 600))
            p.drawText(QRectF(26, y + 5, w - 90, 18), Qt.AlignLeft | Qt.AlignVCenter, title)
            p.setPen(T.qc(T.MUTED))
            p.setFont(T.font(8.5))
            p.drawText(QRectF(26, y + 22, w - 34, 16), Qt.AlignLeft | Qt.AlignVCenter, sub)
            p.drawText(QRectF(w - 80, y + 5, 70, 18), Qt.AlignRight | Qt.AlignVCenter, when)
            y += hh


class WaferMap(QWidget):
    """One dot per wafer of the lot: waiting, in a PM, back in the load lock, or with an alarm."""

    COL = {"wait": "#e9e4dd", "out": "#f6c4a5", "pm": T.ACCENT, "done": T.OK, "alarm": T.BAD}

    def __init__(self):
        super().__init__()
        self.state: list[str] = []
        self.setMinimumHeight(70)

    def set(self, state):
        self.state = list(state)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = max(25, len(self.state))
        cols = 25
        rows = math.ceil(n / cols)
        w, h = self.width(), self.height()
        d = min((w - 4) / cols, (h - 4) / rows)
        r = d * 0.36
        for i in range(n):
            st = self.state[i] if i < len(self.state) else None
            x = 2 + (i % cols) * d + d / 2
            y = 2 + (i // cols) * d + d / 2
            p.setPen(Qt.NoPen)
            p.setBrush(T.qc(self.COL[st]) if st else T.qc("#f4f1ec"))
            p.drawEllipse(QPointF(x, y), r, r)


class ModuleTile(QWidget):
    """One module of the tool, as a tool's own status screen shows it: name, state with its colour, the wafer in
    it, a time or fill bar and a footer line. Painted, so six of them fit in one row on a laptop screen."""

    def __init__(self, name: str):
        super().__init__()
        self.name = name
        self.state, self.col, self.wafer, self.note = "–", T.MUTED, "–", ""
        self.frac, self.bar_col, self.foot, self.foot_bad = None, T.ACCENT, "", False
        self.setMinimumSize(136, 82)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self):
        return QSize(170, 82)

    def set(self, state, col, wafer="–", note="", frac=None, bar_col=None, foot="", foot_bad=False):
        new = (state, col, wafer, note, None if frac is None else round(frac, 3), bar_col or col, foot, foot_bad)
        old = (self.state, self.col, self.wafer, self.note, None if self.frac is None else round(self.frac, 3),
               self.bar_col, self.foot, self.foot_bad)
        if new != old:
            (self.state, self.col, self.wafer, self.note, self.frac, self.bar_col, self.foot, self.foot_bad) = new
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(T.qc(T.LINE), 1))
        p.setBrush(T.qc(T.CARD_WARM))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 10, 10)
        x0, x1 = 11, w - 11
        p.setPen(T.qc(T.INK))
        p.setFont(T.font(9.5, 600))
        p.drawText(QRectF(x0, 6, x1 - x0, 18), Qt.AlignLeft | Qt.AlignVCenter, self.name)
        f = T.font(8.5)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(self.state)
        p.drawText(QRectF(x1 - tw, 6, tw, 18), Qt.AlignRight | Qt.AlignVCenter, self.state)
        p.setPen(Qt.NoPen)
        p.setBrush(T.qc(self.col))
        p.drawEllipse(QPointF(x1 - tw - 8, 15), 3.6, 3.6)
        p.setPen(T.qc(T.INK))
        p.setFont(T.font(12.5, 500))
        p.drawText(QRectF(x0, 25, x1 - x0, 22), Qt.AlignLeft | Qt.AlignVCenter, self.wafer)
        if self.note:
            p.setPen(T.qc(T.MUTED))
            p.setFont(T.font(8.5))
            p.drawText(QRectF(x0, 25, x1 - x0, 22), Qt.AlignRight | Qt.AlignVCenter, self.note)
        p.setPen(Qt.NoPen)
        p.setBrush(T.qc("#ece6de"))
        p.drawRoundedRect(QRectF(x0, 51, x1 - x0, 5), 2.5, 2.5)
        if self.frac is not None and self.frac > 0:
            p.setBrush(T.qc(self.bar_col))
            p.drawRoundedRect(QRectF(x0, 51, max(5.0, (x1 - x0) * min(1.0, self.frac)), 5), 2.5, 2.5)
        p.setPen(T.qc(T.BAD if self.foot_bad else T.MUTED))
        p.setFont(T.font(8))
        p.drawText(QRectF(x0, 60, x1 - x0, 16), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(self.foot, Qt.ElideRight, int(x1 - x0)))


class Chart(QWidget):
    """Clean scatter/line chart: series = [(label, colour, [(x, y)], 'dot'|'line')], bands = [(y0, y1, colour)]."""

    def __init__(self, xlabel="", ylabel=""):
        super().__init__()
        self.xlabel, self.ylabel = xlabel, ylabel
        self.series, self.hlines, self.bands = [], [], []
        self.xr = self.yr = None
        self.setMinimumHeight(180)

    def set(self, series, hlines=(), bands=(), xr=None, yr=None):
        self.series, self.hlines, self.bands, self.xr, self.yr = series, list(hlines), list(bands), xr, yr
        self.update()

    @staticmethod
    def _ticks(lo, hi, n=5):
        span = hi - lo or 1
        raw = span / n
        p = 10 ** math.floor(math.log10(raw))
        step = next((k * p for k in (1, 2, 2.5, 5, 10) if span / (k * p) <= n), 10 * p)
        v = math.ceil(lo / step) * step
        out = []
        while v <= hi + 1e-9:
            out.append(round(v, 10))
            v += step
        return out, step

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        L, R, Tp, B = 50, 12, 26, 30
        pts = [q for s in self.series for q in s[2]]
        xr = self.xr or ((min(q[0] for q in pts), max(q[0] for q in pts)) if pts else (0, 1))
        yr = self.yr or ((min(q[1] for q in pts), max(q[1] for q in pts)) if pts else (0, 1))
        if xr[1] - xr[0] < 1e-12:
            xr = (xr[0] - 1, xr[1] + 1)
        if yr[1] - yr[0] < 1e-12:
            yr = (yr[0] - 1, yr[1] + 1)
        X = lambda v: L + (v - xr[0]) / (xr[1] - xr[0]) * (w - L - R)    # noqa: E731
        Y = lambda v: h - B - (v - yr[0]) / (yr[1] - yr[0]) * (h - B - Tp)  # noqa: E731
        p.setFont(T.font(8))
        yt, ys = self._ticks(*yr, n=max(2, min(6, int((h - B - Tp) / 26))))
        for v in yt:
            p.setPen(QPen(T.qc("#efebe6"), 1))
            p.drawLine(QPointF(L, Y(v)), QPointF(w - R, Y(v)))
            p.setPen(T.qc(T.MUTED))
            d = max(0, -math.floor(math.log10(ys) + 1e-9))
            p.drawText(QRectF(0, Y(v) - 8, L - 8, 16), Qt.AlignRight | Qt.AlignVCenter, f"{v:.{min(d, 3)}f}")
        xt, xs = self._ticks(*xr, n=6)
        for v in xt:
            d = max(0, -math.floor(math.log10(xs) + 1e-9))
            p.drawText(QRectF(X(v) - 30, h - B + 4, 60, 14), Qt.AlignCenter, f"{v:.{min(d, 2)}f}")
        p.drawText(QRectF(L, h - 14, w - L - R, 14), Qt.AlignCenter, self.xlabel)
        p.drawText(QRectF(L, 2, w - L - R, 16), Qt.AlignLeft | Qt.AlignVCenter, self.ylabel)
        p.setClipRect(QRectF(L, Tp - 4, w - L - R, h - B - Tp + 8))
        for y0, y1, col in self.bands:
            p.setPen(Qt.NoPen)
            p.setBrush(T.qc(col, 40))
            a, b = Y(min(max(y0, yr[0]), yr[1])), Y(min(max(y1, yr[0]), yr[1]))
            p.drawRect(QRectF(L, min(a, b), w - L - R, abs(a - b)))
        for v, col in self.hlines:
            p.setPen(QPen(T.qc(col), 1.2, Qt.DashLine))
            p.drawLine(QPointF(L, Y(v)), QPointF(w - R, Y(v)))
        for _lab, col, data, kind in self.series:
            if kind == "line" and len(data) > 1:
                path = QPainterPath(QPointF(X(data[0][0]), Y(data[0][1])))
                for x, y in data[1:]:
                    path.lineTo(X(x), Y(y))
                p.setPen(QPen(T.qc(col), 1.8))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
            p.setPen(Qt.NoPen)
            p.setBrush(T.qc(col))
            for x, y in data:
                p.drawEllipse(QPointF(X(x), Y(y)), 3.4, 3.4)
        p.setClipping(False)
        x = w - R
        p.setFont(T.font(8.5))
        for lab, col, _d, _k in reversed(self.series):
            tw = p.fontMetrics().horizontalAdvance(lab)
            x -= tw + 6
            p.setPen(T.qc(T.MUTED))
            p.drawText(QPointF(x, 14), lab)
            x -= 14
            p.setPen(Qt.NoPen)
            p.setBrush(T.qc(col))
            p.drawEllipse(QPointF(x + 5, 10), 4, 4)
            x -= 10


class View3D(QWidget):
    """Offscreen VTK render shown as an image, with callout cards painted on top. Drag to orbit, wheel to zoom."""

    viewChanged = Signal()

    def __init__(self, plotter):
        super().__init__()
        self.pl = plotter
        self.img: QImage | None = None
        self.callouts: list[dict] = []        # {title, value, unit, sub, anchor (x,y,z), side: 'l'|'r', dy}
        self._drag = None
        self._turned = False                     # the view was turned in this drag: fit it again on release
        self.dirty = True
        self.need_fit = True
        self.card_rects: list[QRectF] = []
        self.sil: QRectF | None = None           # the tool's silhouette in the last frame, logical px
        self.cw, self.ch = 176, 78               # callout card size
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(520, 250)
        self.setCursor(Qt.OpenHandCursor)

    def render(self):
        w, h = max(64, self.width()), max(64, self.height())
        dpr = self.devicePixelRatioF()
        W, H = int(w * dpr), int(h * dpr)
        if tuple(self.pl.window_size) != (W, H):
            self.pl.window_size = (W, H)
            self.need_fit = True
        if self.need_fit and self.isVisible() and self.width() >= 400 and self.height() >= 200:
            self.fit()
        self.pl.render()
        a = np.ascontiguousarray(self.pl.screenshot(return_img=True))
        self.sil = self._silhouette(a)
        self.img = QImage(a.data, a.shape[1], a.shape[0], 3 * a.shape[1], QImage.Format_RGB888).copy()
        self.img.setDevicePixelRatio(dpr)
        self.dirty = False
        self.update()

    def project(self, xyz):
        ren = self.pl.renderer
        ren.SetWorldPoint(xyz[0], xyz[1], xyz[2], 1.0)
        ren.WorldToDisplay()
        x, y, _ = ren.GetDisplayPoint()
        dpr = self.devicePixelRatioF()
        return QPointF(x / dpr, self.height() - y / dpr)

    def _silhouette(self, a) -> QRectF | None:
        """Rectangle (logical px) of the pixels that are not background. The background is a vertical gradient, so
        each row is compared with its own first pixel. Every second pixel is enough for a bounding box."""
        b = a[::2, ::2].astype(np.int16)
        m = np.abs(b - b[:, :1, :]).sum(axis=2) > 18
        rows, cols = np.flatnonzero(m.sum(axis=1) > 1), np.flatnonzero(m.sum(axis=0) > 1)
        if not len(rows) or not len(cols):
            return None
        k = 2 / self.devicePixelRatioF()
        return QRectF(cols[0] * k, rows[0] * k, (cols[-1] - cols[0] + 1) * k, (rows[-1] - rows[0] + 1) * k)

    def _pan(self, dx, dy):
        """Move the camera sideways so the image shifts by (-dx, -dy) logical px; the orbit centre moves with it."""
        cam = self.pl.camera
        pos, foc, up = (np.array(v, float) for v in (cam.position, cam.focal_point, cam.up))
        d = np.linalg.norm(foc - pos)
        per_px = 2 * d * math.tan(math.radians(cam.view_angle) / 2) / max(1, self.height())
        fwd = (foc - pos) / d
        rt = np.cross(fwd, up)
        rt /= np.linalg.norm(rt)
        shift = (rt * dx - np.cross(rt, fwd) * dy) * per_px
        cam.position, cam.focal_point = tuple(pos + shift), tuple(foc + shift)

    def tool_rect(self) -> QRectF:
        """Screen rectangle of the tool: its silhouette in the last frame, else the projected scene bounds."""
        if self.sil is not None and not self.need_fit:
            return self.sil
        b = self.pl.renderer.ComputeVisiblePropBounds()
        pts = [self.project((x, y, z)) for x in b[:2] for y in b[2:4] for z in b[4:]]
        xs, ys = [p.x() for p in pts], [p.y() for p in pts]
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def fit(self):
        """Centre the tool and zoom until its silhouette fills the height, with both side gutters left free for the
        callout cards. Measured on the rendered image, so the tool is as large as the card allows."""
        self.need_fit = False
        w, h = self.width(), self.height()
        free_w = w - 2 * (self.cw + 40)
        for _ in range(5):
            self.pl.render()
            r = self._silhouette(np.ascontiguousarray(self.pl.screenshot(return_img=True)))
            if r is None or r.width() <= 0:
                return
            k = max(0.5, min(2.5, min(free_w / r.width(), (h - 26) / r.height())))
            dx, dy = r.center().x() - w / 2, r.center().y() - h / 2
            if abs(k - 1) < 0.015 and abs(dx) < 3 and abs(dy) < 3:
                break
            self._pan(dx, dy)
            self.pl.camera.Zoom(k * 0.995)
        self.pl.render()
        self.sil = self._silhouette(np.ascontiguousarray(self.pl.screenshot(return_img=True)))

    def showEvent(self, e):
        self.need_fit = True                     # sizes taken while the page was hidden are not the real ones
        self.dirty = True
        super().showEvent(e)

    def resizeEvent(self, e):
        self.dirty = True
        super().resizeEvent(e)

    EL_MIN, EL_MAX = math.radians(2.0), math.radians(89.0)     # camera above the floor plane and off the pole

    def orbit(self, d_az, d_el):
        """Turntable: turn the camera about the vertical through the focal point and tilt it within EL_MIN..EL_MAX,
        with z kept up (angles in rad).

        VTK's Azimuth and Elevation with an orthogonalised view-up make a trackball: each tilt changes the axis of
        the next turn, so the horizon rolls and the tool ends up on its side or seen from under the floor."""
        cam = self.pl.camera
        foc, pos, up = (np.array(v, float) for v in (cam.focal_point, cam.position, cam.up))
        v = pos - foc
        r = float(np.linalg.norm(v))
        if math.hypot(v[0], v[1]) > 1e-3 * r:
            az = math.atan2(v[1], v[0])
        else:                                    # top view: the up direction of the screen points away from the camera
            az = math.atan2(-up[1], -up[0])
        az += d_az
        el = min(self.EL_MAX, max(self.EL_MIN, math.asin(max(-1.0, min(1.0, v[2] / r))) + d_el))
        cam.position = tuple(foc + r * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az),
                                                 math.sin(el)]))
        cam.up = (0.0, 0.0, 1.0)
        self.pl.renderer.ResetCameraClippingRange()
        self.dirty = True

    def mousePressEvent(self, e):
        self._drag = e.position()
        self._turned = False
        self.setCursor(Qt.ClosedHandCursor)

    def mouseReleaseEvent(self, e):
        self._drag = None
        if self._turned:                         # the silhouette changed with the angle: centre and size it again
            self._turned = False
            self.need_fit = True
            self.dirty = True
        self.setCursor(Qt.OpenHandCursor)
        self.update()

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        d = e.position() - self._drag
        self._drag = e.position()
        self._turned = True
        self.orbit(-math.radians(d.x() * 0.35), math.radians(d.y() * 0.25))
        self.viewChanged.emit()

    def wheelEvent(self, e):
        self.pl.camera.Zoom(1.0 + e.angleDelta().y() / 1200.0)
        r = self.tool_rect()
        if r.left() < self.cw + 30 or r.right() > self.width() - self.cw - 30:
            self.need_fit = True                 # never let the tool grow under the cards
        self.dirty = True

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(path)
        if self.img is not None:
            p.drawImage(0, 0, self.img)
        p.setClipping(False)
        # cards live in the side gutters, outside the tool's silhouette, stacked without overlap
        tr = self.tool_rect()
        self.card_rects = []
        if self._turned:                          # while the view is turned the tool is not fitted to the gutters:
            return                                # no card until the release, so no text ever lies over the tool
        for c in self.callouts:                   # card on the side of the tool where its point is
            if c.get("side") in (None, "auto"):
                c["side_now"] = "l" if self.project(c["anchor"]).x() < tr.center().x() else "r"
            else:
                c["side_now"] = c["side"]
        for side in ("l", "r"):
            cs = sorted([c for c in self.callouts if c["side_now"] == side], key=lambda c: self.project(c["anchor"]).y())
            x = 14 if side == "l" else self.width() - self.cw - 14
            if side == "l":
                x = max(14, min(x, tr.left() - self.cw - 22))
            else:
                x = min(self.width() - self.cw - 14, max(x, tr.right() + 22))
            ys, last = [], 14 - 14
            for c in cs:
                y = self.project(c["anchor"]).y() - self.ch / 2 + c.get("dy", 0)
                y = max(14, max(y, last + 12), min(y, self.height() - self.ch - 14))
                ys.append(y)
                last = y + self.ch
            over = last - (self.height() - 14)
            if over > 0:
                ys = [y - over for y in ys]
            for c, y in zip(cs, ys):
                self._callout(p, c, x, y)

    def _callout(self, p: QPainter, c, x, y):
        a = self.project(c["anchor"])
        cw, ch = self.cw, self.ch
        r = QRectF(x, y, cw, ch)
        self.card_rects.append(r)
        joint = QPointF(r.right() if c["side_now"] == "l" else r.left(), r.center().y())
        knee = QPointF(joint.x() + (16 if c["side_now"] == "l" else -16), joint.y())
        p.setPen(QPen(T.qc("#9a948c", 200), 1.2))
        p.drawPolyline([joint, knee, a])
        p.setPen(QPen(T.qc(T.ACCENT), 2.0))
        p.setBrush(T.qc("#ffffff"))
        p.drawEllipse(a, 6.5, 6.5)
        p.setPen(Qt.NoPen)
        p.setBrush(T.qc(T.ACCENT))
        p.drawEllipse(a, 3.2, 3.2)
        for k in range(4, 0, -1):                           # soft shadow
            p.setBrush(T.qc("#5a4a3a", 6))
            p.drawRoundedRect(r.adjusted(-k, -k + 3, k, k + 3), 12, 12)
        p.setBrush(T.qc("#ffffff", 246))
        p.setPen(QPen(T.qc(T.LINE), 1))
        p.drawRoundedRect(r, 11, 11)
        p.setPen(T.qc(T.INK))
        p.setFont(T.font(9, 600))
        p.drawText(QRectF(x + 12, y + 8, cw - 24, 16), Qt.AlignLeft | Qt.AlignVCenter, c["title"])
        p.setPen(T.qc(T.MUTED))
        p.setFont(T.font(7.5))
        p.drawText(QRectF(x + 12, y + 23, cw - 24, 14), Qt.AlignLeft | Qt.AlignVCenter, c.get("sub", ""))
        col = T.qc(T.BAD) if c.get("bad") else T.qc(T.INK)
        p.setPen(col)
        p.setFont(T.font(17, 500))
        fm = p.fontMetrics()
        p.drawText(QPointF(x + 12, y + ch - 13), c["value"])
        p.setPen(T.qc(T.MUTED))
        p.setFont(T.font(8.5))
        p.drawText(QPointF(x + 16 + fm.horizontalAdvance(c["value"]), y + ch - 13), c.get("unit", ""))


class Segmented(QWidget):
    """Row of exclusive buttons. changed(str) fires on a click."""

    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], current: str, obj="seg"):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.btn = {}
        for key, text in options:
            b = QPushButton(text)
            b.setObjectName(obj)
            b.setCheckable(True)
            b.setChecked(key == current)
            b.clicked.connect(lambda _=False, k=key: self._click(k))
            lay.addWidget(b)
            self.btn[key] = b

    def _click(self, k):
        self.set(k)
        self.changed.emit(k)

    def set(self, k):
        for key, b in self.btn.items():
            b.setChecked(key == k)

    def setEnabled(self, on):  # noqa: N802
        for b in self.btn.values():
            b.setEnabled(on)
