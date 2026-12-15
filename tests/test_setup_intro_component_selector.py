import importlib.util
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
for p in [os.path.join(PROJECT_ROOT, 'src', 'main'), os.path.join(PROJECT_ROOT, 'src', 'main', 'python')]:
    if p not in sys.path:
        sys.path.insert(0, p)

from PyQt5 import QtCore, QtWidgets

import Intro_page
from utils import ComponentSelector as cs_mod
from utils.ComponentSelector import ComponentSelector, CompoundLoader


class TestOMChemSetup(unittest.TestCase):

    def _load_setup_module(self, mod_name):
        setup_path = os.path.join(PROJECT_ROOT, "src", "main", "python", "OMChem", "setup.py")
        spec = importlib.util.spec_from_file_location(mod_name, setup_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_setup_all_branches(self):
        # 1. Success path: omc found, idl exists, omniidl returns 0
        with patch("setuptools.setup") as mock_setup, \
             patch("distutils.spawn.find_executable", return_value="/opt/openmodelica/bin/omc"), \
             patch("os.path.exists", return_value=True), \
             patch("subprocess.call", return_value=0):
            mod = self._load_setup_module("omchem_setup_ok")
            mock_setup.assert_called_once()

        # 2. ImportError fallback to distutils.core.setup (lines 3-4)
        real_import = __import__

        def fake_import(name, *args, **kwargs):
            if name == "setuptools":
                raise ImportError("no setuptools")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=fake_import), \
             patch("distutils.core.setup") as mock_dist_setup, \
             patch("distutils.spawn.find_executable", return_value="/opt/openmodelica/bin/omc"), \
             patch("os.path.exists", return_value=True), \
             patch("subprocess.call", return_value=0):
            self._load_setup_module("omchem_setup_distutils")
            mock_dist_setup.assert_called_once()

        # 3. Missing omhome with existing OMPythonIDL -> warning printed (no exception)
        with patch("distutils.spawn.find_executable", return_value=None), \
             patch.dict(os.environ, {}, clear=True), \
             patch("os.path.exists", return_value=True):
            mod.generateIDL()

        # 4. Missing omhome without OMPythonIDL -> raises Exception
        with patch("os.path.exists", return_value=False), \
             patch("distutils.spawn.find_executable", return_value=None), \
             patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(Exception):
                mod.generateIDL()

        # 5. omhome found via env var, but idl file does not exist -> warning
        def exists_idl_missing(path):
            return path.endswith("__init__.py")

        with patch.dict(os.environ, {"OPENMODELICAHOME": "/fake/om"}), \
             patch("distutils.spawn.find_executable", side_effect=RuntimeError("boom")), \
             patch("os.path.exists", side_effect=exists_idl_missing):
            mod.generateIDL()

        # 6. idl exists, but omniidl returns non-zero object -> warning (lines 35-36)
        with patch.dict(os.environ, {"OPENMODELICAHOME": "/fake/om"}), \
             patch("distutils.spawn.find_executable", return_value=None), \
             patch("os.path.exists", return_value=True), \
             patch.object(mod, "call", return_value=MagicMock()):
            mod.generateIDL()


