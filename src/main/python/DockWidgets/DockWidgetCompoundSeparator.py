import os, sys

current = os.path.dirname(os.path.realpath(__file__))
parent = os.path.dirname(current)
parentPath = os.path.dirname(parent)
sys.path.append(parentPath)

from PyQt5.QtCore import *
from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.uic import loadUiType
import pandas as pd
from functools import partial
from python.utils.ComponentSelector import *
from collections import defaultdict
from python.utils.Graphics import *

from python.DockWidgets.DockWidget import BaseDockWidget

ui_dialog,_ = loadUiType(parentPath+'/ui/DockWidgets/DockWidgetCompoundSeparator.ui')

class DockWidgetCompoundSeparator(BaseDockWidget,ui_dialog):

    def __init__(self,name,comptype,obj,container,parent=None):
        BaseDockWidget.__init__(self,parent)
        self.name=name
        self.obj=obj
        self.type = comptype
        self.container = container
        self.setupUi(self)
        self.setWindowTitle(obj.name)
        self.input_dict = []
        self.lst = []
        if hasattr(self, 'gridLayout'):
            self.gridLayout.addWidget(self.setup_name_editor(), 0, 0)

        if hasattr(self, 'gridLayoutWidget'):
            content = QWidget()
            content_layout = QVBoxLayout(content)
            content_layout.setContentsMargins(6, 6, 6, 6)
            content_layout.setSpacing(5)

            self.gridLayoutWidget.setParent(content)
            self.gridLayoutWidget.setSizePolicy(
                QSizePolicy.Expanding,
                QSizePolicy.Fixed
            )
            self.gridLayoutWidget.setMinimumSize(0, 0)

            content_layout.addWidget(self.gridLayoutWidget)
            content_layout.addStretch()

            self.setWidget(content)
        self.input_params_list()
        self.dict = []

    def input_params_list(self):
        try:
            if self.type == 'CompoundSeparator':
                self.lst.clear()
                self.calculationGroupBox = QGroupBox('Calculation Parameters')
                self.calculationLayout = QGridLayout()

                r1 = QRadioButton('Stream 1')
                r1.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                r2 = QRadioButton('Stream 2')
                r2.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                if self.obj.variables['SepStrm']['value'] == 1:
                    r1.setChecked(True)
                    r2.setChecked(False)
                else:
                    r1.setChecked(False)
                    r2.setChecked(True)


                self.lst = [r1, r2]
                self.calculationLayout.addWidget(r1, 0, 1)
                self.calculationLayout.addWidget(r2, 0, 2)

                for k,val in enumerate(self.obj.compounds):
                    combo = QComboBox()
                    #print("CompoundSeparator combo")
                    for j in self.obj.SepFact_modes:
                        combo.addItem(str(j))
                    #print(self.obj.variables['SepFact_c']['value'][k])
                    combo.setCurrentText(self.obj.variables['SepFact_c']['value'][k])
                    combo.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                    l = QLineEdit(str(self.obj.variables['SepVal_c']['value'][k]))
                    l.setFixedWidth(80)
                    l.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                    self.calculationLayout.addWidget(QLabel(val+" :"), k+1,0, alignment=Qt.AlignLeft)
                    self.calculationLayout.addWidget(combo, k+1, 1, alignment=Qt.AlignCenter)
                    self.calculationLayout.addWidget(l,k+1,2, alignment=Qt.AlignCenter)
                    self.lst.append(combo)
                    self.lst.append(l)

                self.calculationLayout.setColumnStretch(3, len(self.obj.compounds)+1)
                self.calculationGroupBox.setLayout(self.calculationLayout)

                btn = QPushButton('Submit')
                btn.clicked.connect(self.param)

                self.gridLayout.setVerticalSpacing(5)
                self.calculationGroupBox.setSizePolicy(
                    QSizePolicy.Expanding,
                    QSizePolicy.Fixed
                )
                self.calculationGroupBox.setMinimumSize(0, 0)

                self.gridLayout.addWidget(self.calculationGroupBox, 1, 0)
                self.gridLayout.addWidget(btn,2,0)

                self.input_dict = self.lst

        except Exception as e:
            print(f"[UI] Submit failed for {self.name}: {e}")
            print(e)

    def update_compounds(self):
        try:
            if hasattr(self.obj, 'update_compounds'):
                self.obj.update_compounds()
            self.obj.init_variables()
            t_item = self.calculationGroupBox.layout().itemAt(0)
            self.calculationGroupBox.layout().removeItem(t_item)
            while(t_item):
                t_widget = t_item.widget()
                if(t_widget):
                    t_widget.setHidden(True)
                    self.calculationGroupBox.layout().removeWidget(t_widget)
                t_item = self.calculationGroupBox.layout().itemAt(0)
            self.input_params_list()
        except Exception as e:
            print(f"[UI] Submit failed for {self.name}: {e}")
            print(e)


    def param(self):
        try:
            if hasattr(self, 'check_and_rename_if_needed'):
                if not self.check_and_rename_if_needed():
                    return
            if not self.inputs_valid():
                return
            self.dict=[]

            self.dict = [self.input_dict[0].isChecked(), self.input_dict[1].isChecked()]
            j = 2
            for i in range(len(self.obj.compounds)):
                self.dict.append(self.input_dict[j+i].currentText())
                if(self.input_dict[j+i+1].text()):
                    self.dict.append(self.input_dict[j+i+1].text())
                    j += 1
                else:
                    self.show_error()
                    return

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
