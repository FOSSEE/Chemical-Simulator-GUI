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


class GlassButton(QPushButton):
    VARIANTS = {
        "default": {
            "bg_top": QColor(160, 190, 218, 42),
            "bg_bot": QColor(52, 33, 27, 130),
            "border": QColor(219, 234, 248, 125),
            "rim": QColor(255, 255, 255, 175),
            "hover_top": QColor(186, 212, 235, 78),
            "hover_bot": QColor(74, 49, 41, 150),
            "hover_border": QColor(240, 248, 255, 225),
            "text": QColor(244, 238, 234, 248),
            "sep": QColor(219, 234, 248, 110),
            "sheen": 64,
        },
        "primary": {
            "bg_top": QColor(160, 190, 218, 96),
            "bg_bot": QColor(52, 33, 27, 145),
            "border": QColor(235, 246, 255, 220),
            "rim": QColor(255, 255, 255, 235),
            "hover_top": QColor(196, 220, 242, 128),
            "hover_bot": QColor(68, 45, 37, 160),
            "hover_border": QColor(255, 255, 255, 250),
            "text": QColor(255, 255, 255, 255),
            "sep": QColor(235, 246, 255, 165),
            "sheen": 96,
        },
        "danger": {
            "bg_top": QColor(92, 58, 48, 72),
            "bg_bot": QColor(33, 20, 16, 155),
            "border": QColor(224, 176, 162, 120),
            "rim": QColor(250, 225, 218, 140),
            "hover_top": QColor(135, 72, 62, 105),
            "hover_bot": QColor(42, 22, 18, 170),
            "hover_border": QColor(245, 205, 194, 210),
            "text": QColor(242, 222, 216, 238),
            "sep": QColor(224, 176, 162, 95),
            "sheen": 45,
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

        # Fixed padded icon column + vertical glass divider
        icon_box = QFrame(self)
        icon_box.setFixedSize(64, 74)
        icon_box.setStyleSheet("background: transparent; border: none;")
        self._icon_label = QLabel(icon_box)
        self._icon_label.setGeometry(0, 0, 64, 74)
        self._icon_label.setAlignment(Qt.AlignCenter)
        self._set_icon_glyph()
        layout.addWidget(icon_box)

        self._divider = QFrame(self)
        self._divider.setFixedWidth(1)
        self._divider.setFixedHeight(36)
        layout.addWidget(self._divider)

        layout.addSpacing(20)

        self._text_label = QLabel(text, self)
        font = QFont("Bahnschrift", 15)
        font.setBold(False)
        font.setWeight(QFont.Normal)
        self._text_label.setFont(font)
        self._text_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._text_label.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(self._text_label, 1)

        self._apply_palette()

    def _set_icon_glyph(self):
        glyphs = {
            "flask": "⚗",
            "folder": "📁",
            "info": "ⓘ",
            "exit": "⏻",
        }
        self._icon_label.setText(glyphs.get(self.icon_type, "•"))
        f = QFont("Segoe UI Symbol", 16)
        f.setBold(False)
        self._icon_label.setFont(f)

    def _apply_palette(self):
        cfg = self.VARIANTS[self.variant]
        text_col = cfg["text"].name()
        sep_col = f"rgba({cfg['sep'].red()}, {cfg['sep'].green()}, {cfg['sep'].blue()}, {cfg['sep'].alpha()})"
        self._text_label.setStyleSheet(f"color: {text_col}; background: transparent; border: none;")
        self._icon_label.setStyleSheet(f"color: {text_col}; background: transparent; border: none;")
        self._divider.setStyleSheet(f"background: {sep_col}; border: none;")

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


class IconPanel(QFrame):
    def __init__(self, icon_type="default", size=48, parent=None):
        super().__init__(parent)
        self.icon_type = icon_type
        self.setFixedSize(size, size)
        self.setStyleSheet("background: transparent; border: none;")

        label = QLabel(self)
        label.setGeometry(0, 0, size, size)
        label.setAlignment(Qt.AlignCenter)
        glyphs = {
            "flask": "⚗",
            "folder": "📁",
            "info": "ⓘ",
            "exit": "⏻",
        }
        label.setText(glyphs.get(icon_type, "•"))
        font = QFont("Segoe UI Symbol", max(12, size // 3))
        font.setBold(False)
        label.setFont(font)
        label.setStyleSheet("color: #DCE7F2; background: transparent; border: none;")
