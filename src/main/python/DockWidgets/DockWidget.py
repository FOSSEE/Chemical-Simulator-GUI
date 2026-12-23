import os, sys

current = os.path.dirname(os.path.realpath(__file__))
parent = os.path.dirname(current)
parentPath = os.path.dirname(parent)
sys.path.append(parentPath)

from PyQt5.QtCore import *
from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.uic import loadUiType
from python.utils.ComponentSelector import *
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QThread
from python.utils.Graphics import *
from python.utils.NumberFormatting import format_result

def debug_parent_thread(widget, location):
    app = QApplication.instance()

    if app is None:
        return

    current_thread = QThread.currentThread()
    widget_thread = widget.thread()
    main_thread = app.thread()

    print(
        f"[PARENT THREAD] {location} | "
        f"Current is Main: {current_thread == main_thread} | "
        f"Widget belongs to Main: {widget_thread == main_thread} | "
        f"Current matches Widget: {current_thread == widget_thread}"
    )

PRIMARY_BUTTON_QSS = (
    "QPushButton { background: #2563EB; color: white; border: none; border-radius: 6px; padding: 6px 16px; font-weight: 600; }"
    "QPushButton:hover { background: #1D4ED8; }"
    "QPushButton:pressed { background: #1E40AF; }"
    "QPushButton:disabled { background: #94A3B8; color: #F8FAFC; }"
)
SECONDARY_BUTTON_QSS = (
    "QPushButton { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; border-radius: 5px; padding: 5px 12px; }"
    "QPushButton:hover { background: #E2E8F0; }"
    "QPushButton:disabled { color: #94A3B8; }"
)


