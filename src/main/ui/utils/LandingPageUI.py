from PyQt5.QtCore import Qt, QRectF, QPointF
from PyQt5.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QBrush,
)
from PyQt5.QtWidgets import QPushButton, QHBoxLayout, QLabel, QFrame


class IconPanel(QFrame):
    """Vector chemistry/action icon panel matching the reference glass buttons."""

    def __init__(self, icon_type="default", size=64, parent=None, color=None):
        super().__init__(parent)
        self.icon_type = icon_type
        self._color = QColor(color) if color else QColor(244, 238, 234, 245)
        self.setFixedSize(size, 74)
        self.setStyleSheet("background: transparent; border: none;")

    def set_color(self, color):
        self._color = QColor(color) if not isinstance(color, QColor) else QColor(color)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        pen = QPen(self._color, 2.0)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        cx = self.width() * 0.5
        cy = self.height() * 0.5

        if self.icon_type == "flask":
            # Left: conical flask with level lines
            fx = cx - 9.0
            flask = QPainterPath()
            flask.moveTo(fx - 4.5, cy - 12.0)
            flask.lineTo(fx + 4.5, cy - 12.0)
            flask.moveTo(fx - 2.2, cy - 12.0)
            flask.lineTo(fx - 2.2, cy - 5.5)
            flask.lineTo(fx - 10.5, cy + 10.5)
            flask.lineTo(fx + 10.5, cy + 10.5)
            flask.lineTo(fx + 2.2, cy - 5.5)
            flask.lineTo(fx + 2.2, cy - 12.0)
            painter.drawPath(flask)
            painter.drawLine(QPointF(fx - 6.8, cy + 4.5), QPointF(fx + 6.8, cy + 4.5))
            painter.drawLine(QPointF(fx - 8.5, cy + 7.6), QPointF(fx + 8.5, cy + 7.6))

            # Right: tilted test tube with meniscus
            painter.save()
            painter.translate(cx + 10.5, cy - 1.0)
            painter.rotate(16.0)
            tube = QPainterPath()
            tube.addRoundedRect(QRectF(-3.8, -11.5, 7.6, 22.5), 3.8, 3.8)
            painter.drawPath(tube)
            painter.drawLine(QPointF(-3.2, 2.0), QPointF(3.2, 2.0))
            painter.restore()

        elif self.icon_type == "folder":
            folder = QPainterPath()
            folder.moveTo(cx - 15.0, cy - 8.5)
            folder.lineTo(cx - 4.5, cy - 8.5)
            folder.lineTo(cx - 1.5, cy - 5.0)
            folder.lineTo(cx + 15.0, cy - 5.0)
            folder.lineTo(cx + 15.0, cy + 10.0)
            folder.lineTo(cx - 15.0, cy + 10.0)
            folder.closeSubpath()
            painter.drawPath(folder)

        elif self.icon_type == "info":
            painter.drawEllipse(QPointF(cx, cy), 12.5, 12.5)
            painter.setBrush(QBrush(self._color))
            painter.drawEllipse(QPointF(cx, cy - 5.6), 1.4, 1.4)
            painter.setPen(pen)
            painter.drawLine(QPointF(cx, cy - 1.0), QPointF(cx, cy + 7.2))

        elif self.icon_type == "exit":
            # Power ring with gap at top + small x badge at bottom-right
            arc_rect = QRectF(cx - 11.5, cy - 10.5, 22.0, 22.0)
            painter.drawArc(arc_rect, 120 * 16, 300 * 16)
            painter.drawLine(QPointF(cx - 0.5, cy - 13.0), QPointF(cx - 0.5, cy - 1.5))

            bx, by = cx + 9.5, cy + 8.5
            painter.setPen(QPen(QColor(235, 118, 108, 245), 1.9))
            painter.drawLine(QPointF(bx - 3.6, by - 3.6), QPointF(bx + 3.6, by + 3.6))
            painter.drawLine(QPointF(bx + 3.6, by - 3.6), QPointF(bx - 3.6, by + 3.6))

        else:
            painter.drawEllipse(QPointF(cx, cy), 5.0, 5.0)

        painter.end()


