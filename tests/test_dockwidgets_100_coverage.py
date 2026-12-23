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

import python.utils.Container
from python.DockWidgets.DockWidget import BaseDockWidget, DockWidget, debug_parent_thread
from python.DockWidgets.DockWidgetCompoundSeparator import DockWidgetCompoundSeparator
from python.DockWidgets.DockWidgetCompressorExpander import DockWidgetCompressorExpander
from python.DockWidgets.DockWidgetDistillationColumn import DockWidgetDistillationColumn
from python.DockWidgets.DockWidgetFlash import DockWidgetFlash
from python.DockWidgets.DockWidgetMaterialStream import DockWidgetMaterialStream
from python.DockWidgets.DockWidgetMixer import DockWidgetMixer
from python.DockWidgets.DockWidgetShortcutColumn import DockWidgetShortcutColumn
from python.DockWidgets.DockWidgetSplitter import DockWidgetSplitter
from python.utils.ComponentSelector import compound_selected
from python.utils.Container import Container
from python.utils.Streams import MaterialStream
from python.utils.UnitOperations import (
    AdiabaticCompressor,
    CompoundSeparator,
    DistillationColumn,
    Flash,
    Heater,
    Mixer,
    ShortcutColumn,
    Splitter,
    Valve,
)


class TestDockWidgets100Coverage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self._mb_patch = patch("PyQt5.QtWidgets.QMessageBox.about")
        self._mb_patch.start()
        compound_selected.clear()
        compound_selected.extend(["Water(chemsep)", "Ethanol(chemsep)"])
        self.tb = QtWidgets.QTextBrowser()
        self.gv = QtWidgets.QGraphicsView()
        self.container = Container(self.tb, self.gv)
        self.gv.setScene(self.container.graphics.scene)

    def tearDown(self):
        compound_selected.clear()
        self._mb_patch.stop()

    def test_base_and_generic_dockwidget_branches(self):
        # debug_parent_thread with QApplication=None (line 19)
        with patch("python.DockWidgets.DockWidget.QApplication.instance", return_value=None):
            debug_parent_thread(self.tb, "nowhere")

        # BaseDockWidget closeEvent & _autosize edge cases (lines 54, 58, 109-115)
        base = BaseDockWidget()
        base.container = None
        base.closeEvent(None)
        base._autosize()  # content is None -> line 79

        mw = QtWidgets.QMainWindow()
        docked = BaseDockWidget(mw)
        docked.setWidget(QtWidgets.QWidget())
        mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, docked)
        docked._autosize()
        with patch.object(docked, "widget", side_effect=RuntimeError("autosize err")):
            docked._autosize()
        mw.close()

        # get_node_item via scene fallback (lines 222-232) & duplicate name check (line 280)
        v1 = Valve(); v1.name = "V_Base1"
        v2 = Valve(); v2.name = "V_Base2"
        dw1 = DockWidget(v1.name, v1.type, v1, self.container)
        dw2 = DockWidget(v2.name, v2.type, v2, self.container)
        self.container.unit_operations.extend([v1, v2])

        fake_node = MagicMock()
        fake_node.dock_widget = dw1
        fake_node.obj = v1
        with patch("python.utils.Graphics.lst", []), \
             patch.object(self.container.graphics.scene, "items", return_value=[fake_node]):
            self.assertIs(dw1.get_node_item(), fake_node)

        with patch("PyQt5.QtWidgets.QMessageBox.warning") as mock_warn:
            dw1.le_name.setText("V_Base2")
            self.assertFalse(dw1.rename_component())
            mock_warn.assert_called()

        # EngStm rename & result_data prefix update (lines 330-331, 348-349)
        h = Heater(); h.name = "H_Rename"; h.EngStms = MagicMock()
        dwh = DockWidget(h.name, h.type, h, self.container)
        self.container.unit_operations.append(h)
        self.container.result = [["H_Rename.Q"], [100.0]]
        self.container.flowsheet = MagicMock(); self.container.flowsheet.result_data = [["H_Rename.Q"], [100.0]]
        dwh.le_name.setText("H_Renamed")
        self.assertTrue(dwh.rename_component())
        self.assertEqual(h.EngStms.name, "EngStmH_Renamed")

        # DockWidget modes fallback, None variable value, param failure & results failure (427, 464, 516, 542-551, 582-588)
        v1.modes_list = []
        v1.variables["Pout"]["value"] = None
        with patch.object(v1, "param_getter", return_value={"Pout": None}):
            dw_nomodes = DockWidget(v1.name, v1.type, v1, self.container)
        self.assertEqual(v1.variables["Pout"]["value"], 1)

        with patch.object(dw_nomodes, "check_and_rename_if_needed", return_value=False):
            dw_nomodes.param()

        dw_nomodes.show()
        dw_nomodes.container = None
        dw_nomodes.param()  # hits scrollbar except pass (line 542)

        dw_nomodes.input_dict = None
        dw_nomodes.param()  # hits outer except (lines 549-551)

        dw_nomodes.container = self.container
        self.container.result = None
        dw_nomodes.results_category(v1.name)  # hits results except (lines 586-588)

    def test_flash_compound_sep_mixer_dist_shortcut_branches(self):
        # --- Flash ---
        fl = Flash(); fl.name = "FL_1"
        dw_fl = DockWidgetFlash(fl.name, fl.type, fl, self.container)
        with patch.object(dw_fl, "check_and_rename_if_needed", return_value=False):
            dw_fl.param()
        dw_fl.container = None
        dw_fl.param()
        dw_fl.input_dict = None
        dw_fl.param()
        dw_fl.cb1 = None
        dw_fl.input_params_list()

        # --- CompoundSeparator ---
        cs = CompoundSeparator(); cs.name = "CS_1"
        cs.SepFact_Mode = "Mass"; cs.variables[list(cs.variables.keys())[0]]["value"] = "Mass"
        dw_cs = DockWidgetCompoundSeparator(cs.name, cs.type, cs, self.container)
        with patch.object(dw_cs, "check_and_rename_if_needed", return_value=False):
            dw_cs.param()
        dw_cs.container = None
        dw_cs.param()
        dw_cs.input_dict = None
        dw_cs.param()
        dw_cs.lst = None
        dw_cs.input_params_list()


        # --- Mixer ---
        mx = Mixer(); mx.name = "MX_1"
        dw_mx = DockWidgetMixer(mx.name, mx.type, mx, self.container)
        with patch.object(dw_mx, "check_and_rename_if_needed", return_value=False):
            dw_mx.param()
        dw_mx.container = None
        dw_mx.param()
        dw_mx.input_dict = None
        dw_mx.param()
        dw_mx.ni_combo = None
        dw_mx.input_params_list()

        # --- DistillationColumn ---
        dc = DistillationColumn(); dc.name = "DC_1"
        dw_dc = DockWidgetDistillationColumn(dc.name, dc.type, dc, self.container)
        with patch("python.DockWidgets.DockWidgetDistillationColumn.QMessageBox.warning"):
            with patch.object(dw_dc, "check_and_rename_if_needed", return_value=False):
                dw_dc.param()
            dw_dc.container = None
            dw_dc.param()
            dw_dc.input_dict = None
            dw_dc.param()
        dw_dc.cb1 = None
        dw_dc.input_params_list()
        dw_dc.results_category(dc.name)

        # --- ShortcutColumn ---
        sc = ShortcutColumn(); sc.name = "SC_1"
        dw_sc = DockWidgetShortcutColumn(sc.name, sc.type, sc, self.container)
        with patch.object(dw_sc, "check_and_rename_if_needed", return_value=False):
            dw_sc.param()
        dw_sc.container = None
        dw_sc.param()
        dw_sc.input_dict = None
        dw_sc.param()
        dw_sc.cb1 = None
        dw_sc.input_params_list()
        dw_sc.results_category(sc.name)

    def test_compressor_expander_branches(self):
        comp = AdiabaticCompressor(); comp.name = "AC_1"
        dw_ac = DockWidgetCompressorExpander(comp.name, comp.type, comp, self.container)
        with patch.object(dw_ac, "check_and_rename_if_needed", return_value=False):
            dw_ac.param()
        dw_ac.show()
        dw_ac.container = None
        dw_ac.param()
        dw_ac.input_dict = None
        dw_ac.param()
        dw_ac.cbTP = None
        dw_ac.input_params_list()
        comp.modes_list = []
        with patch.object(comp, "param_getter", return_value={"eta": 75}):
            dw_ac.modes()
        dw_ac.results_category(comp.name)

    def test_material_stream_and_splitter_branches(self):
        # --- MaterialStream ---
        ms = MaterialStream(); ms.name = "MS_DW1"
        dw_ms = DockWidgetMaterialStream(ms.name, ms.type, ms, self.container)
        dw_ms._has_autosized = False
        dw_ms._autosize()
        with patch.object(dw_ms, "check_and_rename_if_needed", return_value=False):
            dw_ms.param()
        dw_ms.show()
        dw_ms.container = None
        dw_ms.param()

        # equalize & normalize error paths
        dw_ms.x_pclist = None
        dw_ms.equalize()
        dw_ms.normalize()

        # no-modes branch & mode_selection/update_compounds/results exception paths
        ms.modes_list = []
        with patch.object(ms, "param_getter", return_value={"T": 300}):
            dw_ms.modes()
        dw_ms.formLayout = None
        dw_ms.mode_selection()
        dw_ms.input_params_list()
        dw_ms.comp_gb = None
        dw_ms.update_compounds()
        dw_ms.results_category(ms.name)

        # --- Splitter ---
        sp = Splitter(); sp.name = "SP_DW1"
        dw_sp = DockWidgetSplitter(sp.name, sp.type, sp, self.container)
        dw_sp._has_autosized = False
        dw_sp._autosize()
        with patch.object(dw_sp, "check_and_rename_if_needed", return_value=False):
            dw_sp.param()

        # Negative value, Mass_Flow missing inlet, Mass_Flow mismatch, and zero auto-distribute
        with patch("PyQt5.QtWidgets.QMessageBox.warning"):
            dw_sp.stream_edits[0].setText("-1")
            dw_sp.param()

            dw_sp.cb2.setCurrentText("Mass_Flow")
            dw_sp.stream_edits[0].setText("10")
            dw_sp.stream_edits[1].setText("10")
            dw_sp.param()

            with patch.object(dw_sp, "get_input_flow", return_value=50.0):
                dw_sp.stream_edits[0].setText("10")
                dw_sp.stream_edits[1].setText("10")
                dw_sp.param()

                dw_sp.stream_edits[0].setText("0")
                dw_sp.stream_edits[1].setText("0")
                dw_sp.param()

        # normalize_streams Mass_Flow connected & missing inlet, auto_distribute negative flow
        with patch("PyQt5.QtWidgets.QMessageBox.warning"):
            dw_sp.cb2.setCurrentText("Mass_Flow")
            dw_sp.stream_edits[0].setText("10")
            dw_sp.stream_edits[1].setText("10")
            dw_sp.normalize_streams()
            with patch.object(dw_sp, "get_input_flow", return_value=100.0):
                dw_sp.normalize_streams()
            with patch.object(dw_sp, "get_input_flow", return_value=-5.0):
                dw_sp.auto_distribute_from_input()

        # Exception guards in Splitter
        dw_sp.no_combo = None
        dw_sp.on_output_count_changed()
        dw_sp.equalize_streams()
        dw_sp.cb2 = None
        dw_sp.fun()
        dw_sp.normalize_streams()
        dw_sp.auto_distribute_from_input()
        dw_sp.l1 = None
        dw_sp.input_params_list()



    def test_final_dockwidgets_100(self):
        # 1. DockWidget.py remaining lines
        debug_parent_thread(self.tb, "active_app")

        v_ok = Valve(); v_ok.name = "V_Close"
        dw_close = DockWidget(v_ok.name, v_ok.type, v_ok, self.container)
        dw_close.closeEvent(None)

        # disconnect_line (line 187) & get_node_item returning None (line 244)
        fake_line = MagicMock()
        fake_line.scene.return_value = self.container.graphics.scene
        with patch.object(self.container, "delete") as mock_del:
            dw_close.disconnect_line(fake_line)
            mock_del.assert_called_once_with([fake_line])

        with patch("python.utils.Graphics.lst", []),              patch.object(self.container.graphics.scene, "items", return_value=[]):
            dw_close.node_item = None
            self.assertIsNone(dw_close.get_node_item())

        # rename_component with EngStm1/EngStm2 and result_data prefix update (lines 281-282, 330-331, 348-349)
        dc_r = Valve(); dc_r.name = "DC_Ren"
        dc_r.EngStm1 = MagicMock(); dc_r.EngStm2 = MagicMock()
        dw_dcr = DockWidget(dc_r.name, dc_r.type, dc_r, self.container)
        self.container.unit_operations.append(dc_r)
        self.container.result = [["DC_Ren.Pout"], [350.0]]
        self.container.flowsheet = MagicMock()
        self.container.flowsheet.result_data = [["DC_Ren.Pout"], [350.0]]
        dw_dcr.le_name.setText("DC_RenNew")
        self.assertTrue(dw_dcr.rename_component())
        self.assertEqual(dc_r.EngStm1.name, "EngStm1DC_RenNew")
        self.assertEqual(dc_r.EngStm2.name, "EngStm2DC_RenNew")

        # DockWidget.__init__ when tab already has a layout (lines 427-434) & invalid mode (464-465)
        v_ok.mode = "NON_EXISTENT_MODE"
        orig_setup = DockWidget.setupUi
        def setup_with_tab_layout(inst, widget):
            orig_setup(inst, widget)
            if inst.tab.layout() is None:
                QtWidgets.QVBoxLayout(inst.tab)
        with patch.object(DockWidget, "setupUi", side_effect=setup_with_tab_layout, autospec=True):
            dw_tab = DockWidget(v_ok.name, v_ok.type, v_ok, self.container)

        # DockWidget.param empty field (line 516), visible scrollbar except (542-544), results_category hit (582-583)
        first_key = next(iter(dw_tab.input_dict))
        dw_tab.input_dict[first_key].setText("")
        dw_tab.param()
        dw_tab.input_dict[first_key].setText("101325")
        dw_tab.show()
        dw_tab.container = None
        dw_tab.param()

        dw_tab.container = self.container
        self.container.unit_operations.append(v_ok)
        v_key = next(iter(v_ok.variables))
        self.container.result = [[f"{v_ok.name}.{v_key}"], [101325.0]]
        dw_tab.results_category(v_ok.name)

        # 2. Visible scrollbar except blocks in Flash, CompoundSeparator, Mixer, DistillationColumn, ShortcutColumn
        with patch("python.DockWidgets.DockWidgetDistillationColumn.QMessageBox.warning"):
            for cls_op, cls_dw in [
                (Flash, DockWidgetFlash),
                (CompoundSeparator, DockWidgetCompoundSeparator),
                (Mixer, DockWidgetMixer),
                (DistillationColumn, DockWidgetDistillationColumn),
                (ShortcutColumn, DockWidgetShortcutColumn),
            ]:
                op = cls_op(); op.name = f"{op.type}_Vis"
                dw = cls_dw(op.name, op.type, op, self.container)
                dw.show()
                dw.container = None
                dw.param()

        # 3. DockWidgetCompressorExpander remaining lines (34-39, 56-57, 103, 134)
        comp = AdiabaticCompressor(); comp.name = "AC_Vis"
        orig_ce_setup = DockWidgetCompressorExpander.setupUi
        def ce_setup_tab_layout(inst, widget):
            orig_ce_setup(inst, widget)
            if inst.tab.layout() is None:
                QtWidgets.QVBoxLayout(inst.tab)
        with patch.object(DockWidgetCompressorExpander, "setupUi", side_effect=ce_setup_tab_layout, autospec=True):
            dw_ce = DockWidgetCompressorExpander(comp.name, comp.type, comp, self.container)
        dw_ce.input_dict = {None: None}
        dw_ce.input_params_list()
        dw_ce.param()

        # 4. DockWidgetMaterialStream remaining lines (76, 86-87, 158-159, 291-292, 298-299, 307, 518-521, 553-554)
        ms = MaterialStream(); ms.name = "MS_Final"
        with patch.object(sys, "frozen", True, create=True),              patch.object(sys, "_MEIPASS", "Z:/nonexistent_meipass", create=True):
            dw_ms = DockWidgetMaterialStream(ms.name, ms.type, ms, self.container)

        mw = QtWidgets.QMainWindow()
        mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, dw_ms)
        dw_ms._has_autosized = False
        dw_ms._autosize()
        with patch.object(dw_ms.tabWidget, "adjustSize", side_effect=RuntimeError("ms autosize")):
            dw_ms._has_autosized = False
            dw_ms._autosize()
        mw.close()

        # param() empty x_pclist & empty input_dict field (lines 291-292, 307)
        dw_ms.x_pclist[0].setText("")
        dw_ms.param()
        dw_ms.x_pclist[0].setText("0.5")
        dw_ms.x_pclist[1].setText("0.5")
        for k, w in dw_ms.input_dict.items():
            if isinstance(w, QtWidgets.QLineEdit):
                w.setText("")
                break
        dw_ms.param()

        # normalize() zero total -> show_error (lines 553-554)
        for le in dw_ms.x_pclist:
            le.setText("0")
        dw_ms.normalize()

        # results_category with Pvap_c[1] & parent().container tooltip update (lines 518-521)
        self.container.unit_operations.append(ms)
        ms.variables["Pvap_c[1]"] = {"name": "Pvap 1", "value": 1000, "unit": "Pa"}
        self.container.result = [[f"{ms.name}.Pvap_c[1]"], [101325.0]]
        parent_holder = QtWidgets.QWidget()
        parent_holder.container = self.container
        fake_ms_item = MagicMock()
        fake_ms_item.obj = ms
        with patch.object(self.container.graphics.graphicsView, "items", return_value=[fake_ms_item]):
            dw_ms.setParent(parent_holder)
            dw_ms.results_category(ms.name)

        # 5. DockWidgetSplitter remaining lines (105, 797, 902-909, 1052-1054, 1092-1099, 1108, 1159-1161, 1234-1236)
        sp = Splitter(); sp.name = "SP_Final"
        dw_sp = DockWidgetSplitter(sp.name, sp.type, sp, self.container)
        dw_sp.cb2.setCurrentText("Split_Ratio")
        self.assertEqual(dw_sp.get_stream_unit(), "")

        # get_input_flow Mass_Flow & node_item not found (lines 797, 902-909)
        self.assertIsNone(dw_sp.get_input_flow("Mass_Flow"))
        fake_sp_node = MagicMock()
        fake_sp_node.obj = sp
        fake_sock = MagicMock()
        fake_line_sp = MagicMock()
        fake_line_sp.source.parent.obj.variables = {"Fm_p[1]": {"value": 42.5}}
        fake_sock.in_lines = [fake_line_sp]
        fake_sp_node.input = [fake_sock]
        with patch.object(self.container.graphics.graphicsView, "items", return_value=[fake_sp_node]):
            self.assertEqual(dw_sp.get_input_flow("Mass_Flow"), 42.5)

        with patch("PyQt5.QtWidgets.QMessageBox.warning"):
            # Empty stream edit -> line 1052-1054
            dw_sp.stream_edits[0].setText("")
            dw_sp.param()

            # Split_Ratio sum != 1.0 -> lines 1092-1099
            dw_sp.cb2.setCurrentText("Split_Ratio")
            dw_sp.stream_edits[0].setText("0.2")
            dw_sp.stream_edits[1].setText("0.2")
            dw_sp.param()

            # ValueError on non-numeric -> lines 1159-1161
            dw_sp.stream_edits[0].setText("not_a_number")
            dw_sp.param()

        # Valid Molar_Flow with node_item in graphicsView -> line 1108
        dw_sp.cb2.setCurrentText("Molar_Flow")
        dw_sp.stream_edits[0].setText("25.0")
        dw_sp.stream_edits[1].setText("25.0")
        fake_out_sock = MagicMock()
        fake_out_sock.id = 1
        fake_out_line = MagicMock()
        fake_out_line.target.parent = MagicMock(spec=["parent"])
        fake_out_line.target.parent.parent.obj.name = "DownstreamUnit"
        fake_out_sock.out_lines = [fake_out_line]
        fake_sp_node.output = [fake_out_sock]
        with patch.object(dw_sp, "get_input_flow", return_value=50.0),              patch.object(self.container.graphics.graphicsView, "items", return_value=[fake_sp_node]):
            dw_sp.param()
            dw_sp.update_connected_component_names()

        # Splitter _autosize inside QMainWindow (lines 1185-1195)
        mw2 = QtWidgets.QMainWindow()
        mw2.addDockWidget(QtCore.Qt.LeftDockWidgetArea, dw_sp)
        dw_sp._has_autosized = False
        dw_sp._autosize()
        mw2.close()


if __name__ == "__main__":
    unittest.main()
