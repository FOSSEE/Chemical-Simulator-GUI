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

from python.DockWidgets.DockWidget import BaseDockWidget

ui_dialog,_ = loadUiType(parentPath+'/ui/DockWidgets/DockWidgetMixer.ui')

class DockWidgetMixer(BaseDockWidget,ui_dialog):

    def __init__(self,name,comptype,obj,container,parent=None):
        BaseDockWidget.__init__(self,parent)
        self.name=name
        self.obj=obj
        self.type = comptype
        self.container = container
        self.setupUi(self)
        self.setWindowTitle(obj.name)

        _container = QWidget()
        _layout = QVBoxLayout(_container)
        _layout.setContentsMargins(6, 6, 6, 6)
        _layout.setSpacing(8)

        _layout.addWidget(self.setup_name_editor(), 0, Qt.AlignTop)

        if hasattr(self, 'groupBox'):
            self.groupBox.setParent(_container)
            self.groupBox.setSizePolicy(
                QSizePolicy.Expanding,
                QSizePolicy.Fixed
            )
            self.groupBox.setMinimumSize(0, 0)
            _layout.addWidget(self.groupBox, 0, Qt.AlignTop)

        if hasattr(self, 'btn'):
            self.btn.setParent(_container)
            _layout.addWidget(self.btn, 0, Qt.AlignTop)

        _layout.addStretch(1)

        self.setWidget(_container)

        self.input_dict = []
        self.x_pclist = []
        self.input_params_list()
        self.btn.clicked.connect(self.param)
        self.dict = {}

    # input data tab
    def input_params_list(self):
        try:        
            self.l1.setText(self.obj.variables['NI']['name']+":")

            # Replace the line-edit (le1) with a combo box for NI (2–6)
            self.ni_combo = QComboBox()
            for v in range(2, 7):
                self.ni_combo.addItem(str(v))
            current_ni = self.obj.variables['NI']['value']
            self.ni_combo.setCurrentText(str(current_ni))

            # Swap le1 out of the gridLayout and put ni_combo in its place
            # The grid layout is named 'gridLayout' in the .ui file
            grid = self.gridLayout
            # Find le1's position in the grid (row=0, col=2 per the .ui)
            idx = grid.indexOf(self.le1)
            if idx >= 0:
                row, col, rowspan, colspan = grid.getItemPosition(idx)
                grid.removeWidget(self.le1)
                self.le1.hide()
                self.le1.setParent(None)
                grid.addWidget(self.ni_combo, row, col)
            else:
                # Fallback: just hide le1 and add combo at known position
                self.le1.hide()
                self.le1.setParent(None)
                grid.addWidget(self.ni_combo, 0, 2)

            self.u1.setText(self.obj.variables['NI']['unit'])
            for i in self.obj.Pout_modes:
                self.cb2.addItem(str(i))
            self.cb2.setCurrentText(self.obj.variables['outPress']['value'])

            self.l2.setText(self.obj.variables['outPress']['name']+":")
            self.input_dict = [self.ni_combo, self.cb2]
 
        except Exception as e:
            print(f"[UI] input_params_list failed for {self.name}: {e}")
            print(e)

    def param(self):
        try:
            if hasattr(self, 'check_and_rename_if_needed'):
                if not self.check_and_rename_if_needed():
                    return
            if not self.inputs_valid():
                return
            self.dict={}
            new_ni = int(self.input_dict[0].currentText())
            self.dict = [new_ni, self.input_dict[1].currentText()]
            self.obj.param_setter(self.dict)
            self.mark_project_modified()
            print(f"[UI] Submit successful for {self.name}")

            # Refresh input ports 
            from python.utils.Graphics import lst
            for node in lst:
                if node.obj is self.obj:
                    node.update_input_ports(new_ni)
                    break

            if(self.isVisible()):
                 #added try block to safely handle the errors
                try:
                    currentVal = self.container.graphics.graphicsView.horizontalScrollBar().value()
                    self.container.graphics.graphicsView.horizontalScrollBar().setValue(currentVal-189)
                except Exception:
                    pass
            self.hide()
            
        except Exception as e:
            self.show_submit_error(e)
