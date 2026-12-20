"""Property-window input validation, visible submit errors and the per-user work folder."""
import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src', 'main'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src', 'main', 'python'))

from PyQt5.QtGui import QDoubleValidator, QValidator
from PyQt5.QtWidgets import QApplication, QGraphicsView, QLineEdit, QMessageBox

app = QApplication.instance() or QApplication(sys.argv)

import python.utils.Container  # import before Graphics (circular import)
from python.utils.ComponentSelector import compound_selected
from python.utils.UnitOperations import (
    Heater, CompoundSeparator, Mixer, Flash, Splitter, DistillationColumn,
    ShortcutColumn, AdiabaticCompressor,
)
from python.utils.Streams import MaterialStream
from python.utils.Graphics import lst, dock_widget_lst
from python.utils.Container import Container
from python.utils import undo_manager
from python.utils.work_dir import get_work_dir
from python.DockWidgets.DockWidgetCompoundSeparator import DockWidgetCompoundSeparator
from python.DockWidgets.DockWidgetMaterialStream import DockWidgetMaterialStream


class PropertyWindowValidationTest(unittest.TestCase):

    def setUp(self):
        compound_selected[:] = ["Water(chemsep)", "Ethanol(chemsep)"]
        lst.clear()
        dock_widget_lst.clear()
        Heater.counter = 1
        self.container = Container(MagicMock(), QGraphicsView())
        patch.object(self.container.graphics, "push_snapshot").start()
        self.warning = patch.object(QMessageBox, "warning").start()
        self.dock = self.container.add_unit_operation(Heater()).dock_widget
        self.dock.show()

    def tearDown(self):
        self.dock.hide()
        patch.stopall()
        lst.clear()
        dock_widget_lst.clear()
        compound_selected.clear()

    def value_fields(self):
        return [w for w in self.dock.input_dict.values() if isinstance(w, QLineEdit)]

    def test_value_fields_get_a_number_validator(self):
        fields = self.value_fields()
        self.assertTrue(fields)
        for field in fields:
            self.assertIsInstance(field.validator(), QDoubleValidator)
        self.assertIsNone(self.dock.le_name.validator())  # names stay free text

    def test_validator_blocks_letters_and_accepts_scientific_numbers(self):
        validator = self.value_fields()[0].validator()
        self.assertEqual(validator.validate("abc", 0)[0], QValidator.Invalid)
        self.assertEqual(validator.validate("1.5e3", 0)[0], QValidator.Acceptable)
        self.assertEqual(validator.validate("-273.15", 0)[0], QValidator.Acceptable)

    def test_fields_rebuilt_on_mode_change_also_get_validators(self):
        self.dock.input_params_list()
        for field in self.value_fields():
            self.assertIsInstance(field.validator(), QDoubleValidator)

    def test_submit_with_text_that_is_not_a_number_is_refused_and_highlighted(self):
        field = self.value_fields()[0]
        field.setText("abc")  # set from code, so the validator did not block it
        with patch.object(self.dock.obj, "param_setter") as setter:
            self.dock.param()

        setter.assert_not_called()
        self.assertIn("red", field.styleSheet())
        self.assertIn("'abc' is not a valid number", self.warning.call_args.args[2])
        self.assertTrue(self.dock.isVisible())

    def test_editing_the_field_clears_the_highlight(self):
        field = self.value_fields()[0]
        field.setStyleSheet("border: 1px solid red;")
        field.textEdited.emit("5")
        self.assertEqual(field.styleSheet(), "")

    def test_submit_error_is_shown_to_the_user(self):
        for field in self.value_fields():
            field.setText("1")
        with patch.object(self.dock.obj, "param_setter", side_effect=ValueError("bad pressure")):
            self.dock.param()

        self.warning.assert_called_once()
        self.assertIn("bad pressure", self.warning.call_args.args[2])

    def test_successful_submit_marks_project_modified(self):
        for field in self.value_fields():
            field.setText("1")
        window = MagicMock()
        with patch.object(self.container, "graphicsView") as view, \
                patch.object(self.dock.obj, "param_setter"):
            view.window.return_value = window
            self.dock.param()
        window.mark_modified.assert_called_once()

    def test_mark_modified_ignores_a_missing_main_window(self):
        self.dock.container = None
        self.dock.mark_project_modified()  # must not raise


