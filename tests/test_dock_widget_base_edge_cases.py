"""Edge cases in BaseDockWidget / DockWidget that the other dock tests do not reach."""
import os
import sys
import unittest
from unittest.mock import patch, MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src', 'main'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src', 'main', 'python'))

from PyQt5.QtWidgets import QApplication, QGraphicsView, QWidget

app = QApplication.instance() or QApplication(sys.argv)

import python.utils.Container  # import before Graphics (circular import)
from python.utils.ComponentSelector import compound_selected
from python.utils.UnitOperations import Heater
from python.utils.Graphics import lst, dock_widget_lst
from python.utils.Container import Container
from python.DockWidgets.DockWidget import BaseDockWidget, DockWidget

dock_module = sys.modules[DockWidget.__module__]


class DockWidgetEdgeCaseTest(unittest.TestCase):

    def setUp(self):
        compound_selected[:] = ["Water(chemsep)", "Ethanol(chemsep)"]
        lst.clear()
        dock_widget_lst.clear()
        Heater.counter = 1
        self.container = Container(MagicMock(), QGraphicsView())
        self.snapshot = patch.object(self.container.graphics, "push_snapshot").start()
        self.heater = self.container.add_unit_operation(Heater())
        self.dock = self.heater.dock_widget

    def tearDown(self):
        patch.stopall()
        lst.clear()
        dock_widget_lst.clear()

    # ---------- layout / name editor ----------

    def test_dock_widget_is_a_generic_dock(self):
        self.assertIs(type(self.dock), DockWidget)

    def test_name_editor_is_built_once(self):
        first = self.dock.setup_name_editor()
        self.assertIs(self.dock.setup_name_editor(), first)

    def test_tab_widget_is_moved_into_a_layout_when_content_has_none(self):
        original_setup = dock_module.ui_dialog.setupUi

        def setup_with_bare_content(inst, widget):
            original_setup(inst, widget)
            inst.setWidget(QWidget())  # a content page without a layout

        with patch.object(dock_module.ui_dialog, "setupUi", side_effect=setup_with_bare_content, autospec=True):
            dock = DockWidget("H_layout", "Heater", Heater(), self.container)

        content = dock.widget()
        self.assertIsNotNone(content.layout())
        self.assertIs(dock.tabWidget.parentWidget(), content)
        self.assertEqual(content.layout().indexOf(dock.tabWidget), 0)

    # ---------- rename ----------

    def test_rename_without_name_editor_is_a_no_op(self):
        bare = BaseDockWidget()
        bare.name = "Bare"
        self.assertTrue(bare.rename_component())
        self.assertEqual(bare.name, "Bare")

    def test_rename_survives_results_refresh_failure(self):
        old = self.heater.obj.name
        self.container.result = [[f"{old}.Q", "Other.T"], [10.0, 300.0]]
        self.dock.le_name.setText("HeaterNew")

        with patch.object(self.dock, "results_category", side_effect=RuntimeError("table gone"), create=True) as refresh:
            self.assertTrue(self.dock.rename_component())

        refresh.assert_called_once_with("HeaterNew")
        self.assertEqual(self.container.result[0], ["HeaterNew.Q", "Other.T"])
        self.assertEqual(self.heater.obj.name, "HeaterNew")

    def test_rename_survives_snapshot_failure(self):
        self.snapshot.side_effect = RuntimeError("disk full")
        self.dock.le_name.setText("HeaterSnap")
        with patch("builtins.print") as printed:
            self.assertTrue(self.dock.rename_component())
        self.assertEqual(self.heater.name, "HeaterSnap")
        printed.assert_any_call("[DEBUG] rename push_snapshot failed: disk full")

    # ---------- input fields ----------

    def test_input_params_list_skips_empty_keys(self):
        key = next(k for k in self.heater.obj.variables if self.heater.obj.variables[k].get('name'))
        rows_before = self.dock.formLayout.rowCount()
        self.dock.input_dict = {None: None, key: None}

        self.dock.input_params_list()

        self.assertEqual(self.dock.formLayout.rowCount(), rows_before + 1)
        self.assertIsNone(self.dock.input_dict[None])
        self.assertEqual(self.dock.input_dict[key].text(), str(self.heater.obj.variables[key]['value']))

    def test_input_params_list_reports_unknown_variable(self):
        self.dock.input_dict = {"not_a_variable": None}
        with patch("builtins.print") as printed:
            self.dock.input_params_list()
        printed.assert_any_call(f"[UI] Submit failed for {self.dock.name}: 'not_a_variable'")

    def test_param_ignores_scroll_bar_error(self):
        for field in self.dock.input_dict.values():
            if field is not None:
                field.setText("100")
        self.dock.show()

        with patch.object(self.heater.obj, "param_setter") as setter, \
             patch.object(self.container.graphics.graphicsView, "horizontalScrollBar",
                          side_effect=RuntimeError("view gone")):
            self.dock.param()

        setter.assert_called_once()
        self.assertFalse(self.dock.isVisible())


if __name__ == "__main__":
    unittest.main()
