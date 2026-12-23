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
from python.utils.Graphics import *
from python.utils.NumberFormatting import format_result

from python.DockWidgets.DockWidget import BaseDockWidget

ui_dialog,_ = loadUiType(parentPath+'/ui/DockWidgets/DockWidgetShortcutColumn.ui')

class DockWidgetShortcutColumn(BaseDockWidget,ui_dialog):

    def __init__(self,name,comptype,obj,container,parent=None):
        BaseDockWidget.__init__(self,parent)
        self.name=name
        self.obj=obj
        self.type = comptype
        self.container = container
        self.setupUi(self)
        self.setWindowTitle(obj.name)

        if hasattr(self, 'tab') and self.tab.layout() is None:
            tab_layout = QVBoxLayout(self.tab)
            tab_layout.setContentsMargins(6, 6, 6, 6)
            tab_layout.setSpacing(8)
            tab_layout.addWidget(self.setup_name_editor())
            if hasattr(self, 'groupBox'):
                self.groupBox.setParent(None)
                tab_layout.addWidget(self.groupBox)

            if hasattr(self, 'btn'):
                self.btn.setParent(None)
                tab_layout.addWidget(self.btn)
            tab_layout.addStretch()
            self.tab.setLayout(tab_layout)
        elif hasattr(self, 'tab') and self.tab.layout() is not None:
            self.tab.layout().insertWidget(0, self.setup_name_editor())

        self._apply_shortcut_ux_polish()
        self._ensure_dock_scroll_safe()
        self.input_dict = []
        self.input_params_list()
        self.btn.clicked.connect(self.param)
        self.dict = []

        self.name_type = None

    # input data tab
    def input_params_list(self):
        try:        
            self.l1.setText(self.obj.variables['HKey']['name']+":")
            self.l2.setText(self.obj.variables['LKey']['name']+":")

            print(self.obj.compounds)
            for i in self.obj.compounds:
                self.cb1.addItem(str(i))
                self.cb2.addItem(str(i))
            self._apply_distinct_key_defaults()

            self.l3.setText(self.obj.variables['HKey_x_pc']['name']+":")
            self.le3.setText(str(self.obj.variables['HKey_x_pc']['value']))
            self.u3.setText(self.obj.variables['HKey_x_pc']['unit'])
            self.l4.setText(self.obj.variables['LKey_x_pc']['name']+":")
            self.u4.setText(self.obj.variables['LKey_x_pc']['unit'])
            self.le4.setText(str(self.obj.variables['LKey_x_pc']['value']))

            self.l5.setText(self.obj.variables['Ctype']['name']+":")
            self.cb5.addItem('Total')
            self.cb5.addItem('Partial')
            self.cb5.setCurrentText(self.obj.variables['Ctype']['value'])

            self.l6.setText(self.obj.variables['Pcond']['name']+":")
            self.le6.setText(str(self.obj.variables['Pcond']['value']))
            self.u6.setText(str(self.obj.variables['Pcond'].get('unit') or 'Pa')); self.u6.setMinimumWidth(28); self.u6.show()
            self.l7.setText(self.obj.variables['Preb']['name']+":")
            self.u7.setText(str(self.obj.variables['Preb'].get('unit') or 'Pa')); self.u7.setMinimumWidth(28); self.u7.show()
            self.le7.setText(str(self.obj.variables['Preb']['value']))
            
            self.l8.setText(self.obj.variables['RR']['name']+":") 
            self.le8.setText(str(self.obj.variables['RR']['value']))

            self.l9.setText("Thermo Package:")

            self.lines = [line.rstrip('\n') for line in open(parentPath+'/python/utils/thermopackage.txt')]
            for j in self.lines:
                self.cb6.addItem(str(j))
            self.cb6.setCurrentText(self.obj.variables['thermo_package']['value'])
            
            self.input_dict = [self.cb1, self.cb2, self.le3, self.le4, self.cb5, self.le6, self.le7, self.le8, self.cb6]

        except Exception as e:
            print(f"[UI] Submit failed for {self.name}: {e}")
            print(e)

    def update_compounds(self):
        self.cb1.clear()
        self.cb2.clear()
        for i in self.obj.compounds:
            self.cb1.addItem(str(i))
            self.cb2.addItem(str(i))
        self._apply_distinct_key_defaults()

    def param(self):
        try:
            if hasattr(self, 'check_and_rename_if_needed'):
                if not self.check_and_rename_if_needed():
                    return
            self.dict=[]
            if self.input_dict[0].currentText() == self.input_dict[1].currentText():
                QMessageBox.warning(
                    self,
                    "Invalid Key Components",
                    "Heavy Key and Light Key must be two distinct compounds.",
                )
                return
            self.dict = [self.input_dict[0].currentText(),self.input_dict[1].currentText(),float(self.input_dict[2].text()), float(self.input_dict[3].text()),
                        self.input_dict[4].currentText(), float(self.input_dict[5].text()), float(self.input_dict[6].text()), float(self.input_dict[7].text()),
                        self.input_dict[8].currentText()]            
            self.obj.param_setter(self.dict)
            if os.environ.get("CHEMSIM_DEBUG") == "1":
                print("[DEBUG SHORTCUT]", {
                "selected": self.dict[:2],
                "compounds": self.obj.compounds,
                "HKey": self.obj.variables['HKey']['value'],
                "LKey": self.obj.variables['LKey']['value']
            })
            print(f"[UI] Submit successful for {self.name}")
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

    # result data tab
    def results_category(self,name):
        flag = True
        try:
            #print("Under result category name ", name)
            result=self.container.result
            obj = self.container.fetch_object(name)
            self.tableWidget.setRowCount(0)
            variKeys = obj.result_parameters
            #print(variKeys)
            for i, val in enumerate(variKeys):
                propertyname = name + '.' + val
                #print(i,val, propertyname)
                if propertyname in result[0]:
                    ind = result[0].index(propertyname)
                    resultval = str(result[-1][ind])
                    obj.variables[val]['value']= result[-1][ind]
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
        except Exception as e:
            print(f"[UI] Submit failed for {self.name}: {e}")
            print(e)


    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._force_shortcut_visibility)

    def _apply_shortcut_ux_polish(self):
        self.setMinimumWidth(385)
        self.setFeatures(
            QDockWidget.DockWidgetMovable
            | QDockWidget.DockWidgetFloatable
            | QDockWidget.DockWidgetClosable
        )
        if hasattr(self, "groupBox") and isinstance(self.groupBox.layout(), QGridLayout):
            gl = self.groupBox.layout()
            gl.setContentsMargins(8, 10, 12, 8)
            gl.setHorizontalSpacing(6)
            gl.setVerticalSpacing(6)
            for col in range(gl.columnCount()):
                gl.setColumnStretch(col, 1 if col == 1 else 0)

        for cb in (
            getattr(self, "cb1", None),
            getattr(self, "cb2", None),
            getattr(self, "cb5", None),
            getattr(self, "cb6", None),
        ):
            if cb is not None:
                cb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                cb.setMinimumWidth(110)

        # Ensure Connections tab buttons show full "Disconnect" label
        for btn in self.findChildren(QPushButton):
            if btn is getattr(self, "btn", None):
                continue
            if "disconn" in (btn.text() or "").lower():
                btn.setText("Disconnect")
                btn.setMinimumWidth(88)
                btn.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)

        # Keep Submit visible, right-aligned, and styled as primary action
        if hasattr(self, "btn"):
            self.btn.setText("Submit")
            self.btn.setMinimumWidth(104)
            self.btn.setMaximumWidth(140)
            self.btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            self.btn.setStyleSheet(
                'QPushButton {  background-color: #2563EB;  color: #FFFFFF;  border: none;  border-radius: 6px;  padding: 6px 18px;  font-weight: 600;}QPushButton:hover { background-color: #1D4ED8; }QPushButton:pressed { background-color: #1E40AF; }QPushButton:disabled { background-color: #94A3B8; color: #F8FAFC; }'
                "QPushButton:hover { background: #1D4ED8; }"
            )
            parent_w = self.btn.parentWidget()
            parent_lay = parent_w.layout() if parent_w is not None else None
            if isinstance(parent_lay, QVBoxLayout) and parent_lay.indexOf(self.btn) != -1:
                idx = parent_lay.indexOf(self.btn)
                parent_lay.takeAt(idx)
                row = QHBoxLayout()
                row.setContentsMargins(0, 4, 8, 4)
                row.addStretch(1)
                row.addWidget(self.btn)
                parent_lay.insertLayout(idx, row)

        if hasattr(self, "tableWidget"):
            hdr = self.tableWidget.horizontalHeader()
            hdr.setSectionResizeMode(QHeaderView.ResizeToContents)
            hdr.setStretchLastSection(True)

    def _apply_distinct_key_defaults(self):
        comps = [str(c) for c in getattr(self.obj, "compounds", [])]
        if not comps:
            return
        try:
            h_idx = int(self.obj.variables["HKey"]["value"]) - 1
        except Exception:
            h_idx = 0
        try:
            l_idx = int(self.obj.variables["LKey"]["value"]) - 1
        except Exception:
            l_idx = 1 if len(comps) > 1 else 0
        h_idx = max(0, min(len(comps) - 1, h_idx))
        l_idx = max(0, min(len(comps) - 1, l_idx))
        if len(comps) >= 2 and h_idx == l_idx:
            l_idx = (h_idx + 1) % len(comps)
        if hasattr(self, "cb1"):
            self.cb1.setCurrentText(comps[h_idx])
        if hasattr(self, "cb2"):
            self.cb2.setCurrentText(comps[l_idx])

    def _ensure_dock_scroll_safe(self):
        self.setMinimumWidth(385)
        for sa in self.findChildren(QScrollArea):
            sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            sa.setWidgetResizable(True)
        if hasattr(self, "tabWidget"):
            self.tabWidget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        mw = self.parent()
        if isinstance(mw, QMainWindow) and not self.isFloating() and self.width() < 360:
            mw.resizeDocks([self], [360], Qt.Horizontal)
    def _force_shortcut_visibility(self):
        # 1. Unlock dock width constraints so QMainWindow actually honors wider docked panel
        self.setMinimumWidth(385)
        self.setMaximumWidth(16777215)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

        if hasattr(self, "tabWidget"):
            self.tabWidget.setMinimumWidth(0)
            self.tabWidget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # 2. Input Data: ensure Pa units & unclipped right-aligned Submit
        for attr in ("u6", "u7"):
            lbl = getattr(self, attr, None)
            if lbl is not None:
                if not lbl.text().strip():
                    lbl.setText("Pa")
                lbl.setMinimumWidth(32)
                lbl.setMaximumWidth(56)
                lbl.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                lbl.show()

        if hasattr(self, "btn"):
            self.btn.setText("Submit")
            self.btn.setMinimumWidth(96)
            self.btn.setMaximumWidth(120)
            self.btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            self.btn.show()

        # 3. Connections tab: prevent "Disconnect" from clipping to "Disconn"
        conn_tab = getattr(self, "tab_2", None) or getattr(self, "connections_tab", None)
        roots = [conn_tab] if conn_tab is not None else list(self.findChildren(QWidget))
        for root in roots:
            if root is None:
                continue
            for btn in root.findChildren(QPushButton):
                txt = (btn.text() or "").strip()
                if "disconn" in txt.lower() or txt == "":
                    btn.setText("Disconnect")
                    btn.setMinimumWidth(92)
                    btn.setMaximumWidth(120)
                    btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                    btn.setStyleSheet(
                        "QPushButton { padding: 4px 10px; border: 1px solid #CBD5E1; border-radius: 4px; background: #F8FAFC; color: #0F172A; }"
                        "QPushButton:hover { background: #E2E8F0; }"
                    )
            for lay in [root.layout()] + list(root.findChildren(QLayout)):
                if isinstance(lay, QGridLayout):
                    lay.setContentsMargins(6, 6, 8, 6)
                    lay.setHorizontalSpacing(6)
                    if lay.columnCount() >= 2:
                        lay.setColumnStretch(0, 0)
                        lay.setColumnStretch(1, 1)
                    if lay.columnCount() >= 3:
                        lay.setColumnStretch(2, 0)
                elif isinstance(lay, QHBoxLayout):
                    lay.setContentsMargins(4, 2, 6, 2)
                    lay.setSpacing(6)

        # 4. Results table: keep Attribute / Value / Unit cleanly inside viewport
        if hasattr(self, "tableWidget"):
            hdr = self.tableWidget.horizontalHeader()
            hdr.setSectionResizeMode(QHeaderView.Interactive)
            hdr.setStretchLastSection(True)
            if self.tableWidget.columnCount() >= 3:
                self.tableWidget.setColumnWidth(0, 150)
                self.tableWidget.setColumnWidth(1, 90)
                self.tableWidget.setColumnWidth(2, 70)

        # 5. Ask QMainWindow dock manager to give this dock enough width for full labels
        mw = self.parent()
        if isinstance(mw, QMainWindow) and not self.isFloating():
            target_w = 385
            if self.width() < target_w:
                mw.resizeDocks([self], [target_w], Qt.Horizontal)
