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
from python.utils.Container import Container
from python.utils.Graphics import NodeItem, NodeLine, NodeSocket, findMainWindow, lst, dock_widget_lst
from python.utils.ComponentSelector import compound_selected
from python.utils.Streams import MaterialStream
from python.utils.UnitOperations import (
    AdiabaticCompressor,
    CompoundSeparator,
    DistillationColumn,
    Mixer,
    ShortcutColumn,
    Splitter,
    Valve,
)
from python.DockWidgets.DockWidget import DockWidget
from python.DockWidgets.DockWidgetCompoundSeparator import DockWidgetCompoundSeparator
from python.DockWidgets.DockWidgetCompressorExpander import DockWidgetCompressorExpander
from python.DockWidgets.DockWidgetDistillationColumn import DockWidgetDistillationColumn
from python.DockWidgets.DockWidgetMaterialStream import DockWidgetMaterialStream
from python.DockWidgets.DockWidgetMixer import DockWidgetMixer
from python.DockWidgets.DockWidgetShortcutColumn import DockWidgetShortcutColumn
from python.DockWidgets.DockWidgetSplitter import DockWidgetSplitter


class TestFinal100Coverage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self._mb_patch = patch("PyQt5.QtWidgets.QMessageBox.about")
        self._mb_patch.start()
        # Submit errors now open a warning box; a real modal box would crash a headless run
        warn_patch = patch("PyQt5.QtWidgets.QMessageBox.warning")
        warn_patch.start()
        self.addCleanup(warn_patch.stop)
        compound_selected.clear()
        compound_selected.extend(["Water(chemsep)", "Ethanol(chemsep)"])
        self.tb = QtWidgets.QTextBrowser()
        self.gv = QtWidgets.QGraphicsView()
        self.container = Container(self.tb, self.gv)
        self.gv.setScene(self.container.graphics.scene)

    def tearDown(self):
        compound_selected.clear()
        self._mb_patch.stop()

    def test_container_and_graphics_remaining_lines(self):
        # 1. Container.py lines 446-447: OpenModelica error detail formatting
        self.container._simulation_nodes = []
        with patch("python.utils.Container.Flowsheet") as mock_fs_cls, \
             patch.object(self.container, "disableInterfaceforSimulation"):
            mock_fs = MagicMock()
            mock_fs.simulate_SM.side_effect = RuntimeError("omc crash")
            mock_fs.last_error = "Line 1: Syntax error\nLine 2: Undefined var"
            mock_fs_cls.return_value = mock_fs
            self.container.simulate("SM")
            self.assertIn("OpenModelica Error:", self.tb.toHtml())

        # 2. Graphics.py load_canvas & load_canvas_from_snapshot edge cases (137, 149, 416)
        v1 = Valve(); v1.name = "V_G1"
        v2 = Valve(); v2.name = "V_G2"
        v1.output_stms = {99: v2}
        with patch.object(self.container.graphics, "create_node_item", return_value=None):
            self.container.graphics.load_canvas([v1], self.container)
            self.container.graphics.load_canvas_from_snapshot({"items": [{"obj": v1}]}, self.container)

        # Missing socket id 99 -> line 149
        self.container.graphics.load_canvas([v1, v2], self.container)

        # 3. NodeSocket.mouseMoveEvent & mouseReleaseEvent Splitter hooks (1148-1177, 1205-1234)
        ms_src = MaterialStream(); ms_src.name = "MS_G1"
        sp = Splitter(); sp.name = "SP_G1"
        n_ms = self.container.add_unit_operation(ms_src)
        n_sp = self.container.add_unit_operation(sp)

        op_sock = n_ms.output[0]
        in_sock = n_sp.input[0]

        dummy_line = NodeLine(QtCore.QPointF(0, 0), QtCore.QPointF(10, 10), "op")
        op_sock.other_line = dummy_line
        in_sock.other_line = dummy_line

        ev_move = MagicMock()
        ev_move.scenePos.return_value = QtCore.QPointF(5, 5)
        ev_move.pos.return_value = QtCore.QPointF(5, 5)

        op_sock.mouseMoveEvent(ev_move)
        in_sock.mouseMoveEvent(ev_move)
        op_sock.type = "unknown"
        with patch.object(QtWidgets.QGraphicsItem, "mouseMoveEvent"):
            op_sock.mouseMoveEvent(ev_move)
        op_sock.type = "op"
        op_sock.other_line = None
        in_sock.other_line = None

        # Case 1 release onto Splitter input socket (1205-1206, 1217-1218)
        op_sock.new_line = NodeLine(op_sock.get_center(), in_sock.get_center(), "op")
        self.container.scene.addItem(op_sock.new_line)
        ev_rel = MagicMock()
        ev_rel.scenePos.return_value = in_sock.get_center()
        with patch.object(self.container.scene, "items", return_value=[in_sock]):
            op_sock.mouseReleaseEvent(ev_rel)

        # Clean line and test Case 2 release from Splitter input socket onto MaterialStream output socket (1233-1234)
        self.container.delete(list(in_sock.in_lines))
        in_sock.new_line = NodeLine(op_sock.get_center(), in_sock.get_center(), "in")
        self.container.scene.addItem(in_sock.new_line)
        ev_rel2 = MagicMock()
        ev_rel2.scenePos.return_value = op_sock.get_center()
        with patch.object(self.container.scene, "items", return_value=[op_sock]):
            in_sock.mouseReleaseEvent(ev_rel2)

        # 4. NodeItem methods (1834-1835, 1998, 2187-2189, 2212-2214, 2509, 2541)
        n_sp.update_input_ports(len(n_sp.input))  # no-op same count -> 1834-1835
        n_sp.update_output_ports(1)  # clamped to 2 -> 1998

        with patch.object(QtWidgets.QGraphicsItem, "hoverEnterEvent"), \
             patch.object(QtWidgets.QGraphicsItem, "hoverLeaveEvent"):
            n_sp.hoverEnterEvent(None)
            n_sp.hoverLeaveEvent(None)

        # _reroute_material_stream with line.target = None -> line 2509
        n_ms._reroute_material_stream("destination")

        # findMainWindow returning None -> line 2541
        self.assertIsNone(findMainWindow(object()))

    def test_remaining_dockwidgets_lines(self):
        # 1. DockWidget.py remaining lines
        v = Valve(); v.name = "V_Rem"
        dw = DockWidget(v.name, v.type, v, self.container)

        # closeEvent exception (62-63)
        dw.container = object()
        dw.closeEvent(None)
        dw.container = self.container

        # disconnect_line (187)
        line = MagicMock()
        line.scene.return_value = self.container.scene
        with patch.object(self.container, "delete") as mock_del:
            dw.disconnect_line(line)
            mock_del.assert_called_once_with([line])

        # get_node_item exception branches (222-223, 231-232, 244)
        dw.node_item = None
        with patch("python.utils.Graphics.lst", None), \
             patch.object(self.container.graphics.scene, "items", side_effect=RuntimeError("scene err")):
            self.assertIsNone(dw.get_node_item())

        # rename_component with lst=None (281-282) & EngStm1/EngStm2 (330-331, 348-349)
        v.EngStm1 = MagicMock(); v.EngStm2 = MagicMock()
        self.container.unit_operations.append(v)
        self.container.result = [["V_Rem.Pout"], [101325.0]]
        self.container.flowsheet = MagicMock()
        self.container.flowsheet.result_data = [["V_Rem.Pout"], [101325.0]]
        with patch("python.utils.Graphics.lst", None):
            dw.le_name.setText("V_RemNew")
            self.assertTrue(dw.rename_component())

        # DockWidget.__init__ when content.layout() is None and tab.layout() is not None (427-434)
        v2 = Valve(); v2.name = "V_TabLay"
        orig_setup = DockWidget.setupUi
        def setup_tab_lay(inst, widget):
            orig_setup(inst, widget)
            if inst.widget() is not None and inst.widget().layout() is not None:
                # remove content layout so line 401 runs, while keeping tab layout so line 433 runs
                QtWidgets.QWidget().setLayout(inst.widget().layout())
            if inst.tab.layout() is None:
                QtWidgets.QVBoxLayout(inst.tab)
        with patch.object(DockWidget, "setupUi", side_effect=setup_tab_lay, autospec=True):
            dw2 = DockWidget(v2.name, v2.type, v2, self.container)

        # DockWidget.param empty value (516), scrollbar except (542-544), results_category hit (582-583)
        k0 = next(iter(dw2.input_dict))
        dw2.input_dict[k0].setText("")
        dw2.param()
        dw2.input_dict[k0].setText("101325")
        dw2.show()
        dw2.container = object()
        dw2.param()
        dw2.container = self.container
        self.container.unit_operations.append(v2)
        vk = next(iter(v2.variables))
        self.container.result = [[f"{v2.name}.{vk}"], [101325.0]]
        dw2.results_category(v2.name)

        # 2. CompoundSeparator, Mixer, DistillationColumn, ShortcutColumn, CompressorExpander remaining lines
        cs = CompoundSeparator(); cs.name = "CS_Rem"
        dw_cs = DockWidgetCompoundSeparator(cs.name, cs.type, cs, self.container)
        dw_cs.show()
        dw_cs.container = object()
        dw_cs.param()
        dw_cs.lst = None
        dw_cs.input_params_list()

        mx = Mixer(); mx.name = "MX_Rem"
        dw_mx = DockWidgetMixer(mx.name, mx.type, mx, self.container)
        dw_mx.show()
        dw_mx.container = object()
        dw_mx.param()
        dw_mx.ni_combo = None
        dw_mx.input_params_list()

        dc = DistillationColumn(); dc.name = "DC_Rem"
        dw_dc = DockWidgetDistillationColumn(dc.name, dc.type, dc, self.container)
        dw_dc.show()
        dw_dc.container = object()
        dw_dc.param()

        sc = ShortcutColumn(); sc.name = "SC_Rem"
        orig_sc_setup = DockWidgetShortcutColumn.setupUi
        def sc_tab_lay(inst, widget):
            orig_sc_setup(inst, widget)
            if inst.tab.layout() is None:
                QtWidgets.QVBoxLayout(inst.tab)
        with patch.object(DockWidgetShortcutColumn, "setupUi", side_effect=sc_tab_lay, autospec=True):
            dw_sc = DockWidgetShortcutColumn(sc.name, sc.type, sc, self.container)

        comp = AdiabaticCompressor(); comp.name = "AC_Rem"
        orig_ce_setup = DockWidgetCompressorExpander.setupUi
        def ce_content_no_lay(inst, widget):
            orig_ce_setup(inst, widget)
            if inst.widget() is not None and inst.widget().layout() is not None:
                QtWidgets.QWidget().setLayout(inst.widget().layout())
        with patch.object(DockWidgetCompressorExpander, "setupUi", side_effect=ce_content_no_lay, autospec=True):
            dw_ce = DockWidgetCompressorExpander(comp.name, comp.type, comp, self.container)

        # 3. MaterialStream remaining lines (291-292, 298-299, 307, 518-521, 553-554)
        ms = MaterialStream(); ms.name = "MS_Rem"
        dw_ms = DockWidgetMaterialStream(ms.name, ms.type, ms, self.container)
        dw_ms.x_pclist[0].setText("")
        dw_ms.param()
        dw_ms.x_pclist[0].setText("0.5")
        dw_ms.x_pclist[1].setText("0.5")
        for k, w in dw_ms.input_dict.items():
            if isinstance(w, QtWidgets.QLineEdit):
                w.setText("")
                break
        dw_ms.param()
        for le in dw_ms.x_pclist:
            le.setText("0")
        dw_ms.normalize()

        self.container.unit_operations.append(ms)
        ms.variables["Pvap_c[1]"] = {"name": "Pvap 1", "value": 1000, "unit": "Pa"}
        self.container.result = [[f"{ms.name}.Pvap_c[1]"], [101325.0]]
        parent_w = QtWidgets.QWidget()
        parent_w.container = self.container
        fake_item = MagicMock(); fake_item.obj = ms
        with patch.object(self.container.graphics.graphicsView, "items", return_value=[fake_item]):
            dw_ms.setParent(parent_w)
            dw_ms.results_category(ms.name)

        # 4. Splitter remaining lines (105, 797, 902-909, 1052-1054, 1092-1099, 1108, 1159-1161, 1234-1236)
        sp = Splitter(); sp.name = "SP_Rem"
        dw_sp = DockWidgetSplitter(sp.name, sp.type, sp, self.container)
        dw_sp.cb2.setCurrentText("Split_Ratio")
        self.assertEqual(dw_sp.get_stream_unit(), "")
        self.assertIsNone(dw_sp.get_input_flow("Mass_Flow"))

        fake_sp_node = MagicMock(); fake_sp_node.obj = sp
        fake_sock = MagicMock()
        fake_line = MagicMock()
        fake_line.source.parent.obj.variables = {"Fm_p[1]": {"value": 30.0}}
        fake_sock.in_lines = [fake_line]
        fake_sp_node.input = [fake_sock]
        with patch.object(self.container.graphics.graphicsView, "items", return_value=[fake_sp_node]):
            self.assertEqual(dw_sp.get_input_flow("Mass_Flow"), 30.0)

        with patch("PyQt5.QtWidgets.QMessageBox.warning"):
            dw_sp.stream_edits[0].setText("")
            dw_sp.param()
            dw_sp.cb2.setCurrentText("Split_Ratio")
            dw_sp.stream_edits[0].setText("0.1")
            dw_sp.stream_edits[1].setText("0.1")
            dw_sp.param()
            dw_sp.stream_edits[0].setText("bad_float")
            dw_sp.param()

        dw_sp.cb2.setCurrentText("Molar_Flow")
        dw_sp.stream_edits[0].setText("15.0")
        dw_sp.stream_edits[1].setText("15.0")
        fake_out_sock = MagicMock(); fake_out_sock.id = 1
        fake_out_line = MagicMock()
        fake_out_line.target.parent = MagicMock(spec=["parent"])
        fake_out_line.target.parent.parent.obj.name = "TargetUnit"
        fake_out_sock.out_lines = [fake_out_line]
        fake_sp_node.output = [fake_out_sock]
        with patch.object(dw_sp, "get_input_flow", return_value=30.0), \
             patch.object(self.container.graphics.graphicsView, "items", return_value=[fake_sp_node]):
            dw_sp.param()
            dw_sp.update_connected_component_names()



    def test_absolute_100_sweep(self):
        # --- Container.py 446-447 (except Exception as msg_err when formatting last_error) ---
        self.container._simulation_nodes = []
        with patch("python.utils.Container.Flowsheet") as mock_fs_cls, \
             patch.object(self.container, "disableInterfaceforSimulation"), \
             patch("python.utils.Container.html.escape", side_effect=RuntimeError("escape boom")):
            mock_fs = MagicMock()
            mock_fs.simulate_SM.side_effect = RuntimeError("omc fail")
            mock_fs.last_error = "some error"
            mock_fs_cls.return_value = mock_fs
            self.container.simulate("SM")

        # --- Graphics.py remaining reachable lines ---
        # 137, 416: load_canvas & load_canvas_from_snapshot when create_node_item returns None
        v_none = Valve(); v_none.name = "V_None"
        with patch.object(self.container.graphics, "create_node_item", return_value=None):
            self.container.graphics.load_canvas([v_none], self.container)
            self.container.graphics.load_canvas_from_snapshot({"items": [{"obj": v_none}]}, self.container)

        # 1148-1149, 1160-1161, 1176-1177: NodeSocket.mouseMoveEvent other_line & unknown type
        ms1 = MaterialStream(); ms1.name = "MS_100A"
        sp1 = Splitter(); sp1.name = "SP_100A"
        n_ms1 = self.container.add_unit_operation(ms1)
        n_sp1 = self.container.add_unit_operation(sp1)
        op_s = n_ms1.output[0]
        in_s = n_sp1.input[0]
        nl_other = NodeLine(QtCore.QPointF(0, 0), QtCore.QPointF(20, 20), "op")
        op_s.other_line = nl_other
        in_s.other_line = nl_other
        ev_m = MagicMock()
        ev_m.pos.return_value = QtCore.QPointF(10, 10)
        ev_m.scenePos.return_value = QtCore.QPointF(10, 10)
        op_s.mouseMoveEvent(ev_m)
        in_s.mouseMoveEvent(ev_m)
        op_s.type = "other"
        with patch.object(QtWidgets.QGraphicsItem, "mouseMoveEvent"):
            op_s.mouseMoveEvent(ev_m)
        op_s.type = "op"
        op_s.other_line = None
        in_s.other_line = None

        # 1205-1206, 1217-1218, 1233-1234: NodeSocket.mouseReleaseEvent Splitter hooks
        op_s.new_line = NodeLine(op_s.get_center(), in_s.get_center(), "op")
        self.container.scene.addItem(op_s.new_line)
        ev_r1 = MagicMock(); ev_r1.scenePos.return_value = in_s.get_center()
        with patch.object(self.container.scene, "items", return_value=[in_s]):
            op_s.mouseReleaseEvent(ev_r1)
        self.container.delete(list(in_s.in_lines))

        in_s.new_line = NodeLine(op_s.get_center(), in_s.get_center(), "in")
        self.container.scene.addItem(in_s.new_line)
        ev_r2 = MagicMock(); ev_r2.scenePos.return_value = op_s.get_center()
        with patch.object(self.container.scene, "items", return_value=[op_s]):
            in_s.mouseReleaseEvent(ev_r2)
        self.container.delete(list(in_s.in_lines))

        # 1834-1835, 1998, 2187-2189, 2212-2214, 2509, 2541
        n_sp1.update_input_ports(len(n_sp1.input))
        n_sp1.update_output_ports(1)
        with patch.object(QtWidgets.QGraphicsItem, "hoverEnterEvent"), \
             patch.object(QtWidgets.QGraphicsItem, "hoverLeaveEvent"):
            n_sp1.hoverEnterEvent(None)
            n_sp1.hoverLeaveEvent(None)
        orphan_line = NodeLine(QtCore.QPointF(0, 0), QtCore.QPointF(10, 10), "op")
        orphan_line.source = op_s
        orphan_line.target = None
        op_s.out_lines.append(orphan_line)
        n_ms1._reroute_material_stream("destination")
        op_s.out_lines.clear()
        self.assertIsNone(findMainWindow(object()))

        # --- DockWidget.py 187, 244, 330-331, 348-349, 427-434, 516, 542-544, 582-583 ---
        import python.DockWidgets.DockWidget as dw_mod
        v_dw = Valve(); v_dw.name = "V_100DW"
        v_dw.EngStm1 = MagicMock(); v_dw.EngStm2 = MagicMock()
        orig_dw_ui = dw_mod.ui_dialog.setupUi
        def dw_setup_with_tab_layout(inst, widget):
            orig_dw_ui(inst, widget)
            if inst.tab.layout() is None:
                QtWidgets.QVBoxLayout(inst.tab)
        with patch.object(dw_mod.ui_dialog, "setupUi", side_effect=dw_setup_with_tab_layout, autospec=True):
            dw_v = DockWidget(v_dw.name, v_dw.type, v_dw, self.container)

        ln_mock = MagicMock(); ln_mock.scene.return_value = self.container.scene
        with patch.object(self.container, "delete") as m_del:
            dw_v.disconnect_line(ln_mock)
            m_del.assert_called_once_with([ln_mock])

        dw_v.node_item = None
        with patch("python.utils.Graphics.lst", []), \
             patch.object(self.container.graphics.scene, "items", return_value=[]):
            self.assertIsNone(dw_v.get_node_item())

        self.container.unit_operations.append(v_dw)
        self.container.result = [["V_100DW.Pout"], [101325.0]]
        self.container.flowsheet = MagicMock()
        self.container.flowsheet.result_data = [["V_100DW.Pout"], [101325.0]]
        dw_v.le_name.setText("V_100DW_New")
        self.assertTrue(dw_v.rename_component())

        k_first = next(iter(dw_v.input_dict))
        dw_v.input_dict[k_first].setText("")
        dw_v.param()
        dw_v.input_dict[k_first].setText("101325")
        dw_v.show()
        dw_v.container = object()
        dw_v.param()
        dw_v.container = self.container
        vk = next(iter(v_dw.variables))
        self.container.result = [[f"{v_dw.name}.{vk}"], [101325.0]]
        dw_v.results_category(v_dw.name)

        # --- DockWidgetCompressorExpander.py 34-39 ---
        import python.DockWidgets.DockWidgetCompressorExpander as ce_mod
        ac = AdiabaticCompressor(); ac.name = "AC_100"
        orig_ce_ui = ce_mod.ui_dialog.setupUi
        def ce_setup_no_content_layout(inst, widget):
            orig_ce_ui(inst, widget)
            if inst.widget() is not None and inst.widget().layout() is not None:
                QtWidgets.QWidget().setLayout(inst.widget().layout())
        with patch.object(ce_mod.ui_dialog, "setupUi", side_effect=ce_setup_no_content_layout, autospec=True):
            DockWidgetCompressorExpander(ac.name, ac.type, ac, self.container)

        # --- CompoundSeparator (133-135, 162-163), DistillationColumn (217-218), Mixer (97-99, 124-125) ---
        cs = CompoundSeparator(); cs.name = "CS_100"
        dw_cs = DockWidgetCompoundSeparator(cs.name, cs.type, cs, self.container)
        dw_cs.show(); dw_cs.container = object(); dw_cs.param()
        dw_cs.lst = None; dw_cs.input_params_list()

        dc = DistillationColumn(); dc.name = "DC_100"
        dw_dc = DockWidgetDistillationColumn(dc.name, dc.type, dc, self.container)
        dw_dc.show(); dw_dc.container = object(); dw_dc.param()

        mx = Mixer(); mx.name = "MX_100"
        dw_mx = DockWidgetMixer(mx.name, mx.type, mx, self.container)
        dw_mx.show(); dw_mx.container = object(); dw_mx.param()
        dw_mx.ni_combo = None; dw_mx.input_params_list()

        # --- MaterialStream 291-292, 298-299, 307, 518-521, 553-554 ---
        ms = MaterialStream(); ms.name = "MS_100"
        dw_ms = DockWidgetMaterialStream(ms.name, ms.type, ms, self.container)
        dw_ms.x_pclist[0].setText("")
        dw_ms.param()
        dw_ms.x_pclist[0].setText("0.5"); dw_ms.x_pclist[1].setText("0.5")
        for k, w in dw_ms.input_dict.items():
            if isinstance(w, QtWidgets.QLineEdit):
                w.setText("")
                break
        dw_ms.param()
        for le in dw_ms.x_pclist:
            le.setText("0")
        dw_ms.normalize()
        self.container.unit_operations.append(ms)
        ms.variables["Pvap_c[1]"] = {"name": "Pvap 1", "value": 1000, "unit": "Pa"}
        self.container.result = [[f"{ms.name}.Pvap_c[1]"], [101325.0]]
        pw = QtWidgets.QWidget(); pw.container = self.container
        fi = MagicMock(); fi.obj = ms
        with patch.object(self.container.graphics.graphicsView, "items", return_value=[fi]):
            dw_ms.setParent(pw)
            dw_ms.results_category(ms.name)

        # --- Splitter 105, 797, 902-909, 1052-1054, 1092-1099, 1108, 1159-1161, 1234-1236 ---
        sp = Splitter(); sp.name = "SP_100"
        dw_sp = DockWidgetSplitter(sp.name, sp.type, sp, self.container)
        dw_sp.cb2.setCurrentText("Split_Ratio")
        self.assertEqual(dw_sp.get_stream_unit(), "")
        self.assertIsNone(dw_sp.get_input_flow("Mass_Flow"))

        f_sp = MagicMock(); f_sp.obj = sp
        f_sk = MagicMock(); f_ln = MagicMock()
        f_ln.source.parent.obj.variables = {"Fm_p[1]": {"value": 20.0}}
        f_sk.in_lines = [f_ln]; f_sp.input = [f_sk]
        with patch.object(self.container.graphics.graphicsView, "items", return_value=[f_sp]):
            self.assertEqual(dw_sp.get_input_flow("Mass_Flow"), 20.0)

        with patch("PyQt5.QtWidgets.QMessageBox.warning"):
            dw_sp.stream_edits[0].setText(""); dw_sp.param()
            dw_sp.cb2.setCurrentText("Split_Ratio")
            dw_sp.stream_edits[0].setText("0.1"); dw_sp.stream_edits[1].setText("0.1"); dw_sp.param()
            dw_sp.stream_edits[0].setText("bad"); dw_sp.param()

        dw_sp.cb2.setCurrentText("Molar_Flow")
        dw_sp.stream_edits[0].setText("10.0"); dw_sp.stream_edits[1].setText("10.0")
        f_out = MagicMock(); f_out.id = 1; f_oln = MagicMock()
        f_oln.target.parent = MagicMock(spec=["parent"])
        f_oln.target.parent.parent.obj.name = "OutUnit"
        f_out.out_lines = [f_oln]; f_sp.output = [f_out]
        with patch.object(dw_sp, "get_input_flow", return_value=20.0), \
             patch.object(self.container.graphics.graphicsView, "items", return_value=[f_sp]):
            dw_sp.param()
            dw_sp.update_connected_component_names()


if __name__ == "__main__":
    unittest.main()