class BaseDockWidget(QDockWidget):
    """
    Base class for all DockWidgets in the application.
    Centralizes common methods (error popups, close events, locking UI)
    and standardizes variable names across all simulation parameter docks.
    """
    def __init__(self, parent=None):
        super().__init__(parent)

        self._has_autosized = False

        # Standardized list/dict to hold all input Qt Widgets
        self.input_dict = []

        # Standardized list/dict to hold final parameter values for simulation
        self.dict = []

    def show_error(self):
        """Standard error popup for missing or invalid data."""
        QMessageBox.about(self, 'Important', "Please fill all fields with data")

    def closeEvent(self, event):
        """Standard close event that resets horizontal scrollbar on closing."""
        try:
            if hasattr(self, 'container') and self.container:
                currentVal = self.container.graphics.graphicsView.horizontalScrollBar().value()
                self.container.graphics.graphicsView.horizontalScrollBar().setValue(currentVal - 189)
        except Exception:
            pass

    def _apply_unified_button_styles(self):
        """Submit -> primary (#2563EB); Normalize/Equalize -> secondary.
        Buttons with their own stylesheet are left alone;"""
        for btn in self.findChildren(QPushButton):
            if btn.styleSheet():
                continue
            label = (btn.text() or "").strip().lower()
            if label == "submit":
                btn.setStyleSheet(PRIMARY_BUTTON_QSS)
            elif label in ("normalize", "equalize"):
                btn.setStyleSheet(SECONDARY_BUTTON_QSS)

    def showEvent(self, event):
        super().showEvent(event)

        curr_name = getattr(self, 'name', None) or getattr(
            getattr(self, 'obj', None), 'name', None
        )

        if hasattr(self, 'le_name') and curr_name:
            self.le_name.setText(curr_name)

        self.refresh_connections()
        self._apply_unified_button_styles()

        QTimer.singleShot(0, self._autosize)

    def _autosize(self):
        try:
            content = self.widget()

            if content is None:
                return

            if content.layout():
                content.layout().activate()

            content.ensurePolished()
            content.adjustSize()

            hint = content.sizeHint()

            screen = QApplication.primaryScreen().availableGeometry()

            min_w = max(250, self.minimumWidth())
            desired_w = min(
                max(min_w, hint.width() + 30),
                int(screen.width() * 0.4)
            )

            desired_h = min(
                max(200, hint.height() + 50),
                int(screen.height() * 0.85)
            )

            mw = self.parent()

            if isinstance(mw, QMainWindow) and not self.isFloating():
                mw.resizeDocks([self], [desired_w], Qt.Horizontal)
                mw.resizeDocks([self], [desired_h], Qt.Vertical)
            else:
                self.resize(desired_w, desired_h)

        except Exception as e:
            print(f"[DockWidget] Autosize failed for {self.windowTitle()}: {e}")

    def setup_connections_tab(self, node):
        """Add a Connections tab with one Upstream row per inlet and one
        Downstream row per outlet of the given NodeItem."""
        self.node_item = node
        self.connections_tab = QWidget()
        self.connections_layout = QFormLayout(self.connections_tab)

        tabs = getattr(self, 'tabWidget', None)
        if tabs is None:
            # Single-page docks (Mixer, Splitter, Flash, ...) get wrapped in a tab widget
            page = self.widget()
            if page is None:
                # Splitter and CompoundSeparator place their inputs directly on the dock
                page = QWidget()
                for child in self.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
                    if child.objectName().startswith('qt_dockwidget'):
                        continue  # the dock's own float/close buttons
                    geometry, visible = child.geometry(), child.isVisibleTo(self)
                    child.setParent(page)
                    child.setGeometry(geometry)
                    child.setVisible(visible)
            tabs = QTabWidget()
            tabs.addTab(page, "Input Data")
            self.setWidget(tabs)
        tabs.addTab(self.connections_tab, "Connections")
        tabs.currentChanged.connect(lambda _: self.refresh_connections())
        self.refresh_connections()

    def refresh_connections(self):
        layout = getattr(self, "connections_layout", None)
        node = getattr(self, "node_item", None)

        if layout is None or node is None:
            return

        while layout.rowCount():
            layout.removeRow(0)

        scene = node.scene()
        if scene is None:
            return

        is_material_stream = node.type == "MaterialStream"

        canvas_nodes = [
            item for item in scene.items()
            if hasattr(item, "input")
            and hasattr(item, "output")
            and hasattr(item, "obj")
        ]

        material_streams = [
            item for item in canvas_nodes
            if item.type == "MaterialStream"
        ]

        other_components = [
            item for item in canvas_nodes
            if item.type != "MaterialStream" and item is not node
        ]

        for label, sockets, lines_attr, peer_attr, direction in (
            ("Upstream", node.input, "in_lines", "source", "Upstream"),
            ("Downstream", node.output, "out_lines", "target", "Downstream"),
        ):
            for i, socket in enumerate(sockets, start=1):
                lines = getattr(socket, lines_attr, [])
                line = lines[0] if lines else None
                peer = getattr(line, peer_attr, None) if line else None

                connected = (
                    peer is not None
                    and getattr(peer, "parent", None) is not None
                )

                current_peer = peer.parent if connected else None

                combo = QComboBox()

                if connected:
                    combo.addItem(current_peer.name, current_peer)
                else:
                    combo.addItem("Not Connected", None)

                if is_material_stream:
                    candidates = []

                    for component in other_components:
                        if direction == "Upstream":
                            # Component output -> MaterialStream input
                            has_free_socket = any(
                                not s.out_lines for s in component.output
                            )
                        else:
                            # MaterialStream output -> Component input
                            has_free_socket = any(
                                not s.in_lines for s in component.input
                            )

                        if has_free_socket:
                            candidates.append(component)

                    candidates.sort(key=lambda item: item.name.lower())

                else:
                    ms_side = "output" if direction == "Upstream" else "input"

                    candidates = [
                        ms for ms in material_streams
                        if ms is current_peer
                        or not self.is_material_stream_side_in_use(ms, ms_side)
                    ]

                    candidates.sort(key=lambda item: item.name.lower())

                for candidate in candidates:
                    if candidate is not current_peer:
                        combo.addItem(candidate.name, candidate)

                combo.setEnabled(not bool(lines))

                combo.activated.connect(
                    lambda index, d=direction, s=socket, c=combo:
                        self.connect_material_stream(
                            d, s, c.itemData(index)
                        )
                        if c.itemData(index) is not None else None
                )

                btn = QPushButton("Disconnect")
                btn.setMinimumWidth(88)
                btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                btn.setEnabled(connected)

                btn.clicked.connect(
                    lambda _, l=line:
                        QTimer.singleShot(
                            0,
                            lambda: self.disconnect_line(l)
                        ) if l is not None else None
                )

                combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                row = QHBoxLayout()
                row.setContentsMargins(0, 2, 4, 2)
                row.setSpacing(6)
                row.addWidget(combo, 1)
                row.addWidget(btn, 0)

                layout.addRow(f"{label} {i}:", row)

    def disconnect_line(self, line):
        """Disconnect a connection through the container's deletion workflow."""
        if self.container is not None and line is not None:
            self.container.delete([line])

    def is_material_stream_side_in_use(self, ms_node, side, except_line=None):
        """Check only the requested MaterialStream side."""
        if side == "input":
            sockets = getattr(ms_node, "input", [])
            lines_attr = "in_lines"
        else:
            sockets = getattr(ms_node, "output", [])
            lines_attr = "out_lines"

        return any(
            line is not except_line
            for socket in sockets
            for line in getattr(socket, lines_attr, [])
        )


    def connect_material_stream(self, direction, component_socket, selected_node):
        """
        Connect MaterialStreams and unit operations using NodeLine
        and the normal model connection mechanism.
        """
        from python.utils.Graphics import NodeLine

        if selected_node is None:
            return

        current_node = self.node_item

        if current_node is None:
            return

        is_material_stream = current_node.type == "MaterialStream"

        if is_material_stream:
            if selected_node.type == "MaterialStream":
                return
        else:
            if selected_node.type != "MaterialStream":
                return

        scene = current_node.scene()

        if scene is None or selected_node.scene() is not scene:
            QMessageBox.warning(
                self,
                "Connection Error",
                "Selected component is not present on the current canvas."
            )
            return

        if is_material_stream:
            # Check only the side being connected.
            ms_side = "input" if direction == "Upstream" else "output"

            if self.is_material_stream_side_in_use(current_node, ms_side):
                QMessageBox.warning(
                    self,
                    "MaterialStream Unavailable",
                    f"{current_node.name} {ms_side} is already connected."
                )
                return

            if direction == "Upstream":
                # Selected component output -> Current MS input
                if component_socket.type != "in" or component_socket.in_lines:
                    return

                source = next(
                    (s for s in selected_node.output if not s.out_lines),
                    None
                )
                target = component_socket

            else:
                # Current MS output -> Selected component input
                if component_socket.type != "op" or component_socket.out_lines:
                    return

                source = component_socket
                target = next(
                    (s for s in selected_node.input if not s.in_lines),
                    None
                )

        else:
            # Check only the selected MaterialStream side.
            ms_side = "output" if direction == "Upstream" else "input"

            if self.is_material_stream_side_in_use(selected_node, ms_side):
                QMessageBox.warning(
                    self,
                    "MaterialStream Unavailable",
                    f"{selected_node.name} {ms_side} is already connected."
                )
                return

            if direction == "Upstream":
                # Selected MS output -> Current component input
                if component_socket.type != "in" or component_socket.in_lines:
                    return

                source = next(
                    (s for s in selected_node.output if not s.out_lines),
                    None
                )
                target = component_socket

            else:
                # Current component output -> Selected MS input
                if component_socket.type != "op" or component_socket.out_lines:
                    return

                source = component_socket
                target = next(
                    (s for s in selected_node.input if not s.in_lines),
                    None
                )

        if source is None or target is None:
            QMessageBox.warning(
                self,
                "Connection Error",
                "No available socket found for this connection."
            )
            return

        try:
            line = NodeLine(
                source.get_center(),
                target.get_center(),
                "op"
            )

            # Follow the same sequence as normal canvas connections.
            source.out_lines.append(line)
            scene.addItem(line)

            line.source = source
            line.target = target

            target.in_lines.append(line)

            # Rebuild the path after both endpoints are assigned.
            line.pointB = target.get_center()

            stream_types = ["MaterialStream", "EngStm"]

            if source.parent.obj.type not in stream_types:
                source.parent.obj.add_connection(
                    0, source.id, target.parent.obj
                )

            if target.parent.obj.type not in stream_types:
                target.parent.obj.add_connection(
                    1, target.id, source.parent.obj
                )

            for endpoint in (source, target):
                endpoint_node = endpoint.parent

                if endpoint_node.obj.type not in stream_types:
                    endpoint_node.simulation_valid = False

            container = getattr(current_node, "container", None)

            if container is not None:
                if hasattr(container, "invalidate_simulation_state"):
                    container.invalidate_simulation_state()

                if hasattr(container, "graphics"):
                    container.graphics.push_snapshot()

            target_node = target.parent
            source_node = source.parent

            if (
                target_node.obj.type == "Splitter"
                and hasattr(target_node.dock_widget, "auto_distribute_from_input")
            ):
                target_node.dock_widget.auto_distribute_from_input()

            if (
                source_node.obj.type == "Splitter"
                and hasattr(source_node.dock_widget, "update_connected_component_names")
            ):
                QTimer.singleShot(
                    0,
                    source_node.dock_widget.update_connected_component_names
                )

            # Refresh both property windows after connection.
            for endpoint_node in (source_node, target_node):
                dock = getattr(endpoint_node, "dock_widget", None)
                if dock and hasattr(dock, "refresh_connections"):
                    QTimer.singleShot(0, dock.refresh_connections)

        except Exception as e:
            print("[DEBUG] Dropdown connection failed:", e)

            QMessageBox.warning(
                self,
                "Connection Error",
                f"Could not create connection.\n{str(e)}"
            )

    def setup_name_editor(self):
        """
        Creates and returns a QWidget containing the Name editor layout:
            Name: [ Component Name ] [OK]
        Sets up self.name_widget, self.le_name, and self.btn_name.
        """
        if hasattr(self, 'name_widget') and self.name_widget is not None:
            return self.name_widget

        self.name_widget = QWidget(self)
        layout = QHBoxLayout(self.name_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.lbl_name = QLabel("Name: ", self.name_widget)
        self.lbl_name.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        initial_name = getattr(self, 'name', None) or getattr(getattr(self, 'obj', None), 'name', '')
        self.le_name = QLineEdit(str(initial_name), self.name_widget)
        self.le_name.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.btn_name = QPushButton("OK", self.name_widget)
        self.btn_name.setFixedWidth(50)

        layout.addWidget(self.lbl_name)
        layout.addWidget(self.le_name)
        layout.addWidget(self.btn_name)

        self.btn_name.clicked.connect(self.rename_component)
        self.le_name.returnPressed.connect(self.rename_component)

        return self.name_widget

    def get_node_item(self):
        """Find the corresponding NodeItem on the canvas."""
        if hasattr(self, 'node_item') and self.node_item:
            return self.node_item

        try:
            from python.utils.Graphics import lst
            for item in lst:
                if getattr(item, 'dock_widget', None) is self or (hasattr(self, 'obj') and getattr(item, 'obj', None) is self.obj):
                    self.node_item = item
                    return item
        except Exception:
            pass

        if hasattr(self, 'container') and self.container and hasattr(self.container, 'graphics') and hasattr(self.container.graphics, 'scene'):
            try:
                for item in self.container.graphics.scene.items():
                    if getattr(item, 'dock_widget', None) is self or (hasattr(self, 'obj') and getattr(item, 'obj', None) is self.obj):
                        self.node_item = item
                        return item
            except Exception:
                pass

        return None

    def rename_component(self):
        """
        Renames the component to the text in self.le_name.
        Validates the new name, updates model object, dock widget,
        canvas NodeItem, results, and pushes an undo snapshot.
        """
        old_name = getattr(self, 'name', None) or (self.obj.name if hasattr(self, 'obj') and self.obj else "")
        if not hasattr(self, 'le_name'):
            return True

        new_name = self.le_name.text().strip()

        # If name hasn't changed, nothing to do
        if new_name == old_name:
            return True

        # Validation 1: cannot be empty
        if not new_name:
            QMessageBox.warning(self, "Invalid Name", "Component name cannot be empty.")
            self.le_name.setText(old_name)
            return False

        # Validation 2: valid OpenModelica / Python identifier
        import re
        if not re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', new_name):
            QMessageBox.warning(
                self,
                "Invalid Name",
                "Component name must start with a letter or underscore and contain only alphanumeric characters or underscores."
            )
            self.le_name.setText(old_name)
            return False

        # Validation 3: uniqueness check
        existing_names = set()
        if hasattr(self, 'container') and self.container:
            for op in getattr(self.container, 'unit_operations', []):
                if op is not getattr(self, 'obj', None):
                    existing_names.add(getattr(op, 'name', ''))

        try:
            from python.utils.Graphics import lst
            for item in lst:
                if hasattr(item, 'obj') and item.obj is not getattr(self, 'obj', None):
                    existing_names.add(getattr(item, 'name', ''))
        except Exception:
            pass

        if new_name in existing_names:
            QMessageBox.warning(
                self,
                "Duplicate Name",
                f"A component named '{new_name}' already exists. Please choose a different name."
            )
            self.le_name.setText(old_name)
            return False

        # 1. Update Model object
        if hasattr(self, 'obj') and self.obj:
            self.obj.name = new_name
            if hasattr(self.obj, 'EngStms') and hasattr(self.obj.EngStms, 'name'):
                self.obj.EngStms.name = 'EngStm' + new_name
            if hasattr(self.obj, 'EngStm1') and hasattr(self.obj.EngStm1, 'name'):
                self.obj.EngStm1.name = 'EngStm1' + new_name
            if hasattr(self.obj, 'EngStm2') and hasattr(self.obj.EngStm2, 'name'):
                self.obj.EngStm2.name = 'EngStm2' + new_name

        # 2. Update DockWidget attributes and title
        self.name = new_name
        self.setWindowTitle(new_name)
        self.le_name.setText(new_name)

        # 3. Update Canvas NodeItem
        node_item = self.get_node_item()
        if node_item is not None:
            node_item.name = new_name
            if hasattr(node_item, 'text') and node_item.text:
                node_item.text.setPlainText(new_name)
            if hasattr(node_item, 'update_tooltip'):
                node_item.update_tooltip()

        # 4. Update simulation results headers if results already exist
        if hasattr(self, 'container') and self.container and getattr(self.container, 'result', None):
            res = self.container.result
            if isinstance(res, (list, tuple)) and len(res) > 0 and isinstance(res[0], list):
                old_prefix = f"{old_name}."
                new_prefix = f"{new_name}."
                res[0] = [
                    (new_prefix + col[len(old_prefix):]) if col.startswith(old_prefix) else col
                    for col in res[0]
                ]
            if hasattr(self, 'results_category'):
                try:
                    self.results_category(new_name)
                except Exception:
                    pass

        # Also update result_data on flowsheet if present
        if hasattr(self, 'container') and self.container and hasattr(self.container, 'flowsheet'):
            fs_res = getattr(self.container.flowsheet, 'result_data', None)
            if isinstance(fs_res, (list, tuple)) and len(fs_res) > 0 and isinstance(fs_res[0], list):
                old_prefix = f"{old_name}."
                new_prefix = f"{new_name}."
                fs_res[0] = [
                    (new_prefix + col[len(old_prefix):]) if col.startswith(old_prefix) else col
                    for col in fs_res[0]
                ]

        # 5. Push Undo snapshot
        if hasattr(self, 'container') and self.container and hasattr(self.container, 'graphics'):
            try:
                self.container.graphics.push_snapshot()
            except Exception as e:
                print(f"[DEBUG] rename push_snapshot failed: {e}")

        return True

    def check_and_rename_if_needed(self):
        """Helper to sync name from line edit if modified before submit."""
        if hasattr(self, 'le_name') and hasattr(self, 'name'):
            current_text = self.le_name.text().strip()
            if current_text and current_text != self.name:
                return self.rename_component()
        return True

    def set_read_only(self, readonly):
        """Toggle read-only state on all input controls of a dock widget."""
        # --- 1. input_dict (dict or list) ---
        input_dict = getattr(self, 'input_dict', getattr(self, 'input_dict', {}))
        widgets = input_dict.values() if isinstance(input_dict, dict) else input_dict

        for widget in widgets:
            if isinstance(widget, QLineEdit):
                widget.setDisabled(readonly)
            elif isinstance(widget, (QComboBox, QCheckBox, QRadioButton)):
                widget.setDisabled(readonly)

        # --- 2. Extra QLineEdit lists (e.g. x_pclist in MaterialStream) ---
        for le in getattr(self, 'x_pclist', []):
            if isinstance(le, QLineEdit):
                le.setDisabled(readonly)

        # --- 3. Common buttons, line edits, and combo boxes ---
        for attr in ('btn', 'pushButton_2', 'btn_normalize', 'btn_equalize',
                     'comboBox', 'cbTP', 'le_name', 'btn_name'):
            w = getattr(self, attr, None)
            if w is not None:
                w.setDisabled(readonly)

        # --- 4. Dynamically-added Submit button (CompoundSeparator) ---
        if hasattr(self, 'calculationGroupBox'):
            grid = getattr(self, 'gridLayout', None)
            if grid:
                for i in range(grid.count()):
                    item = grid.itemAt(i)
                    if item and isinstance(item.widget(), QPushButton):
                        item.widget().setDisabled(readonly)

    def clear_results(self):
        """Clear the default table widget."""
        if hasattr(self, 'tableWidget'):
            self.tableWidget.setRowCount(0)

    @staticmethod
    def show_result(lst):
        """Iterate over all dock widgets and request them to populate results."""
        for dock_widget in lst:
            try:
                # Most subclasses implement results_category(name)
                dock_widget.results_category(dock_widget.name)
            except AttributeError:
                pass

ui_dialog,_ = loadUiType(parentPath+'/ui/DockWidgets/DockWidget.ui')

class DockWidget(BaseDockWidget,ui_dialog):

    def __init__(self,name,comptype,obj,container, parent=None):
        BaseDockWidget.__init__(self,parent)
        self.name=name
        self.obj=obj
        self.type = comptype
        self.container = container
        self.setupUi(self)
        self.setWindowTitle(obj.name)

        # --- Make dock content resizable ---
        # The .ui file uses absolute positioning; wrap content in a layout
        # so child widgets stretch when the dock is resized or floated.
        content = self.widget()
        if content is not None and content.layout() is None:
            layout = QVBoxLayout(content)
            layout.setContentsMargins(4, 4, 4, 4)
            # Re-parent the tabWidget into the layout
            if hasattr(self, 'tabWidget'):
                debug_parent_thread(self.tabWidget, "DockWidget.py - tabWidget")
                self.tabWidget.setParent(None) # detach from absolute position
                layout.addWidget(self.tabWidget)
            content.setLayout(layout)

        # Fix Input Data tab: re-layout groupBox, groupBox_2, pushButton_2
        # which also use absolute positioning in the .ui file
        if hasattr(self, 'tab') and self.tab.layout() is None:
            tab_layout = QVBoxLayout(self.tab)
            tab_layout.setContentsMargins(6, 6, 6, 6)
            tab_layout.setSpacing(8)
            tab_layout.addWidget(self.setup_name_editor())
            if hasattr(self, 'groupBox'):
                self.groupBox.setParent(None)
                self.groupBox.setSizePolicy(
                    QSizePolicy.Expanding,
                    QSizePolicy.Fixed
                )
                self.groupBox.setMinimumSize(0, 0)
                tab_layout.addWidget(self.groupBox)
            if hasattr(self, 'groupBox_2'):
                self.groupBox_2.setParent(None)
                self.groupBox_2.setSizePolicy(
                    QSizePolicy.Expanding,
                    QSizePolicy.Fixed
                )
                self.groupBox_2.setMinimumSize(0, 0)
                tab_layout.addWidget(self.groupBox_2)
            if hasattr(self, 'pushButton_2'):
                self.pushButton_2.setParent(None)
                tab_layout.addWidget(self.pushButton_2)
            self.tab.setLayout(tab_layout)
            tab_layout.addStretch(1)
        elif hasattr(self, 'tab') and self.tab.layout() is not None:
            self.tab.layout().insertWidget(0, self.setup_name_editor())

        # Allow free resizing when docked or floating
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(250, 200)

        self.input_dict = {}
        self.modes()
        self.comboBox.currentIndexChanged.connect(self.mode_selection)

        #print("constructor ", self.input_dict)
        self.pushButton_2.clicked.connect(self.param)

        self.dict = {}          # a dictionary
        self.container = container

    # input data tab
    def modes(self):
        modes_list = self.obj.modes_list
        if(modes_list):
            for j in modes_list:
                self.comboBox.addItem(str(self.obj.variables[j]['name']))
            if self.obj.mode in self.obj.variables:
                self.comboBox.setCurrentText(self.obj.variables[self.obj.mode]['name'])
            else:
                self.comboBox.setCurrentIndex(0)
            self.mode_selection()
        else:
            self.comboBox.setDisabled(True)
            self.input_dict= {}
            self.input_dict = self.obj.param_getter()
            self.input_params_list()

    def mode_selection(self):
        self.input_dict= {}
        for i in reversed(range(self.formLayout.count())):
            self.formLayout.removeRow(i)
        #print(self.comboBox.currentText())
        for i in self.obj.variables:
            if self.obj.variables[i]['name'] == self.comboBox.currentText():
                currentText = i
                break
        self.input_dict = self.obj.param_getter(currentText)
        #print('mode selection ', self.input_dict)
        self.input_params_list()


    def input_params_list(self):
        try:
            for c, i in enumerate(self.input_dict):
                if i is None:
                    continue

                value = self.obj.variables[i]['value']

                # Replace None with 1 in both GUI and model object
                if value is None:
                    value = 1
                    self.obj.variables[i]['value'] = value

                l = QLineEdit(str(value))
                l.setFixedWidth(80)

                lay = QGridLayout()
                lay.addWidget(
                    QLabel(self.obj.variables[i]['name'] + ":"),
                    0, 0, alignment=Qt.AlignLeft
                )
                lay.addWidget(l, 0, 1, alignment=Qt.AlignCenter)
                lay.addWidget(
                    QLabel(self.obj.variables[i]['unit']),
                    0, 2, alignment=Qt.AlignLeft
                )

                self.formLayout.addRow(lay)
                self.input_dict[i] = l

        except Exception as e:
            print(f"[UI] Submit failed for {self.name}: {e}")
            print(e)


    def param(self):
        try:
            if hasattr(self, 'check_and_rename_if_needed'):
                if not self.check_and_rename_if_needed():
                    return
            self.dict = {}
            #print("param.input_dict ", self.input_dict)
            for i in self.input_dict:
                if (self.input_dict[i] == None):
                    continue
                else:
                    #print(self.input_dict[i], i, self.obj.type)
                    value = self.input_dict[i].text().strip()

                    if value:
                        self.dict[i] = value
                    else:
                        self.show_error()
                        return

            #print("param ", self.dict)
            self.obj.param_setter(self.dict)
            print(f"[UI] Submit successful for {self.name}")

            for i in self.container.graphics.graphicsView.items():
                try:
                    if(i.name == self.name):
                        i.update_tooltip()
                except:
                    pass
            if(self.isVisible()):
                #added try block to safely handle the errors
                try:
                    currentVal = self.container.graphics.graphicsView.horizontalScrollBar().value()
                    self.container.graphics.graphicsView.horizontalScrollBar().setValue(currentVal-189)
                except Exception:
                    pass
            self.hide()

        except Exception as e:
            print(f"[UI] Submit failed for {self.name}: {e}")
            print(e)

    # moved the function to BaseDockWidget class
    # result data tab
    def results_category(self,name):
        flag = True
        try:
            #print("Under result category name ", name)
            result=self.container.result
            obj = self.container.fetch_object(name)
            self.tableWidget.setRowCount(0)
            variKeys = list(obj.variables.keys())
            #print(variKeys)
            for i, val in enumerate(variKeys):
                propertyname = name + '.' + val
                #print(i,val, propertyname)
                if propertyname in result[0]:
                    ind = result[0].index(propertyname)
                    resultval = str(result[-1][ind])
                    #print("######Resultsfetch####",val,resultval)
                    rowPosition = self.tableWidget.rowCount()
                    self.tableWidget.insertRow(rowPosition)
                    self.tableWidget.setItem(rowPosition , 0, QTableWidgetItem(obj.variables[val]['name']))
                    self.tableWidget.setItem(
                        rowPosition,
                        1,
                        QTableWidgetItem(format_result(resultval))
                    )
                    self.tableWidget.setItem(rowPosition , 2, QTableWidgetItem(obj.variables[val]['unit']))
                    self.tableWidget.resizeColumnsToContents()

                    # Updating result in class
                    obj.variables[val]['value'] = resultval
                    # try:
                    #     if obj.type == "Heater":
                    #         print(obj.variables[val]['name'] + str(obj.variables[val]['value']))
                    # except Exception as e:
                    #     print(e)



        except Exception as e:
            print(f"[UI] Submit failed for {self.name}: {e}")
            print(e)
            # moved the function to BaseDockWidget classf.setMinimumSize(250, 200)

def style_dock_buttons(dock_widget):
    if dock_widget is None:
        return
    if "distillation" in dock_widget.__class__.__name__.lower():
        return
    try:
        from PyQt5.QtWidgets import QPushButton
    except Exception:
        return
    for attr in ("btn", "submit_btn", "pushButton_2"):
        w = getattr(dock_widget, attr, None)
        if isinstance(w, QPushButton):
            w.setStyleSheet('QPushButton {  background-color: #2563EB;  color: #FFFFFF;  border: none;  border-radius: 6px;  padding: 6px 18px;  font-weight: 600;}QPushButton:hover { background-color: #1D4ED8; }QPushButton:pressed { background-color: #1E40AF; }QPushButton:disabled { background-color: #94A3B8; color: #F8FAFC; }')
    for w in dock_widget.findChildren(QPushButton):
        label = (w.text() or "").strip().lower()
        if label == "submit":
            w.setStyleSheet('QPushButton {  background-color: #2563EB;  color: #FFFFFF;  border: none;  border-radius: 6px;  padding: 6px 18px;  font-weight: 600;}QPushButton:hover { background-color: #1D4ED8; }QPushButton:pressed { background-color: #1E40AF; }QPushButton:disabled { background-color: #94A3B8; color: #F8FAFC; }')
        elif label in ("equalize", "normalize"):
            w.setStyleSheet('QPushButton {  background-color: #FFFFFF;  color: #1E293B;  border: 1px solid #CBD5E1;  border-radius: 6px;  padding: 6px 14px;  font-weight: 500;}QPushButton:hover { background-color: #F1F5F9; }')
