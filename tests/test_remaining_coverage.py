"""Error paths and guards in Container and the Mixer, CompoundSeparator,
CompressorExpander and Splitter property windows, on a real canvas."""
import os
import sys
import unittest
from unittest.mock import patch, MagicMock, PropertyMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src', 'main'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src', 'main', 'python'))

from PyQt5.QtCore import QPointF
from PyQt5.QtWidgets import QApplication, QCheckBox, QGraphicsView, QLineEdit, QWidget

app = QApplication.instance() or QApplication(sys.argv)

import python.utils.Container  # import before Graphics (circular import)
from python.utils.ComponentSelector import compound_selected
from python.utils.Streams import MaterialStream
from python.utils.UnitOperations import (
    AdiabaticCompressor, CompoundSeparator, Heater, Mixer, Splitter,
)
from python.utils.Graphics import NodeLine, lst, dock_widget_lst
from python.utils.Container import Container
from python.DockWidgets.DockWidgetCompressorExpander import DockWidgetCompressorExpander
from python.DockWidgets.DockWidgetSplitter import DockWidgetSplitter

container_module = sys.modules[Container.__module__]
compressor_module = sys.modules[DockWidgetCompressorExpander.__module__]
splitter_module = sys.modules[DockWidgetSplitter.__module__]


class CanvasTestCase(unittest.TestCase):
    """A fresh Container with an empty canvas for every test."""

    def setUp(self):
        compound_selected[:] = ["Water(chemsep)", "Ethanol(chemsep)"]
        lst.clear()
        dock_widget_lst.clear()
        for cls in (Mixer, Heater, Splitter, CompoundSeparator, AdiabaticCompressor, MaterialStream):
            cls.counter = 1
        self.container = Container(MagicMock(), QGraphicsView())
        self.snapshot = patch.object(self.container.graphics, "push_snapshot").start()
        self.warning = patch.object(splitter_module.QMessageBox, "warning").start()

    def tearDown(self):
        patch.stopall()
        lst.clear()
        dock_widget_lst.clear()

    def add(self, obj):
        return self.container.add_unit_operation(obj)

    def wire(self, src, src_idx, tgt, tgt_idx):
        line = NodeLine(QPointF(0, 0), QPointF(100, 0), 'op')
        line.source = src.output[src_idx]
        line.target = tgt.input[tgt_idx]
        src.output[src_idx].out_lines.append(line)
        tgt.input[tgt_idx].in_lines.append(line)
        self.container.scene.addItem(line)
        return line


class ContainerGuardTest(CanvasTestCase):

    def test_invalidate_without_graphics_only_clears_success_flag(self):
        heater = self.add(Heater())
        heater.simulation_valid = True
        self.container.simulation_successful = True
        self.container.graphics = None

        self.container.invalidate_simulation_state()

        self.assertFalse(self.container.simulation_successful)
        self.assertTrue(heater.simulation_valid)

    def test_invalidate_skips_items_that_are_not_nodes(self):
        heater = self.add(Heater())
        heater.simulation_valid = True
        lst.insert(0, object())  # e.g. a stray non-node entry

        self.container.invalidate_simulation_state()

        self.assertFalse(heater.simulation_valid)

    def test_invalidate_reports_failure(self):
        with patch.object(self.container, "update_components_editability",
                          side_effect=RuntimeError("broken node")), \
             patch("builtins.print") as printed:
            self.container.invalidate_simulation_state()
        printed.assert_any_call("[DEBUG] Failed to invalidate simulation state:", unittest.mock.ANY)
        self.assertFalse(self.container.simulation_successful)

    def test_refresh_connections_without_scene_does_nothing(self):
        heater = self.add(Heater())
        self.container.scene = None
        with patch.object(heater.dock_widget, "refresh_connections") as refresh:
            self.container.refresh_all_connections()
        refresh.assert_not_called()


class SmallDockErrorPathTest(CanvasTestCase):

    def test_mixer_input_list_reports_missing_variable(self):
        mixer = self.add(Mixer())
        dock = mixer.dock_widget
        mixer.obj.variables = {}
        with patch("builtins.print") as printed:
            dock.input_params_list()
        printed.assert_any_call(f"[UI] input_params_list failed for {dock.name}: 'NI'")

    def test_compound_separator_update_compounds_reports_failure(self):
        sep = self.add(CompoundSeparator())
        with patch.object(sep.obj, "init_variables", side_effect=RuntimeError("no thermo")), \
             patch("builtins.print") as printed:
            sep.dock_widget.update_compounds()
        printed.assert_any_call(f"[UI] Submit failed for {sep.dock_widget.name}: no thermo")

    def test_compound_separator_submit_ignores_scroll_bar_error(self):
        sep = self.add(CompoundSeparator())
        dock = sep.dock_widget
        for field in dock.input_dict:
            if isinstance(field, QLineEdit):
                field.setText("1")
        dock.show()

        with patch.object(sep.obj, "param_setter") as setter, \
             patch.object(self.container.graphics.graphicsView, "horizontalScrollBar",
                          side_effect=RuntimeError("view gone")):
            dock.param()

        setter.assert_called_once()
        self.assertFalse(dock.isVisible())

    def test_compressor_tab_widget_moved_into_layout_when_content_has_none(self):
        original_setup = compressor_module.ui_dialog.setupUi

        def setup_with_bare_content(inst, widget):
            original_setup(inst, widget)
            inst.setWidget(QWidget())  # a content page without a layout

        with patch.object(compressor_module.ui_dialog, "setupUi",
                          side_effect=setup_with_bare_content, autospec=True):
            dock = DockWidgetCompressorExpander("AC_layout", "AdiabaticCompressor",
                                                AdiabaticCompressor(), self.container)

        content = dock.widget()
        self.assertIsNotNone(content.layout())
        self.assertIs(dock.tabWidget.parentWidget(), content)
        self.assertEqual(content.layout().indexOf(dock.tabWidget), 0)


