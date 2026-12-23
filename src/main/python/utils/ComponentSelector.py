
def _format_compound_name_display(name: str) -> str:
    special = {
        "carbontetrachloride": "Carbon tetrachloride",
        "carbonmonoxide": "Carbon monoxide",
        "carbondioxide": "Carbon dioxide",
    }
    key = (name or "").strip().lower()
    if key in special:
        return special[key]
    return name

def _format_formula_display(formula: str) -> str:
    special = {
        "hoh": "H2O",
        "oco": "CO2",
        "brbr": "Br2",
    }
    key = (formula or "").strip().lower()
    return special.get(key, formula)

from PyQt5.QtCore import QThread, pyqtSignal, Qt, QStringListModel, QRect, QPoint, QSize
from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.uic import loadUiType
import os, sys
import pandas as pd

current = os.path.dirname(os.path.realpath(__file__))
parent = os.path.dirname(current)
parentPath = os.path.dirname(parent)
sys.path.append(parent)

from Simulator.Databases.Databases import ChemsepDatabase
ui_dialog, _ = loadUiType(parentPath + '/ui/utils/ComponentSelector.ui')

compound_selected = []  # list storing selected components


# ----------------------------
# Background Loader Thread
# ----------------------------
class CompoundLoader(QThread):
    data_loaded = pyqtSignal(list)

    def __init__(self, instance_list):
        super().__init__()
        self.instance_list = instance_list

    def run(self):
        compounds_data = []
        dict1 = {}
        lines = []

        for i in self.instance_list:
            x = i.get_comp_name_list()
            dict1[i] = x
            lines += x

        for comp in lines:
            obj = None
            for ele in dict1:
                if comp in dict1[ele]:
                    obj = ele
                    break
            if obj is None:
                continue

            try:
                comp_clean = comp.replace('(' + obj.name + ')', '')
                compounds_data.append({
                    "Name": comp_clean,
                    "CAS": obj.get_value(comp_clean, "CAS"),
                    "Formula": obj.get_value(comp_clean, "StructureFormula"),
                    "MW": obj.get_value(comp_clean, "MolecularWeight")
                })
            except Exception:
                pass

        self.data_loaded.emit(compounds_data)


# ----------------------------
# Main Dialog
# ----------------------------

# --- SECTION_2_2_SELECTOR_POLISH ---
def _format_formula_display(formula: str) -> str:
    special = {
        "hoh": "H2O",
        "oco": "CO2",
        "brbr": "Br2",
        "hsh": "H2S",
    }
    raw = (formula or "").strip()
    return special.get(raw.lower(), raw)


class _FlowLayout(QLayout):
    def __init__(self, parent=None, margin=4, hspacing=6, vspacing=6):
        super().__init__(parent)
        self._items = []
        self._hspacing = hspacing
        self._vspacing = vspacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect, test_only):
        m = self.contentsMargins()
        effective = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = effective.x()
        y = effective.y()
        line_height = 0
        for item in self._items:
            w = item.widget()
            space_x = self._hspacing
            space_y = self._vspacing
            if w is not None:
                style = w.style()
                space_x += style.layoutSpacing(QSizePolicy.PushButton, QSizePolicy.PushButton, Qt.Horizontal)
                space_y += style.layoutSpacing(QSizePolicy.PushButton, QSizePolicy.PushButton, Qt.Vertical)
            next_x = x + item.sizeHint().width() + space_x
            if next_x - space_x > effective.right() and line_height > 0:
                x = effective.x()
                y = y + line_height + space_y
                next_x = x + item.sizeHint().width() + space_x
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), item.sizeHint()))
            x = next_x
            line_height = max(line_height, item.sizeHint().height())
        return y + line_height - rect.y() + m.bottom()