class TestIntroPageLaunch(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_launch_intro_and_callbacks(self):
        created_pages = []
        orig_cls = Intro_page.IntroPage

        class CapturingIntroPage(orig_cls):
            def __init__(self, on_next, on_cancel):
                super().__init__(on_next, on_cancel)
                self._on_next = on_next
                self._on_cancel = on_cancel
                created_pages.append(self)

        mock_qapp_inst = MagicMock()
        mock_qapp_inst.exec_.return_value = 0

        with patch.object(Intro_page, "QApplication", return_value=mock_qapp_inst), \
             patch.object(Intro_page, "IntroPage", CapturingIntroPage), \
             patch.object(Intro_page.QMessageBox, "information") as mock_info, \
             patch.object(Intro_page.QMessageBox, "warning") as mock_warn, \
             patch.object(Intro_page.sys, "exit", side_effect=SystemExit(0)):
            with self.assertRaises(SystemExit):
                Intro_page.launch_intro()

            self.assertEqual(len(created_pages), 1)
            page = created_pages[0]
            page._on_next()
            mock_info.assert_called_once()
            page._on_cancel()
            mock_warn.assert_called_once()
            mock_qapp_inst.quit.assert_called_once()
            page.close()


class TestComponentSelectorFullCoverage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        cs_mod.compound_selected.clear()

    def tearDown(self):
        cs_mod.compound_selected.clear()

    def test_compound_loader_edge_cases(self):
        class WeirdDB:
            name = "chemsep"

            def __init__(self):
                self.calls = 0

            def get_comp_name_list(self):
                class PartialList(list):
                    def __contains__(self, item):
                        if item == "Ghost(chemsep)":
                            return False
                        return super().__contains__(item)
                return PartialList(["Water(chemsep)", "Ghost(chemsep)"])

            def get_value(self, comp, prop):
                if comp == "Ghost":
                    raise ValueError("corrupt entry")
                return "7732-18-5"

        loader = CompoundLoader([WeirdDB()])
        received = []
        loader.data_loaded.connect(received.append)
        loader.run()
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0][0]["Name"], "Water")

    def test_component_selector_remaining_branches(self):
        # Fallback QLineEdit discovery inside __init__ when lineEdit_2 is absent (lines 95-99)
        def minimal_setup_ui(self_dlg, target):
            self_dlg.tableWidget = QtWidgets.QTableWidget(self_dlg)
            self_dlg.pushButton = QtWidgets.QPushButton(self_dlg)
            self_dlg.pushButton_2 = QtWidgets.QPushButton(self_dlg)
            self_dlg.lineEdit = QtWidgets.QLineEdit(self_dlg)
            self_dlg.lineEdit.setObjectName("searchBox")
            added = QtWidgets.QLineEdit(self_dlg)
            added.setObjectName("selectedCompoundsEdit")

        with patch.object(CompoundLoader, "start"), \
             patch.object(ComponentSelector, "setupUi", minimal_setup_ui):
            dlg_fallback = ComponentSelector()
            self.assertEqual(dlg_fallback.added_lineedit.objectName(), "selectedCompoundsEdit")
            dlg_fallback.close()

        with patch.object(CompoundLoader, "start"):
            dlg = ComponentSelector()

        sample_data = [
            {"Name": "Water", "CAS": "7732-18-5", "Formula": "H2O", "MW": "18.015"},
            {"Name": "Ethanol", "CAS": "64-17-5", "Formula": "C2H6O", "MW": "46.07"},
        ]
        dlg.on_data_loaded(sample_data)

        # on_completer_selected (lines 184-185)
        dlg.on_completer_selected("Water")
        self.assertEqual(dlg.lineEdit.text(), "Water")

        # add_to_table exception path (lines 167-168)
        dlg.add_to_table(None)

        # on_checkbox_state_changed ValueError path when list lacks item (lines 200-201)
        dlg.selected_names_set.add("Water")
        dlg.selected_names_list.clear()
        dlg.on_checkbox_state_changed("Water", QtCore.Qt.Unchecked)
        self.assertNotIn("Water", dlg.selected_names_set)

        # showEvent triggers sync_state when compounds_data is non-empty (line 243)
        cs_mod.compound_selected.extend(["Ethanol(chemsep)"])
        dlg.show()
        self.app.processEvents()
        self.assertIn("Ethanol", dlg.selected_names_set)

        # is_compound_selected (line 268)
        sys.modules[dlg.__class__.__module__].compound_selected.append("Water(chemsep)")
        self.assertTrue(dlg.is_compound_selected())

        # get_compounds exception path (lines 256-258)
        orig_list = cs_mod.compound_selected
        try:
            del cs_mod.__dict__["compound_selected"]
            self.assertEqual(dlg.get_compounds(), [])
        finally:
            cs_mod.__dict__["compound_selected"] = orig_list

        dlg.close()


if __name__ == "__main__":
    unittest.main()
