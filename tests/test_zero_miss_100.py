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
from python.utils.Graphics import NodeItem, NodeLine, NodeSocket, findMainWindow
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
import python.DockWidgets.DockWidget as dw_mod
import python.DockWidgets.DockWidgetCompressorExpander as ce_mod
from python.DockWidgets.DockWidget import DockWidget
from python.DockWidgets.DockWidgetCompoundSeparator import DockWidgetCompoundSeparator
from python.DockWidgets.DockWidgetCompressorExpander import DockWidgetCompressorExpander
from python.DockWidgets.DockWidgetDistillationColumn import DockWidgetDistillationColumn
from python.DockWidgets.DockWidgetMaterialStream import DockWidgetMaterialStream
from python.DockWidgets.DockWidgetMixer import DockWidgetMixer
from python.DockWidgets.DockWidgetShortcutColumn import DockWidgetShortcutColumn
from python.DockWidgets.DockWidgetSplitter import DockWidgetSplitter


class TestZeroMiss100(unittest.TestCase):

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

    def test_01_container_and_graphics_zero_miss(self):
        # Container.py 446-447
        self.container._simulation_nodes = []
        with patch("python.utils.Container.Flowsheet") as mock_fs_cls, \
             patch.object(self.container, "disableInterfaceforSimulation"), \
             patch("python.utils.Container.html.escape", side_effect=RuntimeError("escape boom")):
            mock_fs = MagicMock()
            mock_fs.simulate_SM.side_effect = RuntimeError("omc fail")
            mock_fs.last_error = "error detail"
            mock_fs_cls.return_value = mock_fs
            self.container.simulate("SM")

        # Graphics.py 137, 416
        v_none = Valve(); v_none.name = "V_ZeroNone"
        with patch.object(self.container.graphics, "create_node_item", return_value=None):
            self.container.graphics.load_canvas([v_none], self.container)
            self.container.graphics.load_canvas_from_snapshot({"items": [{"obj": v_none}]}, self.container)

        # Graphics.py 1148-1149, 1160-1161, 1176-1177
        ms = MaterialStream(); ms.name = "MS_Z1"
        sp = Splitter(); sp.name = "SP_Z1"
        n_ms = self.container.add_unit_operation(ms)
        n_sp = self.container.add_unit_operation(sp)
        op_s = n_ms.output[0]
        in_s = n_sp.input[0]

        dummy_ln = NodeLine(QtCore.QPointF(0, 0), QtCore.QPointF(10, 10), "op")
        op_s.other_line = dummy_ln
        in_s.other_line = dummy_ln
        ev_m = MagicMock()
        ev_m.pos.return_value = QtCore.QPointF(5, 5)
        ev_m.scenePos.return_value = QtCore.QPointF(5, 5)
        op_s.mouseMoveEvent(ev_m)
        in_s.mouseMoveEvent(ev_m)
        op_s.type = "unknown"
        with patch.object(QtWidgets.QGraphicsItem, "mouseMoveEvent"):
            op_s.mouseMoveEvent(ev_m)
        op_s.type = "op"
        op_s.other_line = None
        in_s.other_line = None

        # Graphics.py 1205-1206, 1217-1218, 1233-1234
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

        # Graphics.py 1834-1835, 1998, 2187-2189, 2212-2214, 2509, 2541
        n_sp.update_input_ports(len(n_sp.input))
        n_sp.update_output_ports(1)
        with patch.object(QtWidgets.QGraphicsItem, "hoverEnterEvent"), \
             patch.object(QtWidgets.QGraphicsItem, "hoverLeaveEvent"):
            n_sp.hoverEnterEvent(None)
            n_sp.hoverLeaveEvent(None)

        orphan = NodeLine(QtCore.QPointF(0, 0), QtCore.QPointF(10, 10), "op")
        orphan.source = op_s
        orphan.target = None
        op_s.out_lines.append(orphan)
        n_ms._reroute_material_stream("destination")
        op_s.out_lines.clear()
        self.assertIsNone(findMainWindow(object()))

    def test_02_dockwidgets_zero_miss(self):
        # DockWidget.py 187, 244, 330-331, 348-349, 427-434, 516, 542-544, 582-583
        v = Valve(); v.name = "V_ZDW"
        v.EngStm1 = MagicMock(); v.EngStm2 = MagicMock()
        orig_dw_ui = dw_mod.ui_dialog.setupUi
        def dw_setup_tab_lay(inst, widget):
            orig_dw_ui(inst, widget)
            if inst.tab.layout() is None:
                QtWidgets.QVBoxLayout(inst.tab)
        with patch.object(dw_mod.ui_dialog, "setupUi", side_effect=dw_setup_tab_lay, autospec=True):
            dw = DockWidget(v.name, v.type, v, self.container)

        ln = MagicMock(); ln.scene.return_value = self.container.scene
        with patch.object(self.container, "delete") as m_del:
            dw.disconnect_line(ln)
            m_del.assert_called_once_with([ln])

        dw.node_item = None
        with patch("python.utils.Graphics.lst", []), \
             patch.object(self.container.graphics.scene, "items", return_value=[]):
            self.assertIsNone(dw.get_node_item())

        self.container.unit_operations.append(v)
        self.container.result = [["V_ZDW.Pout"], [101325.0]]
        self.container.flowsheet = MagicMock()
        self.container.flowsheet.result_data = [["V_ZDW.Pout"], [101325.0]]
        dw.le_name.setText("V_ZDW_New")
        self.assertTrue(dw.rename_component())

        k0 = next(iter(dw.input_dict))
        dw.input_dict[k0].setText("")
        dw.param()
        dw.input_dict[k0].setText("101325")
        dw.show()
        dw.container = object()
        dw.param()
        dw.container = self.container
        vk = next(iter(v.variables))
        self.container.result = [[f"{v.name}.{vk}"], [101325.0]]
        dw.results_category(v.name)

        # DockWidgetCompressorExpander.py 34-39
        ac = AdiabaticCompressor(); ac.name = "AC_Z"
        orig_ce_ui = ce_mod.ui_dialog.setupUi
        def ce_setup_no_content_lay(inst, widget):
            orig_ce_ui(inst, widget)
            if inst.widget() is not None and inst.widget().layout() is not None:
                QtWidgets.QWidget().setLayout(inst.widget().layout())
        with patch.object(ce_mod.ui_dialog, "setupUi", side_effect=ce_setup_no_content_lay, autospec=True):
            DockWidgetCompressorExpander(ac.name, ac.type, ac, self.container)

        # CompoundSeparator (133-135, 162-163), DistillationColumn (217-218), Mixer (97-99, 124-125)
        cs = CompoundSeparator(); cs.name = "CS_Z"
        dw_cs = DockWidgetCompoundSeparator(cs.name, cs.type, cs, self.container)
        dw_cs.show(); dw_cs.container = object(); dw_cs.param()
        dw_cs.lst = None; dw_cs.input_params_list()

        dc = DistillationColumn(); dc.name = "DC_Z"
        dw_dc = DockWidgetDistillationColumn(dc.name, dc.type, dc, self.container)
        dw_dc.show(); dw_dc.container = object(); dw_dc.param()

        mx = Mixer(); mx.name = "MX_Z"
        dw_mx = DockWidgetMixer(mx.name, mx.type, mx, self.container)
        dw_mx.show(); dw_mx.container = object(); dw_mx.param()
        dw_mx.ni_combo = None; dw_mx.input_params_list()

        # MaterialStream 291-292, 298-299, 307, 518-521, 553-554
        ms = MaterialStream(); ms.name = "MS_Z"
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

        # Splitter 105, 797, 902-909, 1052-1054, 1092-1099, 1108, 1159-1161, 1234-1236
        sp = Splitter(); sp.name = "SP_Z"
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