class ComponentSelector(QDialog, ui_dialog):
    # will change the compound dynamically to the selected compounds box
    compounds_changed = pyqtSignal()
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setupUi(self)
        self.resize(1100, 700)

        # --- Initialize core data structures ---
        self.compound_map = {}          # ✅ fix for missing attribute
        self.compounds_data = []        
        self.filtered_data = []
        self.selected_names_set = set()
        self.selected_names_list = []

        # --- Show temporary loading message ---
        self.tableWidget.setRowCount(1)
        self.tableWidget.setColumnCount(1)
        self.tableWidget.setHorizontalHeaderLabels(["Loading..."])
        self.tableWidget.setItem(0, 0, QTableWidgetItem("Loading compounds... please wait"))

        # --- Start background loader ---
        self.loader = CompoundLoader([ChemsepDatabase()])
        self.loader.data_loaded.connect(self.on_data_loaded)
        self.loader.start()

        # --- Find "Added Compounds" QLineEdit safely ---
        self.added_lineedit = getattr(self, 'lineEdit_2', None)
        if self.added_lineedit is None:
            for child in self.findChildren(QLineEdit):
                n = child.objectName().lower()
                if 'add' in n or 'compound' in n or 'selected' in n:
                    self.added_lineedit = child
                    break

        # --- Connect UI signals ---
        self.pushButton.clicked.connect(self.accept)
        self.pushButton_2.clicked.connect(self.cancel)
        self.lineEdit.textChanged.connect(self.filter_table)

        self._init_selector_ux_polish()



    # ----------------------------
    # Data Loaded (async callback)
    # ----------------------------
    def on_data_loaded(self, compounds_data):
        self.compounds_data = compounds_data
        self.compound_map = {c['Name']: c for c in compounds_data}

        # setup completer
        self.model = QStringListModel([c["Name"] for c in compounds_data])
        self.completer = QCompleter(self.model)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.lineEdit.setCompleter(self.completer)
        self.completer.activated[str].connect(self.on_completer_selected)

        # setup table
        self.tableWidget.setColumnCount(5)
        self.tableWidget.setHorizontalHeaderLabels(
            ["Select", "Name", "CAS", "Molecular Formula", "Molecular Weight"]
        )
        hdr = self.tableWidget.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Fixed)
        self.tableWidget.setColumnWidth(0, 74)
        for col in range(1, 5):
            hdr.setSectionResizeMode(col, QHeaderView.Stretch)

        # populate table
        self.filtered_data = compounds_data[:]
        self.sync_state()

    # ----------------------------
    # Table Management
    # ----------------------------
    def load_table(self):
        self.tableWidget.setRowCount(0)
        for comp in self.filtered_data:
            row_dict = {
                "Name": comp["Name"],
                "CAS": comp["CAS"],
                "Molecular Formula": comp["Formula"],
                "Molecular Weight": comp["MW"]
            }
            self.add_to_table(row_dict)

    def add_to_table(self, a):
        try:
            name = str(a.get('Name', ''))
            row_position = self.tableWidget.rowCount()
            self.tableWidget.insertRow(row_position)

            checkbox = QCheckBox()
            checkbox.setChecked(name in self.selected_names_set)
            checkbox.stateChanged.connect(lambda state, nm=name: self.on_checkbox_state_changed(nm, state))

            container = QWidget()
            lay = QHBoxLayout(container)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setAlignment(Qt.AlignCenter)
            lay.addWidget(checkbox)
            self.tableWidget.setCellWidget(row_position, 0, container)

            self.tableWidget.setItem(row_position, 1, QTableWidgetItem(_format_compound_name_display(name)))
            self.tableWidget.setItem(row_position, 2, QTableWidgetItem(str(a.get('CAS', ''))))
            self.tableWidget.setItem(row_position, 3, QTableWidgetItem(_format_formula_display(str(a.get('Molecular Formula', '')))))
            self.tableWidget.setItem(row_position, 4, QTableWidgetItem(str(a.get('Molecular Weight', ''))))
        except Exception as e:
            print("add_to_table error:", e)

    # ----------------------------
    # Search & Filtering
    # ----------------------------
    def filter_table(self):
        text = self.lineEdit.text().lower()
        self.filtered_data = [
            c for c in self.compounds_data
            if text in c["Name"].lower()
            or text in c["CAS"].lower()
            or text in c["Formula"].lower()
        ]
        self.load_table()

    def on_completer_selected(self, text):
        self.lineEdit.setText(text)
        self.filter_table()

    # ----------------------------
    # Checkbox Management
    # ----------------------------
    def on_checkbox_state_changed(self, name, state):
        if state == Qt.Checked:
            if name not in self.selected_names_set:
                self.selected_names_set.add(name)
                self.selected_names_list.append(name)
        else:
            if name in self.selected_names_set:
                self.selected_names_set.remove(name)
                try:
                    self.selected_names_list.remove(name)
                except ValueError:
                    pass
        self.update_added_compounds()
        self.compounds_changed.emit()

    def update_added_compounds(self):
        text = ", ".join(self.selected_names_list)
        if self.added_lineedit:
            self.added_lineedit.setText(text)
        self._rebuild_chips()
        self._update_add_button_state()

    # ----------------------------
    # Get / Set Selection
    # ----------------------------
    def get_selected_compounds(self):
        selected = []
        for name in self.selected_names_list:
            data = self.compound_map.get(name)
            if data:
                selected.append({
                    "Name": data["Name"],
                    "CAS": data.get("CAS", ""),
                    "Formula": data.get("Formula", ""),
                    "MW": data.get("MW", "")
                })
        return selected

    def set_compounds(self, compounds):
        self.selected_names_set.clear()
        self.selected_names_list.clear()
        for name in compounds:
            if name in self.compound_map:
                self.selected_names_set.add(name)
                self.selected_names_list.append(name)
        self.update_added_compounds()
        self.load_table()

    def sync_state(self):
        current_names = [n.replace('(chemsep)', '') for n in compound_selected]
        self.set_compounds(current_names)

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, 'compounds_data') and self.compounds_data:
            self.sync_state()

    # ----------------------------
    # OK / Cancel Handling
    # ----------------------------

    def get_compounds(self):
        """
        Returns the list of selected compounds.
        This is used by the simulator when generating .mo file.
        """
        try:
            return compound_selected
        except Exception as e:
            print(f"[DEBUG] get_compounds() error: {e}")
            return []

    def accept(self):
        compound_selected.clear()
        for name in self.selected_names_list:
            stored_name = name + '(chemsep)'
            compound_selected.append(stored_name)
        super().accept()

    def cancel(self):
        self.reject()

    def is_compound_selected(self):
        return bool(compound_selected)

    def _detach_from_any_layout(self, widget):
        if widget is None:
            return
        # Walk all layouts in the dialog and remove widget/layout items
        layouts = [self.layout()] + list(self.findChildren(QLayout))
        for lay in layouts:
            if lay is None:
                continue
            for i in reversed(range(lay.count())):
                item = lay.itemAt(i)
                if item is None:
                    continue
                if item.widget() is widget:
                    lay.takeAt(i)
                elif item.layout() is not None:
                    sub = item.layout()
                    for j in reversed(range(sub.count())):
                        sub_item = sub.itemAt(j)
                        if sub_item is not None and sub_item.widget() is widget:
                            sub.takeAt(j)
        widget.setParent(self)
        widget.setMinimumSize(0, 0)
        widget.setMaximumSize(16777215, 16777215)
        widget.show()

    def _init_selector_ux_polish(self):
        # Normalize labels to "Search for compounds:"
        for lbl in self.findChildren(QLabel):
            txt = lbl.text()
            if "search for compounds" in txt.lower():
                lbl.setText("Search for compounds:")

        # Search input placeholder + clear button
        self.lineEdit.setPlaceholderText("Search by name, CAS, or formula...")
        if hasattr(self.lineEdit, "setClearButtonEnabled"):
            self.lineEdit.setClearButtonEnabled(True)

        # Hide legacy flat Added Compounds line edit in favor of chip strip
        if self.added_lineedit is not None:
            self.added_lineedit.hide()

        # Ensure main dialog layout is a vertical stack so bottom sections never overlap top widgets
        main_layout = self.layout()
        if not isinstance(main_layout, QVBoxLayout):
            existing_children = [w for w in (self.lineEdit, self.tableWidget) if w is not None]
            new_vbox = QVBoxLayout(self)
            new_vbox.setContentsMargins(14, 12, 14, 12)
            new_vbox.setSpacing(8)
            for w in existing_children:
                self._detach_from_any_layout(w)
                new_vbox.addWidget(w)
            main_layout = new_vbox
        else:
            main_layout.setContentsMargins(14, 12, 14, 12)
            main_layout.setSpacing(8)

        # Cleanly detach Add / Cancel from any .ui grid/box layout before placing at bottom
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 6, 0, 0)
        btn_row.setSpacing(8)

        add_btn = getattr(self, "pushButton", None)
        cancel_btn = getattr(self, "pushButton_2", None)

        for b in (add_btn, cancel_btn):
            self._detach_from_any_layout(b)

        if cancel_btn is not None:
            cancel_btn.setText("Cancel")
            cancel_btn.setMinimumSize(100, 34)
            cancel_btn.setStyleSheet(
                "QPushButton { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; border-radius: 6px; padding: 6px 16px; }"
                "QPushButton:hover { background: #E2E8F0; }"
            )

        if add_btn is not None:
            add_btn.setText("Add")
            add_btn.setMinimumSize(110, 34)
            add_btn.setStyleSheet(
                "QPushButton { background: #2563EB; color: white; border: none; border-radius: 6px; padding: 6px 18px; font-weight: 600; }"
                "QPushButton:hover { background: #1D4ED8; }"
                "QPushButton:disabled { background: #CBD5E1; color: #64748B; }"
            )

        btn_row.addStretch(1)
        if cancel_btn is not None:
            btn_row.addWidget(cancel_btn)
        if add_btn is not None:
            btn_row.addWidget(add_btn)

        # Added Compounds count + removable chip strip above action buttons
        self._chips_header = QLabel("Added Compounds (0)")
        self._chips_header.setStyleSheet("font-weight: 600; color: #334155; margin-top: 4px;")

        self._chips_container = QWidget()
        self._chips_flow = _FlowLayout(self._chips_container, margin=4, hspacing=6, vspacing=6)
        self._chips_scroll = QScrollArea()
        self._chips_scroll.setWidgetResizable(True)
        self._chips_scroll.setMinimumHeight(44)
        self._chips_scroll.setMaximumHeight(84)
        self._chips_scroll.setFrameShape(QFrame.StyledPanel)
        self._chips_scroll.setStyleSheet(
            "QScrollArea { background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 6px; }"
        )
        self._chips_scroll.setWidget(self._chips_container)

        main_layout.addWidget(self._chips_header)
        main_layout.addWidget(self._chips_scroll)
        main_layout.addLayout(btn_row)

        # Row-click toggles checkbox
        try:
            self.tableWidget.cellClicked.disconnect()
        except Exception:
            pass
        self.tableWidget.cellClicked.connect(self._on_table_cell_clicked)
        self._update_add_button_state()

    def _on_table_cell_clicked(self, row, col):
        container = self.tableWidget.cellWidget(row, 0)
        if container is None:
            return
        cb = container.findChild(QCheckBox)
        if cb is not None:
            cb.setChecked(not cb.isChecked())

    def _remove_selected_compound(self, name):
        if name in self.selected_names_set:
            self.selected_names_set.remove(name)
        if name in self.selected_names_list:
            self.selected_names_list.remove(name)
        self.update_added_compounds()
        self.load_table()
        self.compounds_changed.emit()

    def _rebuild_chips(self):
        if not hasattr(self, "_chips_flow"):
            return
        count = len(self.selected_names_list)
        self._chips_header.setText(f"Added Compounds ({count})")
        while self._chips_flow.count():
            item = self._chips_flow.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        for name in self.selected_names_list:
            chip = QFrame()
            chip.setStyleSheet(
                "QFrame { background: #EFF6FF; border: 1px solid #93C5FD; border-radius: 12px; }"
                "QLabel { color: #1E3A8A; border: none; padding: 2px 4px 2px 8px; }"
                "QPushButton { color: #1E3A8A; border: none; background: transparent; font-weight: bold; padding: 2px 6px; }"
                "QPushButton:hover { color: #B91C1C; }"
            )
            hl = QHBoxLayout(chip)
            hl.setContentsMargins(2, 1, 2, 1)
            hl.setSpacing(2)
            lbl = QLabel(_format_compound_name_display(name))
            rm = QPushButton("×")
            rm.setCursor(Qt.PointingHandCursor)
            rm.clicked.connect(lambda _=False, nm=name: self._remove_selected_compound(nm))
            hl.addWidget(lbl)
            hl.addWidget(rm)
            self._chips_flow.addWidget(chip)

    def _update_add_button_state(self):
        if hasattr(self, "pushButton"):
            self.pushButton.setEnabled(len(self.selected_names_list) > 0)
