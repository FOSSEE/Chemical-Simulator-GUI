import importlib.util
import os
import pickle
import runpy
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
for p in [os.path.join(PROJECT_ROOT, 'src', 'main'), os.path.join(PROJECT_ROOT, 'src', 'main', 'python')]:
    if p not in sys.path:
        sys.path.insert(0, p)

from PyQt5 import QtWidgets

import mainApp
from OMChem.Flowsheet import Flowsheet
from python.utils.ComponentSelector import ComponentSelector, CompoundLoader
from python.utils.NumberFormatting import format_result
from python.utils.Streams import MaterialStream
from python.utils.UnitOperations import Heater


class TestCoreAndUtils100Coverage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_number_formatting_non_finite(self):
        self.assertEqual(format_result(float("nan")), "nan")
        self.assertEqual(format_result(float("inf")), "inf")

    def test_streams_none_dockwidget(self):
        ms = MaterialStream()
        ms.disableInputDataTab(None)
        ms.enableInputDataTab(None)

    def test_unit_operations_none_mode_value(self):
        h = Heater()
        h.name = "H_NoneMode"
        h.mode = "Tout"
        h.variables["Tout"]["value"] = None
        eqn = h.OM_Flowsheet_Equation()
        self.assertIn("H_NoneMode.Tout = 1;", eqn)

    def test_flowsheet_linux_and_popen(self):
        fs = Flowsheet()
        fs.sim_method = "Eqn"
        with patch("platform.system", return_value="Linux"), \
             patch("os.path.exists", return_value=True), \
             patch("os.remove"), \
             patch("OMChem.Flowsheet.Popen") as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = (b"ok", b"")
            mock_proc.returncode = 0
            mock_popen.return_value = mock_proc
            try:
                fs.send_for_simulation_Eqn([])
            except Exception:
                pass
            mock_popen.assert_called_once()
            self.assertEqual(mock_popen.call_args[0][0][0], "/usr/bin/omc")

    def test_mainapp_open_material_stream_tooltip(self):
        ms = MaterialStream()
        ms.name = "MS_OpenTooltip"
        snap = {
            "items": [{"obj": ms, "pos": (100, 100), "width": 50, "height": 50}],
            "connections": [],
            "partial_connections": [],
            "compounds": ["Water(chemsep)"],
            "result": None,
        }
        with tempfile.NamedTemporaryFile(suffix=".sim", delete=False) as tf:
            pickle.dump(snap, tf)
            sim_path = tf.name

        try:
            with patch.object(CompoundLoader, "start"):
                win = mainApp.MainApp()
                win.open(file_path=sim_path)
                win.close()
        finally:
            if os.path.exists(sim_path):
                os.remove(sim_path)

    def test_component_selector_cancel_and_loader_exc(self):
        class BrokenValueDB:
            name = "chemsep"
            def get_comp_name_list(self):
                return ["Broken(chemsep)"]
            def get_value(self, comp, prop):
                raise RuntimeError("bad db row")

        loader = CompoundLoader([BrokenValueDB()])
        out = []
        loader.data_loaded.connect(out.append)
        loader.run()
        self.assertEqual(out, [[]])

        with patch.object(CompoundLoader, "start"):
            dlg = ComponentSelector()
            dlg.cancel()
            self.assertEqual(dlg.result(), QtWidgets.QDialog.Rejected)
            dlg.close()

    def test_landing_page_main_and_import_fallback(self):
        lp_path = os.path.join(PROJECT_ROOT, "src", "main", "python", "Landing_page.py")

        # 1. Import fallback lines 29-31
        orig_import = __import__
        def block_graphics(name, *args, **kwargs):
            if name == "python.utils.Graphics":
                raise ImportError("blocked")
            return orig_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=block_graphics):
            spec = importlib.util.spec_from_file_location("landing_fallback_test", lp_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertIsNone(mod._dock_widget_lst)
            self.assertIsNone(mod._node_lst)

        # 2. __main__ guard lines 414-420 (non-admin, admin, and non-Windows)
        real_desktop = QtWidgets.QApplication.desktop()
        mock_qapp = MagicMock()
        mock_qapp.exec_.return_value = 0
        mock_qapp.desktop.return_value = real_desktop
        fake_pyuac = MagicMock()
        fake_pyuac.isUserAdmin.return_value = False
        for is_admin, plat in [(False, "Windows"), (True, "Windows"), (True, "Linux")]:
            fake_pyuac.isUserAdmin.return_value = is_admin
            with patch.dict(sys.modules, {"pyuac": fake_pyuac}), \
                 patch("platform.system", return_value=plat), \
                 patch("PyQt5.QtWidgets.QApplication", return_value=mock_qapp) as mock_qapp_cls:
                mock_qapp_cls.desktop.return_value = real_desktop
                if not is_admin and plat == "Windows":
                    runpy.run_path(lp_path, run_name="__main__")
                    fake_pyuac.runAsAdmin.assert_called_once()
                else:
                    with self.assertRaises(SystemExit):
                        runpy.run_path(lp_path, run_name="__main__")


if __name__ == "__main__":
    unittest.main()