class SplitterErrorPathTest(CanvasTestCase):

    def setUp(self):
        super().setUp()
        self.splitter = self.add(Splitter())
        self.dock = self.splitter.dock_widget

    def set_outlets(self, *values):
        for edit, value in zip(self.dock.stream_edits, values):
            edit.setText(str(value))

    def test_mass_flow_unit(self):
        self.dock.cb2.setCurrentText("Mass_Flow")
        self.assertEqual(self.dock.get_stream_unit(), "g/s")

    def test_auto_distribute_without_outlet_fields_does_nothing(self):
        self.dock.cb2.setCurrentText("Molar_Flow")
        self.dock.stream_edits = []
        with patch.object(self.dock, "get_input_flow") as get_flow:
            self.dock.auto_distribute_from_input()
        get_flow.assert_not_called()

    def test_input_flow_lookup_failure_returns_none(self):
        with patch.object(self.container.graphics.graphicsView, "items",
                          side_effect=RuntimeError("view gone")):
            self.assertIsNone(self.dock.get_input_flow("Molar_Flow"))

    def test_submit_still_closes_when_canvas_lookup_fails(self):
        self.dock.cb2.setCurrentText("Split_Ratio")
        self.set_outlets(0.5, 0.5)
        self.dock.show()

        with patch.object(self.splitter.obj, "param_setter") as setter, \
             patch.object(self.container.graphics.graphicsView, "items",
                          side_effect=RuntimeError("view gone")), \
             patch("builtins.print") as printed:
            self.dock.param()

        setter.assert_called_once()
        self.assertEqual(setter.call_args[0][0][1:], ["Split_Ratio", 0.5, 0.5])
        printed.assert_any_call("[UI] Could not find Splitter graphics item:", unittest.mock.ANY)
        self.assertFalse(self.dock.isVisible())

    def test_submit_reports_unexpected_error(self):
        self.dock.cb2.setCurrentText("Split_Ratio")
        self.set_outlets(0.5, 0.5)
        self.dock.show()

        with patch.object(self.splitter.obj, "param_setter", side_effect=RuntimeError("model error")), \
             patch("traceback.print_exc") as trace, \
             patch("builtins.print") as printed:
            self.dock.param()

        printed.assert_any_call(f"[UI] Submit failed for {self.dock.name}: model error")
        trace.assert_called_once()
        self.assertTrue(self.dock.isVisible())  # window stays open so the user can fix it
        # The user is told why Submit failed, not just the console
        self.warning.assert_called_once()
        self.assertIn("model error", self.warning.call_args.args[2])

    def test_autosize_runs_only_once(self):
        self.dock._has_autosized = True
        with patch.object(splitter_module.QApplication, "processEvents") as process:
            self.dock._autosize()
        process.assert_not_called()

    def test_autosize_failure_is_reported(self):
        self.dock._has_autosized = False
        with patch.object(splitter_module.QApplication, "processEvents",
                          side_effect=RuntimeError("no screen")), \
             patch("builtins.print") as printed:
            self.dock._autosize()
        printed.assert_any_call("[Splitter] autosize failed:", unittest.mock.ANY)
        self.assertFalse(self.dock._has_autosized)

    def test_outlet_name_error_falls_back_to_not_connected(self):
        product = self.add(MaterialStream(compound_selected))
        self.wire(self.splitter, 1, product, 0)
        broken_line = MagicMock()
        type(broken_line).target = PropertyMock(side_effect=RuntimeError("line deleted"))
        self.splitter.output[0].out_lines.append(broken_line)
        view = self.container.graphics.graphicsView
        try:
            # The view is never shown in tests, so let it report the canvas items
            with patch.object(view, "items", return_value=self.container.scene.items()), \
                 patch("builtins.print") as printed:
                self.dock.update_connected_component_names()
        finally:
            self.splitter.output[0].out_lines.remove(broken_line)

        printed.assert_any_call("Name fetch error:", unittest.mock.ANY)
        names = [label.text() for label in self.dock.stream_names]
        self.assertIn("Not Connected", names[0])
        self.assertIn(product.name, names[1])


if __name__ == "__main__":
    unittest.main()
