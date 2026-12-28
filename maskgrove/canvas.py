"""One image, one logical-to-source transform. No file or OCR operations here."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .session import Box, State

Key = Qt.Key
Button = Qt.MouseButton
Cursor = Qt.CursorShape


def bound(value, low, high):
    return min(max(value, low), high)


class Canvas(QWidget):
    drawn = Signal(object)
    changed = Signal(int, object)
    chosen = Signal(object)
    removed = Signal(int)
    zoomed = Signal(float)
    canceled = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("canvas")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.image = QImage()
        self.state = State()
        self.preview = False
        self.selected = None
        self.mode = "select"
        self.scale = 1.0
        self.auto_fit = True
        self.offset = QPointF()
        self.drag = None
        self.draft = None
        self.dark = False
        self.space = False

    def set_image(self, image, preview=False, reset=False):
        self.abort()
        self.image = image
        self.preview = preview
        if reset:
            self.selected = None
            self.fit()
        self.update()

    def set_mode(self, mode):
        if self.mode == mode:
            return
        self.abort()
        self.mode = mode
        self.cursor_for(None)

    def sync(self, state, selected):
        # OCR can replace the list mid-gesture. Keep an edit only while the
        # same region is still selected and unchanged, irrespective of order.
        if self.drag and self.drag[0] not in ("draw", "pan"):
            active = self.state.get(self.selected)
            if active is None or state.get(selected) != active:
                self.abort()
        self.state = state
        self.selected = selected
        self.update()

    def source(self, point):
        return (point - self.offset) / self.scale

    def screen(self, rect):
        x, y, w, h = rect
        left = self.offset + QPointF(x, y) * self.scale
        return QRectF(left.x(), left.y(), w * self.scale, h * self.scale)

    def size_px(self):
        return self.image.width(), self.image.height()

    def bounds(self):
        return self.screen((0, 0, *self.size_px()))

    def center(self):
        return QRectF(self.rect()).center()

    def fit(self):
        if self.image.isNull():
            return
        w, h = self.size_px()
        self.auto_fit = True
        self.scale = max(0.001, min((self.width() - 56) / w, (self.height() - 56) / h, 1))
        self.offset = self.center() - QPointF(w, h) * self.scale / 2
        self.zoomed.emit(self.scale)
        self.update()

    def zoom(self, value, anchor=None):
        if self.image.isNull():
            return
        self.abort()
        self.auto_fit = False
        anchor = anchor if anchor is not None else self.center()
        origin = self.source(anchor)
        self.scale = bound(value, 0.001, 8)
        self.offset = anchor - origin * self.scale
        self.clamp_pan()
        self.zoomed.emit(self.scale)
        self.update()

    def clamp_pan(self):
        bounds = self.bounds()
        for length, extent, get, set_ in (
            (self.width(), bounds.width(), self.offset.x, self.offset.setX),
            (self.height(), bounds.height(), self.offset.y, self.offset.setY),
        ):
            margin = min(48, extent, length / 2)
            set_(bound(get(), margin - extent, length - margin))

    def reveal(self, rect):
        frame = self.screen(rect)
        if not QRectF(self.rect()).adjusted(20, 20, -20, -20).contains(frame):
            self.auto_fit = False
            self.offset += self.center() - frame.center()
            self.clamp_pan()
            self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.auto_fit:
            self.fit()
        else:
            self.clamp_pan()

    def wheelEvent(self, event):
        if self.image.isNull():
            return
        delta = event.pixelDelta()
        if not delta.isNull() and not event.modifiers() and not self.drag:
            self.auto_fit = False
            self.offset += QPointF(delta)
            self.clamp_pan()
            self.update()
        else:
            self.zoom(
                self.scale * 1.15 ** bound(event.angleDelta().y() / 120, -4, 4), event.position()
            )
        event.accept()

    def handles(self, frame):
        return {
            "nw": frame.topLeft(),
            "ne": frame.topRight(),
            "sw": frame.bottomLeft(),
            "se": frame.bottomRight(),
        }

    def hit(self, point):
        active = self.state.get(self.selected)
        if active:
            frame = self.screen(active.rect)
            corners = self.handles(frame)
            corner = min(corners, key=lambda k: (corners[k] - point).manhattanLength())
            if (corners[corner] - point).manhattanLength() <= 10:
                return active, corner
            # The active region is painted above all the other regions.
            if frame.contains(point):
                return active, "move"
        for region in reversed(self.state.regions):
            if self.screen(region.rect).contains(point):
                return region, "move"
        return None, None

    def cursor_for(self, action):
        if self.space or self.mode == "pan" or self.preview:
            cursor = Cursor.OpenHandCursor
        elif self.mode == "draw":
            cursor = Cursor.CrossCursor
        elif action in ("nw", "se"):
            cursor = Cursor.SizeFDiagCursor
        elif action in ("ne", "sw"):
            cursor = Cursor.SizeBDiagCursor
        elif action == "move":
            cursor = Cursor.SizeAllCursor
        else:
            cursor = Cursor.ArrowCursor
        self.setCursor(cursor)

    def abort(self):
        self.drag = self.draft = None
        self.cursor_for(None)
        self.update()

    def mousePressEvent(self, event):
        if self.image.isNull() or event.button() not in (Button.LeftButton, Button.MiddleButton):
            return
        pt = event.position()
        if (
            self.preview
            or self.space
            or self.mode == "pan"
            or event.button() == Button.MiddleButton
        ):
            self.drag = ("pan", pt, self.offset)
            self.setCursor(Cursor.ClosedHandCursor)
            return
        if not self.bounds().adjusted(-8, -8, 8, 8).contains(pt):
            return
        if self.mode == "draw":
            if self.bounds().contains(pt):
                self.drag = ("draw", self.source(pt), None)
            return
        region, action = self.hit(pt)
        self.chosen.emit(region.key if region else None)
        if region:
            self.drag = (action, self.source(pt), region.rect)
            self.cursor_for(action)

    def drag_rect(self, pt):
        action, start, old = self.drag
        cur = self.source(pt)
        width, height = self.size_px()
        if action == "move":
            x, y, w, h = old
            return (
                bound(x + round(cur.x() - start.x()), 0, width - w),
                bound(y + round(cur.y() - start.y()), 0, height - h),
                w,
                h,
            )
        if action == "draw":
            a, b = start.x(), start.y()
        else:
            x, y, w, h = old
            a = x + w if "w" in action else x
            b = y + h if "n" in action else y
            # Keep the grab offset. At 25% zoom a one-point jump at the
            # handle would otherwise uncover four pixels of the source.
            corner = QPointF(x if "w" in action else x + w, y if "n" in action else y + h)
            cur = corner + (cur - start)
        x1, x2 = sorted((a, bound(cur.x(), 0, width)))
        y1, y2 = sorted((b, bound(cur.y(), 0, height)))
        if x1 == x2 or y1 == y2:
            return None
        left, top = math.floor(x1 + 1e-8), math.floor(y1 + 1e-8)
        right, bottom = math.ceil(x2 - 1e-8), math.ceil(y2 - 1e-8)
        if right > left and bottom > top:
            return left, top, right - left, bottom - top
        return None

    def mouseMoveEvent(self, event):
        pt = event.position()
        if not self.drag:
            self.cursor_for(self.hit(pt)[1])
            return
        action, start, old = self.drag
        if action == "pan":
            self.auto_fit = False
            self.offset = old + (pt - start)
            self.clamp_pan()
        else:
            self.draft = self.drag_rect(pt)
        self.update()

    def mouseReleaseEvent(self, event):
        if not self.drag:
            return
        action, start, old = self.drag
        rect = None
        if (
            action != "pan"
            and (event.position() - self.offset - start * self.scale).manhattanLength() > 0.25
        ):
            rect = self.drag_rect(event.position())
        self.abort()
        if rect and action == "draw":
            self.drawn.emit(rect)
        elif rect and rect != old and self.selected is not None:
            self.changed.emit(self.selected, rect)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Key.Key_Escape:
            self.abort()
            self.canceled.emit()
            return
        if key == Key.Key_Space:
            self.space = True
            self.cursor_for(None)
            return
        active = self.state.get(self.selected)
        if not self.image.isNull() and not self.drag:
            pan = self.preview or self.mode == "pan" or self.space
            if not self.preview and active and key in (Key.Key_Backspace, Key.Key_Delete):
                self.removed.emit(active.key)
                return
            arrow = {
                Key.Key_Left: (-1, 0),
                Key.Key_Right: (1, 0),
                Key.Key_Up: (0, -1),
                Key.Key_Down: (0, 1),
            }
            if key in arrow and (pan or active):
                dx, dy = arrow[key]
                fast = event.modifiers() & Qt.KeyboardModifier.ShiftModifier
                if pan:
                    # Scroll the viewport in logical points at any zoom level.
                    self.auto_fit = False
                    self.offset -= QPointF(dx, dy) * (160 if fast else 32)
                    self.clamp_pan()
                    self.update()
                    return
                if fast:
                    dx *= 10
                    dy *= 10
                x, y, w, h = active.rect
                width, height = self.size_px()
                if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                    w, h = bound(w + dx, 1, width - x), bound(h + dy, 1, height - y)
                else:
                    x, y = bound(x + dx, 0, width - w), bound(y + dy, 0, height - h)
                self.changed.emit(active.key, (x, y, w, h))
                self.reveal((x, y, w, h))
                return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Key.Key_Space:
            self.space = False
            self.cursor_for(None)
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event):
        self.space = False
        self.abort()
        super().focusOutEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#101A22" if self.dark else "#E9EFF1"))
        if self.image.isNull():
            p.end()
            return
        frame = self.bounds()
        p.setPen(Qt.PenStyle.NoPen)
        for v in (6, 3, 1):
            p.setBrush(QColor(7, 28, 44, 10))
            p.drawRect(frame.adjusted(-v * 0.5, 0, v * 0.5, v))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.scale < 1)
        p.drawImage(frame, self.image)
        if not self.preview:
            for region in sorted(self.state.regions, key=lambda r: r.key == self.selected):
                active = region.key == self.selected
                rect = region.rect
                if active and self.draft and self.drag[0] != "draw":
                    rect = self.draft
                self.paint_region(p, rect, self.state.status(region), active)
            if self.draft and self.drag[0] == "draw":
                self.paint_region(p, self.draft, "cover", True)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#158D8C"), 2))
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))
        p.end()

    def paint_region(self, p: QPainter, rect: Box, status, active):
        frame = self.screen(rect)
        token = {"cover": "#087F83", "review": "#D88606", "exclude": "#768695"}[status]
        color = QColor(token)
        color.setAlpha({"cover": 65, "review": 65, "exclude": 0}[status])
        p.setBrush(QBrush(color))
        pen = QPen(QColor(token), 2 if active else 1.5)
        if status != "cover":
            pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawRect(frame)
        if active:
            p.setPen(QPen(QColor("#FFFFFF"), 1.5))
            p.setBrush(QColor(token))
            for pt in self.handles(frame).values():
                p.drawRect(QRectF(pt.x() - 4, pt.y() - 4, 8, 8))