class GlassButton(QPushButton):
    VARIANTS = {
        "default": {
            "bg_top": QColor(160, 190, 218, 42),
            "bg_bot": QColor(52, 33, 27, 136),
            "border": QColor(219, 234, 248, 128),
            "rim": QColor(255, 255, 255, 175),
            "hover_top": QColor(176, 206, 232, 78),
            "hover_bot": QColor(74, 49, 41, 152),
            "hover_border": QColor(240, 248, 255, 225),
            "text": QColor(244, 238, 234, 248),
            "sep": QColor(219, 234, 248, 120),
            "sheen": 64,
            "red_accent": False,
        },
        "primary": {
            "bg_top": QColor(160, 190, 218, 96),
            "bg_bot": QColor(52, 33, 27, 148),
            "border": QColor(235, 246, 255, 220),
            "rim": QColor(255, 255, 255, 235),
            # Subtle blue hint on hover for Start New Simulation
            "hover_top": QColor(92, 164, 238, 138),
            "hover_bot": QColor(42, 76, 118, 168),
            "hover_border": QColor(164, 214, 255, 250),
            "text": QColor(255, 255, 255, 255),
            "sep": QColor(235, 246, 255, 170),
            "sheen": 110,
            "red_accent": False,
        },
        "danger": {
            "bg_top": QColor(92, 58, 48, 72),
            "bg_bot": QColor(44, 22, 20, 162),
            "border": QColor(224, 176, 162, 128),
            "rim": QColor(250, 225, 218, 145),
            "hover_top": QColor(186, 68, 58, 122),
            "hover_bot": QColor(68, 24, 22, 182),
            "hover_border": QColor(246, 138, 126, 235),
            "text": QColor(246, 224, 218, 245),
            "sep": QColor(224, 176, 162, 105),
            "sheen": 40,
            "red_accent": True,
        },
    }

    def __init__(self, text, icon_type="default", parent=None, variant="default"):
        super().__init__(parent)
        self.variant = variant if variant in self.VARIANTS else "default"
        self.icon_type = icon_type
        self._hovered = False
        self.setFixedSize(480, 74)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 24, 0)
        layout.setSpacing(0)

        self.icon_panel = IconPanel(icon_type=icon_type, size=64, parent=self)
        layout.addWidget(self.icon_panel)

        self._divider = QFrame(self)
        self._divider.setFixedWidth(1)
        self._divider.setFixedHeight(36)
        layout.addWidget(self._divider)

        layout.addSpacing(20)

        self.text_label = QLabel(text, self)
        font = QFont("Bahnschrift", 15)
        font.setBold(False)
        font.setWeight(QFont.Normal)
        self.text_label.setFont(font)
        self.text_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.text_label.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(self.text_label, 1)

        self._apply_palette()

    def _apply_palette(self):
        cfg = self.VARIANTS[self.variant]
        text_col = cfg["text"].name()
        sep_col = f"rgba({cfg['sep'].red()}, {cfg['sep'].green()}, {cfg['sep'].blue()}, {cfg['sep'].alpha()})"
        self.text_label.setStyleSheet(f"color: {text_col}; background: transparent; border: none;")
        self._divider.setStyleSheet(f"background: {sep_col}; border: none;")
        self.icon_panel.set_color(cfg["text"])

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        cfg = self.VARIANTS[self.variant]
        rect = QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)
        radius = 16.0

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)

        # Base liquid-glass gradient
        grad = QLinearGradient(0, rect.top(), 0, rect.bottom())
        top_c = cfg["hover_top"] if self._hovered else cfg["bg_top"]
        bot_c = cfg["hover_bot"] if self._hovered else cfg["bg_bot"]
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(1.0, bot_c)
        painter.fillPath(path, QBrush(grad))

        # Subtle blue hover wash on Start New Simulation
        if self.variant == "primary" and self._hovered:
            blue_wash = QLinearGradient(rect.left(), 0, rect.right(), 0)
            blue_wash.setColorAt(0.0, QColor(96, 172, 245, 56))
            blue_wash.setColorAt(0.65, QColor(72, 145, 224, 24))
            blue_wash.setColorAt(1.0, QColor(72, 145, 224, 0))
            painter.fillPath(path, QBrush(blue_wash))

        # Reddish exit hint on the right end of Exit
        if cfg["red_accent"]:
            red_alpha = 95 if self._hovered else 54
            red_grad = QLinearGradient(rect.left() + rect.width() * 0.45, 0, rect.right(), 0)
            red_grad.setColorAt(0.0, QColor(195, 58, 48, 0))
            red_grad.setColorAt(0.65, QColor(195, 58, 48, red_alpha // 2))
            red_grad.setColorAt(1.0, QColor(214, 64, 54, red_alpha))
            painter.fillPath(path, QBrush(red_grad))

        # Upper specular glass sheen
        sheen_path = QPainterPath()
        sheen_path.addRoundedRect(QRectF(4, 2, self.width() - 8, self.height() * 0.44), 14, 14)
        sheen_grad = QLinearGradient(0, 2, 0, self.height() * 0.46)
        sheen_alpha = min(255, cfg["sheen"] + (25 if self._hovered else 0))
        sheen_grad.setColorAt(0.0, QColor(255, 255, 255, sheen_alpha))
        sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillPath(sheen_path, QBrush(sheen_grad))

        # Crisp outer border + inner rim highlight
        border_c = cfg["hover_border"] if self._hovered else cfg["border"]
        painter.setPen(QPen(border_c, 1.4))
        painter.drawPath(path)

        rim_rect = QRectF(3.0, 3.0, self.width() - 6.0, self.height() - 6.0)
        rim_path = QPainterPath()
        rim_path.addRoundedRect(rim_rect, radius - 1.5, radius - 1.5)
        painter.setPen(QPen(cfg["rim"], 0.8))
        painter.drawPath(rim_path)

        painter.end()