class EveryPropertyWindowChecksInputsTest(unittest.TestCase):
    """Each property window's Submit stops when a field holds text that is not a number."""

    UNIT_TYPES = [Mixer, Flash, Splitter, DistillationColumn, ShortcutColumn,
                  AdiabaticCompressor, CompoundSeparator, MaterialStream]

    def setUp(self):
        compound_selected[:] = ["Water(chemsep)", "Ethanol(chemsep)"]
        lst.clear()
        dock_widget_lst.clear()
        self.container = Container(MagicMock(), QGraphicsView())
        patch.object(self.container.graphics, "push_snapshot").start()
        self.warning = patch.object(QMessageBox, "warning").start()

    def tearDown(self):
        patch.stopall()
        lst.clear()
        dock_widget_lst.clear()
        compound_selected.clear()

    def test_invalid_input_blocks_submit_in_every_window(self):
        for unit_type in self.UNIT_TYPES:
            with self.subTest(unit=unit_type.__name__):
                dock = self.container.add_unit_operation(unit_type()).dock_widget
                with patch.object(dock, "inputs_valid", return_value=False), \
                        patch.object(dock.obj, "param_setter") as setter:
                    dock.param()
                setter.assert_not_called()

    def test_material_stream_submit_error_is_shown(self):
        dock = self.container.add_unit_operation(MaterialStream()).dock_widget
        with patch.object(dock, "inputs_valid", side_effect=RuntimeError("stream broke")):
            dock.param()
        self.assertIn("stream broke", self.warning.call_args.args[2])


def _mock_container():
    container = MagicMock()
    container.graphics.graphicsView.items.return_value = []
    container.graphics.graphicsView.horizontalScrollBar.return_value.value.return_value = 100
    return container


class EmptyFieldStopsSubmitTest(unittest.TestCase):
    """After 'Please fill all fields' the submit used to carry on with half-filled values."""

    def setUp(self):
        compound_selected[:] = ["Water(chemsep)", "Ethanol(chemsep)"]
        patch.object(QMessageBox, "about").start()
        self.warning = patch.object(QMessageBox, "warning").start()

    def tearDown(self):
        patch.stopall()
        compound_selected.clear()

    def test_compound_separator_does_not_submit_with_an_empty_value(self):
        obj = CompoundSeparator("CompSep1")
        obj.param_setter = MagicMock()
        dock = DockWidgetCompoundSeparator(obj.name, "CompoundSeparator", obj, _mock_container())
        dock.input_dict[3].setText("")

        dock.param()

        obj.param_setter.assert_not_called()
        self.warning.assert_not_called()  # no follow-on crash message

    def test_material_stream_does_not_submit_with_an_empty_value(self):
        obj = MaterialStream("MS1")
        obj.param_setter = MagicMock()
        dock = DockWidgetMaterialStream(obj.name, "MaterialStream", obj, _mock_container())
        dock.x_pclist[0].setText("")

        dock.param()

        obj.param_setter.assert_not_called()
        self.warning.assert_not_called()


class WorkDirTest(unittest.TestCase):

    def test_work_dir_is_a_per_process_temp_folder(self):
        path = get_work_dir("simulation")
        self.assertTrue(os.path.isdir(path))
        self.assertTrue(os.path.abspath(path).startswith(os.path.abspath(tempfile.gettempdir())))
        self.assertIn("ChemicalSimulatorGUI_", path)

    def test_same_name_gives_same_folder_and_names_are_separate(self):
        self.assertEqual(get_work_dir("simulation"), get_work_dir("simulation"))
        self.assertNotEqual(get_work_dir("simulation"), get_work_dir("binary_envelope"))
        self.assertEqual(os.path.dirname(get_work_dir("simulation")),
                         os.path.dirname(get_work_dir("binary_envelope")))

    def test_undo_history_lives_in_the_work_folder(self):
        self.assertEqual(undo_manager.UNDO_PATH, get_work_dir("undo_redo"))


if __name__ == "__main__":
    unittest.main()
