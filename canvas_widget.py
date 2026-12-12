import math
import random
import json
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QPointF, QRectF, QEvent, pyqtSignal
from PyQt6.QtGui import (
    QPainter, QPen, QColor, QPainterPath, QFont, QImage, QBrush, QTabletEvent
)


class Stroke:
    def __init__(self, brush_type: str, color: QColor, base_width: float, opacity: float):
        self.brush_type = brush_type
        self.color = color
        self.base_width = base_width
        self.opacity = opacity
        self.points = []  # list of (x, y, pressure)

    def to_dict(self) -> dict:
        return {
            "brush_type": self.brush_type,
            "color": self.color.name(QColor.NameFormat.HexArgb),
            "base_width": self.base_width,
            "opacity": self.opacity,
            "points": [[round(x, 2), round(y, 2), round(p, 3)] for x, y, p in self.points],
        }

    @staticmethod
    def from_dict(d: dict) -> "Stroke":
        s = Stroke(
            d.get("brush_type", "pen"),
            QColor(d.get("color", "#FF111111")),
            float(d.get("base_width", 8.0)),
            float(d.get("opacity", 1.0)),
        )
        s.points = [tuple(p) for p in d.get("points", [])]
        return s


class YiCanvasWidget(QWidget):
    # Signals for swipe gestures (direction: "up","down","left","right")
    swipe_detected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(520, 520)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StaticContents, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.target_char = "ꀀ"
        self.show_ghost = True
        self.ghost_opacity = 0.22
        self.trace_mode = True

        self.brush_type = "pen"
        self.brush_color = QColor("#111111")
        self.base_width = 8.0
        self.brush_opacity = 1.0

        self.strokes: list[Stroke] = []
        self.redo_stack: list[Stroke] = []
        self.current_stroke: Stroke | None = None
        self.tablet_active = False

        # Swipe detection
        self._press_pos: QPointF | None = None
        self._press_time = 0
        self._swipe_threshold = 80  # pixels
        self._drawing = False

    def set_character(self, char: str, keep_strokes: bool = False):
        self.target_char = char
        if not keep_strokes:
            self.clear_canvas()
        self.update()

    def clear_canvas(self):
        self.strokes.clear()
        self.redo_stack.clear()
        self.current_stroke = None
        self.update()

    def load_strokes(self, stroke_dicts: list[dict]):
        self.strokes = [Stroke.from_dict(d) for d in stroke_dicts]
        self.redo_stack.clear()
        self.current_stroke = None
        self.update()

    def get_strokes_data(self) -> list[dict]:
        return [s.to_dict() for s in self.strokes]

    def has_content(self) -> bool:
        return any(len(s.points) > 0 for s in self.strokes)

    def undo(self):
        if self.strokes:
            self.redo_stack.append(self.strokes.pop())
            self.update()

    def redo(self):
        if self.redo_stack:
            self.strokes.append(self.redo_stack.pop())
            self.update()

    def tabletEvent(self, event: QTabletEvent):
        pos = event.position()
        pressure = max(0.1, event.pressure())
        if event.type() == QEvent.Type.TabletPress:
            self.tablet_active = True
            self._drawing = True
            self._start_stroke(pos, pressure)
        elif event.type() == QEvent.Type.TabletMove and self.current_stroke:
            self._append_point(pos, pressure)
        elif event.type() == QEvent.Type.TabletRelease:
            self._end_stroke()
            self.tablet_active = False
            self._drawing = False
        event.accept()

    def mousePressEvent(self, event):
        if self.tablet_active:
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position()
            self._drawing = False
            self._start_stroke(event.position(), 0.6)

    def mouseMoveEvent(self, event):
        if self.tablet_active:
            return
        if self.current_stroke and (event.buttons() & Qt.MouseButton.LeftButton):
            last_x, last_y, _ = self.current_stroke.points[-1]
            dist = math.hypot(event.position().x() - last_x, event.position().y() - last_y)
            if dist >= 1.5:
                self._drawing = True
            sim_pressure = max(0.35, min(0.95, 1.0 - dist / 45.0))
            self._append_point(event.position(), sim_pressure)

    def mouseReleaseEvent(self, event):
        if self.tablet_active:
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._end_stroke()
            # Detect swipe if movement was mostly directional and short drawing
            if self._press_pos is not None and not self._drawing:
                dx = event.position().x() - self._press_pos.x()
                dy = event.position().y() - self._press_pos.y()
                dist = math.hypot(dx, dy)
                if dist >= self._swipe_threshold:
                    if abs(dx) > abs(dy):
                        self.swipe_detected.emit("left" if dx < 0 else "right")
                    else:
                        self.swipe_detected.emit("up" if dy < 0 else "down")
            self._press_pos = None
            self._drawing = False

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if abs(delta) > 20:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.swipe_detected.emit("left" if delta > 0 else "right")
            else:
                self.swipe_detected.emit("up" if delta > 0 else "down")
        event.accept()

    def _start_stroke(self, pos: QPointF, pressure: float):
        self.redo_stack.clear()
        self.current_stroke = Stroke(
            self.brush_type, QColor(self.brush_color), self.base_width, self.brush_opacity
        )
        self.current_stroke.points.append((pos.x(), pos.y(), pressure))
        self.update()

    def _append_point(self, pos: QPointF, pressure: float):
        if not self.current_stroke:
            return
        lx, ly, _ = self.current_stroke.points[-1]
        if math.hypot(pos.x() - lx, pos.y() - ly) >= 1.5:
            self.current_stroke.points.append((pos.x(), pos.y(), pressure))
            self.update()

    def _end_stroke(self):
        if self.current_stroke and len(self.current_stroke.points) > 0:
            self.strokes.append(self.current_stroke)
        self.current_stroke = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#FFFFFF"))

        box = self._get_grid_rect()
        self._draw_tian_zi_ge(painter, box)
        if self.show_ghost and self.target_char:
            self._draw_ghost_char(painter, box)

        ink_layer = QImage(self.size(), QImage.Format.Format_ARGB32_Premultiplied)
        ink_layer.fill(Qt.GlobalColor.transparent)
        ink_painter = QPainter(ink_layer)
        ink_painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        for stroke in self.strokes:
            self._render_stroke(ink_painter, stroke)
        if self.current_stroke:
            self._render_stroke(ink_painter, self.current_stroke)

        ink_painter.end()
        painter.drawImage(0, 0, ink_layer)

    def _get_grid_rect(self) -> QRectF:
        side = min(self.width(), self.height()) - 32
        x = (self.width() - side) / 2
        y = (self.height() - side) / 2
        return QRectF(x, y, side, side)

    def _draw_tian_zi_ge(self, painter: QPainter, box: QRectF):
        painter.setPen(QPen(QColor("#D9534F"), 2.5))
        painter.drawRect(box)
        dash_pen = QPen(QColor("#E6A19E"), 1.2, Qt.PenStyle.DashLine)
        painter.setPen(dash_pen)
        cx, cy = box.center().x(), box.center().y()
        painter.drawLine(QPointF(cx, box.top()), QPointF(cx, box.bottom()))
        painter.drawLine(QPointF(box.left(), cy), QPointF(box.right(), cy))
        painter.drawLine(box.topLeft(), box.bottomRight())
        painter.drawLine(box.topRight(), box.bottomLeft())

    def _draw_ghost_char(self, painter: QPainter, box: QRectF):
        painter.save()
        color = QColor("#666666")
        color.setAlphaF(self.ghost_opacity if self.trace_mode else 0.75)
        painter.setPen(color)
        font = QFont("Microsoft Yi Baiti")
        if self.trace_mode:
            font.setPixelSize(int(box.height() * 0.78))
            painter.setFont(font)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, self.target_char)
        else:
            font.setPixelSize(int(box.height() * 0.18))
            painter.setFont(font)
            ref_rect = QRectF(box.left() + 10, box.top() + 10, box.width() * 0.25, box.height() * 0.25)
            painter.drawText(ref_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, self.target_char)
        painter.restore()

    def _render_stroke(self, painter: QPainter, stroke: Stroke):
        pts = stroke.points
        if not pts:
            return
        painter.save()
        c = QColor(stroke.color)

        if stroke.brush_type == "eraser":
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            c = QColor(0, 0, 0, 255)
        elif stroke.brush_type == "highlighter":
            c.setAlphaF(0.32)
        elif stroke.brush_type == "marker":
            c.setAlphaF(0.68)
        else:
            c.setAlphaF(stroke.opacity)

        if len(pts) == 1:
            x, y, p = pts[0]
            r = stroke.base_width * p / 2
            painter.setBrush(QBrush(c))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(x, y), r, r)
            painter.restore()
            return

        for i in range(len(pts) - 1):
            x0, y0, p0 = pts[i]
            x1, y1, p1 = pts[i + 1]
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            mp = (p0 + p1) / 2

            if stroke.brush_type == "brush":
                w = stroke.base_width * (0.3 + mp * 1.6)
                cap = Qt.PenCapStyle.RoundCap
            elif stroke.brush_type == "marker":
                w = stroke.base_width * 1.4
                cap = Qt.PenCapStyle.FlatCap
            elif stroke.brush_type == "ballpoint":
                w = max(2.0, stroke.base_width * 0.45)
                cap = Qt.PenCapStyle.RoundCap
            elif stroke.brush_type == "pencil":
                w = max(2.5, stroke.base_width * (0.5 + mp * 0.5))
                cap = Qt.PenCapStyle.RoundCap
                rng = random.Random(int(x0 * 31 + y0 * 17))
                for _ in range(3):
                    ox, oy = rng.uniform(-w * 0.4, w * 0.4), rng.uniform(-w * 0.4, w * 0.4)
                    painter.setPen(QPen(c, 1.2))
                    painter.drawPoint(QPointF(mx + ox, my + oy))
            else:
                w = stroke.base_width * (0.6 + mp * 0.8)
                cap = Qt.PenCapStyle.RoundCap

            pen = QPen(c, w, Qt.PenStyle.SolidLine, cap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            path = QPainterPath(QPointF(x0, y0))
            path.quadTo(QPointF(x0, y0), QPointF(mx, my))
            painter.drawPath(path)

        painter.restore()
