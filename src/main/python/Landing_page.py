import platform
if platform.system() == "Windows": import pyuac

import sys
import pyuac
import math

from mainApp import MainApp
from About_page import AboutPage
from Intro_page import IntroPage


from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QMessageBox, QGraphicsDropShadowEffect
)
from PyQt5.QtGui import QPainter, QPen, QPainterPath, QIcon, QRadialGradient
from PyQt5.QtWidgets import QGraphicsView
from PyQt5.QtGui import QFont, QPalette, QColor, QLinearGradient, QBrush
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QPointF, QRectF
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..')))
from src.main.ui.utils.LandingPageUI import IconPanel, GlassButton

# Import the module-level globals that Graphics.py uses so we can
# purge them before stashing the old MainApp window.
try:
    from python.utils.Graphics import dock_widget_lst as _dock_widget_lst, lst as _node_lst
except Exception:
    _dock_widget_lst = None
    _node_lst = None

# Keep old MainApp instances alive (hidden) so their C++ objects are never
# destroyed while something might still reference them.  This prevents the
# "wrapped C/C++ object has been deleted" crashes and the "Not responding"
# freezes caused by asynchronous deleteLater() destruction.
_stashed_windows = []

class LandingPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Chemical Simulator GUI")

        self._doodle_phase = 0.0
        self._doodles = [
            (0.08, 0.18, 24, "hex", 0.004, 8.0),
            (0.18, 0.46, 18, "flask", -0.003, 10.0),
            (0.13, 0.78, 22, "atom", 0.005, 7.0),
            (0.28, 0.12, 16, "bond", -0.004, 6.0),
            (0.32, 0.88, 20, "hex", 0.003, 9.0),
            (0.50, 0.09, 17, "bond", 0.0035, 5.0),
            (0.68, 0.14, 21, "atom", -0.004, 8.0),
            (0.86, 0.22, 26, "flask", 0.003, 10.0),
            (0.91, 0.52, 20, "hex", -0.0035, 9.0),
            (0.81, 0.78, 24, "hex", 0.004, 8.0),
            (0.69, 0.89, 18, "atom", -0.003, 7.0),
            (0.46, 0.91, 16, "bond", 0.004, 6.0),
        ]
        self._doodle_timer = QTimer(self)
        self._doodle_timer.timeout.connect(self._tick_doodles)
        self._doodle_timer.start(45)

        icon_path = os.path.join(os.path.dirname(__file__), "..", "ui", "icons", "app_icon.png")
        ico_path = os.path.join(os.path.dirname(__file__), "..", "ui", "icons", "app_icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        elif os.path.exists(ico_path):
            self.setWindowIcon(QIcon(ico_path))
        
        # Window type instead of full screen (comment down if u want full screen)
        self.resize(1280, 800)
        qr = self.frameGeometry()
        cp = QApplication.desktop().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

        # Save original window flags & geometry to restore later
        self._orig_window_flags = self.windowFlags()
        self._orig_geometry = self.geometry()

        self.main_window = None
        self.init_ui()

        # Start background preload once the window is ready
        QTimer.singleShot(500, self.preload_main_window)


    def _draw_chemistry_doodles(self, painter):
        pen = QPen(QColor(160, 190, 218, 48), 1.6)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        w, h = self.width(), self.height()

        # Top-left benzene-like hexagon
        cx, cy, r = w * 0.14, h * 0.22, 26
        poly = QPainterPath()
        for i in range(6):
            import math
            ang = math.radians(i * 60)
            px, py = cx + r * math.cos(ang), cy + r * math.sin(ang)
            if i == 0:
                poly.moveTo(px, py)
            else:
                poly.lineTo(px, py)
        poly.closeSubpath()
        painter.drawPath(poly)

        # Top-right Erlenmeyer flask outline
        fx, fy = w * 0.84, h * 0.21
        flask = QPainterPath()
        flask.moveTo(fx - 7, fy - 24); flask.lineTo(fx + 7, fy - 24)
        flask.moveTo(fx, fy - 24); flask.lineTo(fx, fy - 8)
        flask.lineTo(fx - 20, fy + 22); flask.lineTo(fx + 20, fy + 22); flask.closeSubpath()
        painter.drawPath(flask)

        # Bottom-left atom orbits
        ax, ay = w * 0.20, h * 0.72
        for rot in (0, 60, -60):
            painter.save()
            painter.translate(ax, ay)
            painter.rotate(rot)
            painter.drawEllipse(-26, -10, 52, 20)
            painter.restore()

        # Bottom-right bond pair
        bx, by = w * 0.80, h * 0.72
        painter.drawEllipse(int(bx - 16), int(by - 6), 12, 12)
        painter.drawEllipse(int(bx + 6), int(by - 6), 12, 12)
        painter.drawLine(int(bx - 4), int(by), int(bx + 6), int(by))


    def _tick_doodles(self):
        self._doodle_phase += 0.035
        self.update()

    def _draw_ambient_circles(self, painter):
        w, h = self.width(), self.height()
        r = min(w, h) * 0.25
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)

        # Left circle behind upper-middle button stack
        painter.setBrush(QBrush(QColor(255, 255, 255, 16)))
        painter.drawEllipse(QPointF(w * 0.30, h * 0.42), r, r)

        # Right circle behind lower button stack
        painter.setBrush(QBrush(QColor(160, 190, 218, 18)))
        painter.drawEllipse(QPointF(w * 0.74, h * 0.65), r * 0.96, r * 0.96)
        painter.restore()
    def _draw_chemistry_doodles(self, painter):
        import math
        if not hasattr(self, "_doodles"):
            return
        w, h = self.width(), self.height()
        painter.save()
        painter.setPen(QPen(QColor(160, 190, 218, 58), 1.6))
        painter.setBrush(Qt.NoBrush)
        for idx, (rx, ry, size, kind, speed, amp) in enumerate(self._doodles):
            phase = self._doodle_phase * (1.0 if speed >= 0 else -1.0) + idx * 0.7
            cx = w * rx + math.cos(phase) * amp
            cy = h * ry + math.sin(phase * 1.2) * amp
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(math.sin(phase * 0.6) * 14.0)
            if kind == "hex":
                path = QPainterPath()
                for i in range(6):
                    ang = math.radians(i * 60)
                    px, py = size * math.cos(ang), size * math.sin(ang)
                    path.moveTo(px, py) if i == 0 else path.lineTo(px, py)
                path.closeSubpath()
                painter.drawPath(path)
                inner = size * 0.52
                ipath = QPainterPath()
                for i in range(6):
                    ang = math.radians(i * 60 + 30)
                    px, py = inner * math.cos(ang), inner * math.sin(ang)
                    ipath.moveTo(px, py) if i == 0 else ipath.lineTo(px, py)
                ipath.closeSubpath()
                painter.drawPath(ipath)
            elif kind == "flask":
                path = QPainterPath()
                path.moveTo(-size * 0.25, -size); path.lineTo(size * 0.25, -size)
                path.moveTo(0, -size); path.lineTo(0, -size * 0.35)
                path.lineTo(-size * 0.85, size * 0.85); path.lineTo(size * 0.85, size * 0.85)
                path.closeSubpath()
                painter.drawPath(path)
            elif kind == "atom":
                for rot in (0, 60, -60):
                    painter.save()
                    painter.rotate(rot)
                    painter.drawEllipse(QPointF(0, 0), size * 1.05, size * 0.38)
                    painter.restore()
                painter.drawEllipse(QPointF(0, 0), 3.0, 3.0)
            else:
                painter.drawEllipse(QPointF(-size * 0.55, 0), size * 0.32, size * 0.32)
                painter.drawEllipse(QPointF(size * 0.55, 0), size * 0.32, size * 0.32)
                painter.drawLine(QPointF(-size * 0.23, 0), QPointF(size * 0.23, 0))
            painter.restore()
        painter.restore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        self._draw_chemistry_doodles(painter)

        # bg colour 
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0.0, QColor("#211410"))
        gradient.setColorAt(0.55, QColor("#34211B"))
        gradient.setColorAt(1.0, QColor("#493938"))
        painter.fillRect(self.rect(), QBrush(gradient))
        self._draw_ambient_circles(painter)
        self._draw_chemistry_doodles(painter)

        # grid design
        grid_pen = QPen(QColor(255, 255, 255, 10), 1, Qt.DashLine)
        painter.setPen(grid_pen)
        grid_size = 100
        for x in range(0, self.width(), grid_size):
            painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), grid_size):
            painter.drawLine(0, y, self.width(), y)

    def init_ui(self):
        #         # 🌈 Gradient Background
        # palette = QPalette()
        # gradient = QLinearGradient(0, 0, 0, self.height())
        # gradient.setColorAt(0.0, QColor("#1e3c72"))   # Deep blue
        # gradient.setColorAt(1.0, QColor("#2a5298"))   # Light blue
        # palette.setBrush(QPalette.Window, QBrush(gradient))
        # self.setAutoFillBackground(True)
        # self.setPalette(palette)


        # 🌟 Main Layout
        main_layout = QVBoxLayout()
        main_layout.setAlignment(Qt.AlignCenter)
        # added margins and spacing
        main_layout.setContentsMargins(50, 80, 50, 80)
        main_layout.setSpacing(20)
        self.setLayout(main_layout)

        # ✨ Title
        title = QLabel("Chemical Simulator GUI")
        title.setFont(QFont("Segoe UI", 54, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: white; letter-spacing: 2px; background: transparent;")
        title_shadow = QGraphicsDropShadowEffect()
        title_shadow.setBlurRadius(15)
        title_shadow.setOffset(0, 4)
        title_shadow.setColor(QColor(0, 0, 0, 180))
        title.setGraphicsEffect(title_shadow)
        main_layout.addWidget(title)

        # 🌤 Subtitle
        subtitle = QLabel("Empowering learning and research in chemical processes")
        subtitle.setFont(QFont("Segoe UI Light", 22))
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #DCE7F2; background: transparent; margin-bottom: 30px;")
        main_layout.addWidget(subtitle)

        # 🚀 Glassmorphic Buttons
        button_names = [
            ("Start New Simulation", "flask", self.start_simulation),
            ("Open Existing Project", "folder", self.open_existing_project),
            ("About", "info", self.show_about),
            ("Exit", "exit", self.close)
        ]

        for text, icon_type, action in button_names:
            btn = GlassButton(text, icon_type, self)
            main_layout.addWidget(btn, alignment=Qt.AlignHCenter)
            if icon_type == "exit":
                main_layout.addSpacing(10)
            btn.clicked.connect(action)

        # 🌿 Footer
        footer = QLabel("Open-source process simulator for education & research")
        footer.setFont(QFont("Segoe UI", 12))
        footer.setAlignment(Qt.AlignCenter)
        footer.setStyleSheet("color: #CBD5E1; background: transparent; margin-top: 40px;")
        main_layout.addWidget(footer)

        # 🌸 Fade-in Animation
        self.fade_in_animation()

    def fade_in_animation(self):
        self.setWindowOpacity(0)
        self.anim = QPropertyAnimation(self, b"windowOpacity")
        self.anim.setDuration(1500)
        self.anim.setStartValue(0)
        self.anim.setEndValue(1)
        self.anim.setEasingCurve(QEasingCurve.InOutQuad)
        self.anim.start()

    def preload_main_window(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.main_window = MainApp()
            self.main_window.hide()

            # 💡 Preload compound selector (but don’t show it yet)
            if hasattr(self.main_window, 'comp'):
                self.main_window.comp.hide()
                print("[INFO] Compound window preloaded in background.")

            print("[INFO] MainApp preloaded in background.")
        except Exception as e:
            print("[ERROR] Failed to preload MainApp or Compound window:", e)
        finally:
            QApplication.restoreOverrideCursor()


    def start_simulation(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QTimer.singleShot(100, lambda: (self.launch_main_window(), self.reset_cursor()))


    def _cleanup_main_window(self):
        """Hide the old main window and stash it so it stays alive.
        
        We intentionally do NOT call deleteLater().  Destroying a QMainWindow
        with dozens of child widgets, dock widgets, QThreads, and scene items
        triggers asynchronous C++ object destruction that races with the Qt
        event loop and causes 'Not responding' freezes or outright segfaults.
        Keeping the old window alive but hidden is safe and costs very little
        memory (users won't create hundreds of sessions).
        """
        if self.main_window is not None:
            # Clear the module-level global Graphics lists so the new
            # MainApp starts with clean state.
            try:
                if _dock_widget_lst is not None:
                    _dock_widget_lst.clear()
                if _node_lst is not None:
                    _node_lst.clear()
            except Exception:
                pass

            try:
                self.main_window.hide()
            except Exception:
                pass

            # Stash — prevent Python GC from collecting (and destroying) it
            _stashed_windows.append(self.main_window)
            self.main_window = None

    def open_existing_project(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Existing Project",
            "",
            "Project Files (*.sim);;All Files (*)"
        )

        if not file_path:
            print("[DEBUG] No file selected.")
            return

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            print(f"[DEBUG] Opening existing project from Landing Page: {file_path}")
            self._cleanup_main_window()
            self.main_window = MainApp()
            # Hide compound selector — open() will load saved compounds from file
            self.main_window.comp.hide()

            # Connect to closed signal to restore landing page
            self.main_window.closed.connect(lambda: QTimer.singleShot(0, self.restore_landing_page))

            # Open project file
            self.main_window.open(file_path)

            # --- Canvas Fit / Zoom (same logic as mainApp.open) ---
            def delayed_fit():
                try:
                    rect = self.main_window.container.graphics.scene.itemsBoundingRect()
                    if not rect.isNull():
                        gv = self.main_window.graphicsView
                        gv.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
                        gv.setDragMode(QGraphicsView.ScrollHandDrag)
                        gv.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
                        gv.fitInView(rect, Qt.KeepAspectRatio)
                        gv.centerOn(rect.center())
                        print("[DEBUG] Canvas fitted properly from Landing Page.")
                except Exception as e:
                    print(f"[DEBUG] delayed_fit error: {e}")

            QTimer.singleShot(600, delayed_fit)  # Wait for layout stabilization

            # Ensure main window is maximized and active
            self.main_window.showMaximized()
            self.main_window.activateWindow()
            self.main_window.raise_()

            # Hide landing page
            self.hide()

            print("[DEBUG] Existing project opened successfully.")

        except Exception as e:
            print(f"[DEBUG] Error in open_existing_project: {e}")
            QMessageBox.critical(self, "Error", f"Failed to open project:\n{str(e)}")

        finally:
            self.reset_cursor()

    def launch_main_window(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self._cleanup_main_window()
            self.main_window = MainApp()
            self.main_window.new_project()  # reset all components for new project

            # Connect to closed signal to restore landing page
            self.main_window.closed.connect(lambda: QTimer.singleShot(0, self.restore_landing_page))

            # Show main window maximized
            self.main_window.showMaximized()
            self.main_window.activateWindow()
            self.main_window.raise_()

            # Hide landing page
            self.hide()

            # Ensure compound selector is visible
            QTimer.singleShot(100, lambda: self.show_compound_selector())

        finally:
            self.reset_cursor()


    def show_compound_selector(self):
        if not (self.main_window and hasattr(self.main_window, 'comp')):
            return

        comp_window = self.main_window.comp
        comp_window.show()
        comp_window.raise_()
        comp_window.activateWindow()

        # === Show Intro Page overlay (same size and position) ===
        # self.intro_page = IntroPage(self.launch_compound_selector, self.cancel_intro)
        # self.intro_page.resize(comp_window.size())
        # self.intro_page.move(comp_window.pos())
        # self.intro_page.setWindowFlag(Qt.WindowStaysOnTopHint)
        # self.intro_page.setWindowModality(Qt.ApplicationModal)
        # self.intro_page.show()
        # self.intro_page.raise_()

    def launch_compound_selector(self):
        """When user clicks Next on IntroPage"""
        if hasattr(self, 'intro_page'):
            self.intro_page.close()

        if self.main_window and hasattr(self.main_window, 'comp'):
            comp_window = self.main_window.comp
            comp_window.show()
            comp_window.raise_()
            comp_window.activateWindow()

    def cancel_intro(self):
        """When user clicks Cancel on IntroPage"""
        if hasattr(self, 'intro_page'):
            self.intro_page.close()
        if self.main_window:
            self.main_window.close()
        else:
            self.restore_landing_page()


    def handle_main_close(self, event):
        """Triggered when MainApp window is closed."""
        event.accept()  # Close main window normally
        # Deferred — restore_landing_page will be called by the QTimer in closeEvent wrapper

    def fit_canvas(self):
        """Properly fit the canvas after MainApp is ready."""
        if self.main_window is None:
            return
        gv = self.main_window.graphicsView
        gv.setDragMode(QGraphicsView.ScrollHandDrag)
        gv.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        gv.fitInView(self.main_window.scene.itemsBoundingRect(), Qt.KeepAspectRatio)
        gv.centerOn(self.main_window.scene.itemsBoundingRect().center())
        self.reset_cursor()

    def closeEvent(self, event):
        # Explicitly quit the entire application when the landing page is closed
        QApplication.quit()
        event.accept()

    def restore_landing_page(self):
        # Drain the entire override cursor stack left by MainApp/Graphics/Container
        # before showing the landing page, to prevent corrupted mouse events.
        while QApplication.overrideCursor() is not None:
            QApplication.restoreOverrideCursor()

        # Safely clean up old main window using Qt event loop
        self._cleanup_main_window()

        # Show landing page (windowed)
        self.show()

        # Make sure it is active
        self.activateWindow()
        self.raise_()

    def resizeEvent(self, event):
        # """Make sure gradient background fills screen on resize."""
        # palette = QPalette()
        # gradient = QLinearGradient(0, 0, 0, self.height())
        # gradient.setColorAt(0.0, QColor("#1e3c72"))
        # gradient.setColorAt(1.0, QColor("#2a5298"))
        # palette.setBrush(QPalette.Window, QBrush(gradient))
        # self.setPalette(palette)
        super().resizeEvent(event)

    def show_about(self):
        self.about_window = QWidget()
        self.about_window.setWindowTitle("About Chemical Simulator GUI")
        self.about_window.setAttribute(Qt.WA_StyledBackground, True)
        self.about_window.setStyleSheet("QWidget { background-color: #1c1411; color: #f6ece4; }")

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.about_window.setLayout(layout)

        about_widget = AboutPage(on_close=self.about_window.close)
        from About_page import _apply_cocoa_glass_theme as _apply_about_cocoa
        _apply_about_cocoa(self.about_window)
        _apply_about_cocoa(about_widget)
        layout.addWidget(about_widget)

        self.about_window.showMaximized()

        # Smooth fade-in (matches the Landing page entrance)
        self.about_window.setWindowOpacity(0)
        self._about_anim = QPropertyAnimation(self.about_window, b"windowOpacity")
        self._about_anim.setDuration(500)
        self._about_anim.setStartValue(0)
        self._about_anim.setEndValue(1)
        self._about_anim.setEasingCurve(QEasingCurve.InOutQuad)
        self._about_anim.start()

    def reset_cursor(self):
        print("[DEBUG] reset_cursor called, overrideCursor:", QApplication.overrideCursor())
        while QApplication.overrideCursor() is not None:
            QApplication.restoreOverrideCursor()
        print("[DEBUG] cursor restored, overrideCursor now:", QApplication.overrideCursor())



def run():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = LandingPage()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    if platform.system() == "Windows":
        if not pyuac.isUserAdmin():
            pyuac.runAsAdmin()
        else:
            run()
    else:
        run()