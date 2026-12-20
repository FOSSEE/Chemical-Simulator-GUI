import os, sys

current = os.path.dirname(os.path.realpath(__file__))
parent = os.path.dirname(current)
parentPath = os.path.dirname(parent)
sys.path.append(parentPath)

from PyQt5.QtCore import *
from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.uic import loadUiType
from PyQt5.QtWidgets import QSizePolicy
from python.utils.ComponentSelector import *
from python.utils.Graphics import *

from python.DockWidgets.DockWidget import BaseDockWidget

ui_dialog,_ = loadUiType(parentPath+'/ui/DockWidgets/DockWidgetFlash.ui')

class DockWidgetFlash(BaseDockWidget,ui_dialog):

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
        self.input_params_list()
        self.btn.clicked.connect(self.param)
        self.dict = []  # a list

    def input_params_list(self):
        try:        
            self.l1.setText(self.obj.variables['thermo_package']['name']+":")
            self.lines = [line.rstrip('\n') for line in open(parentPath+'/python/utils/thermopackage.txt')]
            for j in self.lines:
                self.cb1.addItem(str(j))
            self.cb1.setCurrentText(self.obj.variables['thermo_package']['value'])
            
            self.check1.setText(self.obj.variables['Tdef']['name']+":")
            self.le2.setText(str(self.obj.variables['Tdef']['value']))
            self.u2.setText(self.obj.variables['Tdef']['unit'])
            self.check1.toggled.connect(self.fun)
            self.check1.setChecked(self.obj.variables['BTdef']['value'])
            self.check2.setText(self.obj.variables['Pdef']['name']+":")
            self.le3.setText(str(self.obj.variables['Pdef']['value']))
            self.u3.setText(self.obj.variables['Pdef']['unit'])
            self.check2.toggled.connect(self.fun)
            self.check2.setChecked(self.obj.variables['BPdef']['value'])

            self.le2.setFixedWidth(80)
            self.le3.setFixedWidth(80)
            self.cb1.setFixedWidth(80)

            self.input_dict = [self.cb1, self.check1, self.le2, self.check2, self.le3]
 
        except Exception as e:
            print(f"[UI] Submit failed for {self.name}: {e}")
            print(e)

    def fun(self):
        if self.check1.isChecked():
            self.le2.setDisabled(False)
        else:
            self.le2.setDisabled(True)
        if self.check2.isChecked():
            self.le3.setDisabled(False)
        else:
            self.le3.setDisabled(True)

    def param(self):
        try:
            if hasattr(self, 'check_and_rename_if_needed'):
                if not self.check_and_rename_if_needed():
                    return
            if not self.inputs_valid():
                return
            self.dict = []
            #print("param.input_dict ", self.input_dict)
            self.dict = [self.input_dict[0].currentText(),self.input_dict[1].isChecked(), float(self.input_dict[2].text()), self.input_dict[3].isChecked(), float(self.input_dict[4].text())]
            #print("param ", self.dict)
            self.obj.param_setter(self.dict)
            self.mark_project_modified()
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
            self.show_submit_error(e)
