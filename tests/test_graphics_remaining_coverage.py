import os
import sys
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
for p in [os.path.join(PROJECT_ROOT, 'src', 'main'), os.path.join(PROJECT_ROOT, 'src', 'main', 'python')]:
    if p not in sys.path:
        sys.path.insert(0, p)

from PyQt5 import QtCore, QtGui, QtWidgets

from python.utils.Container import Container
from python.utils.Graphics import (
    Graphics, NodeItem, NodeLine, NodeSocket, ResizeHandle,
    dock_widget_lst, findMainWindow, lst, stack
)
from python.utils.Streams import MaterialStream
from python.utils.UnitOperations import (
    AdiabaticExpander, CentrifugalPump, Heater, Mixer, ShortcutColumn, Splitter, Valve
)


class TestGraphicsRemainingCoverage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        lst.clear()
        dock_widget_lst.clear()
        stack.clear()
        self.view = QtWidgets.QGraphicsView()
        self.container = Container(QtWidgets.QTextBrowser(), self.view)
        self.gfx = Graphics(self.container)
        self.view.setScene(self.gfx.get_scene())
        self.view.setSceneRect(0, 0, 2000, 2000)

    def tearDown(self):
        lst.clear()
        dock_widget_lst.clear()
        stack.clear()
        self.view.close()

    def test_graphics_init_load_and_snapshot_edges(self):
        # Graphics(container) with graphicsView=None and broken scrollBar
        bad_view = MagicMock()
        bad_view.horizontalScrollBar.side_effect = RuntimeError("no scrollbar")
        c2 = MagicMock()
        c2.unit_operations = []
        c2.graphicsView = bad_view
        g2 = Graphics(c2)
        self.assertIs(g2.graphicsView, bad_view)

        # load_canvas_from_snapshot with empty snapshot
        self.gfx.load_canvas_from_snapshot(None, self.container)
        self.gfx.load_canvas_from_snapshot({}, self.container)

        # load_canvas with create_node_item returning None and missing socket
        m1 = MaterialStream()
        m1.name = "MS_L1"
        h1 = Heater()
        h1.name = "H_L1"
        m1.output_stms = {99: h1}  # non-existent socket id -> triggers socket-not-found debug
        h1.input_stms = {99: m1}

        orig_create = self.gfx.create_node_item
        bad_obj = MagicMock()
        bad_obj.name = "BadNode"

        def side_create(obj, cont):
            if obj is bad_obj:
                return None
            return orig_create(obj, cont)

        with patch.object(self.gfx, "create_node_item", side_effect=side_create):
            self.gfx.load_canvas([bad_obj, m1, h1], self.container)

        # load_canvas exception branch
        self.gfx.load_canvas(None, self.container)

    def test_nodeline_routing_partial_drag_hover_and_delete(self):
        m1 = MaterialStream()
        m1.name = "MS_NL1"
        m2 = MaterialStream()
        m2.name = "MS_NL2"
        n1 = self.gfx.create_node_item(m1, self.container)
        n2 = self.gfx.create_node_item(m2, self.container)
        self.gfx.scene.addItem(n1)
        self.gfx.scene.addItem(n2)
        n1.setPos(300, 100)
        n2.setPos(50, 150)

        # Backward route with abs(bx - midptx) > 150
        line = NodeLine(QtCore.QPointF(300, 100), QtCore.QPointF(50, 150), "op")
        self.assertEqual(len(line._compute_route()), 6)
        self.assertTrue(line._route_rect().isNull())
        self.gfx.scene.addItem(line)
        line.updatePath()

        # Partial line with free target: mousePress (outside & inside radius), mouseMove, mouseRelease
        line.source = n1.output[0]
        n1.output[0].out_lines.append(line)
        line.updatePath()
        self.assertFalse(line.shape().isEmpty())

        ev_far = MagicMock()
        ev_far.scenePos.return_value = QtCore.QPointF(999, 999)
        line.mousePressEvent(ev_far)
        ev_far.ignore.assert_called()

        ev_hit = MagicMock()
        ev_hit.scenePos.return_value = QtCore.QPointF(50, 150)
        line.mousePressEvent(ev_hit)
        self.assertTrue(line._dragging_free_endpoint)

        ev_move = MagicMock()
        ev_move.scenePos.return_value = QtCore.QPointF(60, 160)
        line.mouseMoveEvent(ev_move)

        # Release over self-socket (rejected) then valid target socket
        ev_rel_self = MagicMock()
        ev_rel_self.scenePos.return_value = n1.input[0].get_center()
        line.mouseReleaseEvent(ev_rel_self)
        self.assertIsNone(line.target)

        # Reconnect via _try_reconnect to n2.input[0]
        self.assertTrue(line._try_reconnect(n2.input[0].get_center()))
        self.assertIs(line.target, n2.input[0])

        # Partial line with free source -> reconnect to n1.output[0]
        line2 = NodeLine(QtCore.QPointF(10, 10), n2.input[0].get_center(), "in")
        self.gfx.scene.addItem(line2)
        line2.target = n2.input[0]
        line2.updatePath()
        ev_hit2 = MagicMock()
        ev_hit2.scenePos.return_value = QtCore.QPointF(10, 10)
        line2.mousePressEvent(ev_hit2)
        ev_move2 = MagicMock()
        ev_move2.scenePos.return_value = QtCore.QPointF(15, 15)
        line2.mouseMoveEvent(ev_move2)
        ev_rel2 = MagicMock()
        ev_rel2.scenePos.return_value = QtCore.QPointF(15, 15)
        line2.mouseReleaseEvent(ev_rel2)
        self.gfx.scene.removeItem(line2)

        # Hover enter / leave
        hover_ev = None
        line.hoverEnterEvent(hover_ev)
        self.assertTrue(line._hovered)
        line.hoverLeaveEvent(hover_ev)
        self.assertFalse(line._hovered)

        # KeyPress non-delete vs Delete, and contextMenuEvent
        key_other = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_A, QtCore.Qt.NoModifier)
        line.keyPressEvent(key_other)

        with patch.object(QtWidgets.QMenu, "exec_", return_value=None):
            ctx_ev = MagicMock()
            ctx_ev.screenPos.return_value = QtCore.QPoint(0, 0)
            line.contextMenuEvent(ctx_ev)

        # delete_connection fallback when container has no delete()
        n1.container = object()
        n2.container = object()
        line._hovered = True
        line.delete_connection()
        self.assertNotIn(line, self.gfx.scene.items())

    def test_nodesocket_and_nodeitem_variants_and_events(self):
        # Create diverse unit operations to hit all socket geometry & NodeItem branches
        ops = [
            AdiabaticExpander(),
            CentrifugalPump(),
            ShortcutColumn(),
            Valve(),
            Splitter(),
        ]
        nodes = []
        for idx, op in enumerate(ops):
            op.name = f"{op.type}_G{idx}"
            ni = self.gfx.create_node_item(op, self.container)
            self.gfx.scene.addItem(ni)
            ni.setPos(100 + idx * 120, 200)
            nodes.append(ni)

        exp_node, pump_node, sc_node, valve_node, split_node = nodes

        # Static helpers & tooltip / compound updates
        self.assertIs(NodeItem.get_instances(exp_node.name), exp_node)
        self.assertIn(exp_node.dock_widget, NodeItem.get_dock_widget())
        exp_node.obj.param_getter_tooltip_selectedVar = MagicMock(return_value={"T": 300})
        exp_node.update_tooltip_selectedVar()
        exp_node.update_compounds()
        from python.utils.ComponentSelector import compound_selected as cs_list
        cs_list.extend(['Water(chemsep)', 'Ethanol(chemsep)'])
        try:
            self.gfx.update_compounds()
        finally:
            cs_list.clear()

        # Paint NodeSocket & ResizeHandle
        img = QtGui.QImage(64, 64, QtGui.QImage.Format_ARGB32)
        painter = QtGui.QPainter(img)
        opt = QtWidgets.QStyleOptionGraphicsItem()
        exp_node.input[0].paint(painter, opt, None)
        exp_node._resize_handle.paint(painter, opt, None)
        painter.end()

        # NodeSocket hover, press on 'in' socket, move on 'in' socket, release Case 2 ('in' -> 'op')
        h_ev = None
        pump_node.input[0].hoverEnterEvent(h_ev)
        pump_node.input[0].hoverLeaveEvent(h_ev)

        press_in = MagicMock()
        press_in.pos.return_value = QtCore.QPointF(6, 6)
        pump_node.input[0].mousePressEvent(press_in)
        self.assertIsNotNone(pump_node.input[0].new_line)

        move_in = MagicMock()
        move_in.pos.return_value = QtCore.QPointF(0, 6)
        move_in.scenePos.return_value = exp_node.output[0].get_center()
        pump_node.input[0].mouseMoveEvent(move_in)

        rel_to_op = MagicMock()
        rel_to_op.scenePos.return_value = exp_node.output[0].get_center()
        pump_node.input[0].mouseReleaseEvent(rel_to_op)
        self.assertEqual(len(pump_node.input[0].in_lines), 1)

        # Case 3: press on 'op' socket then release in empty space
        press_op = MagicMock()
        press_op.pos.return_value = QtCore.QPointF(6, 6)
        valve_node.output[0].mousePressEvent(press_op)
        rel_empty = MagicMock()
        rel_empty.scenePos.return_value = QtCore.QPointF(1800, 1800)
        valve_node.output[0].mouseReleaseEvent(rel_empty)
        self.assertEqual(len(valve_node.output[0].out_lines), 0)

        # NodeItem hoverEnterEvent / hoverLeaveEvent & doubleClickEvent with stack
        exp_node.hoverEnterEvent(h_ev)
        exp_node.hoverLeaveEvent(h_ev)

        stack.append(pump_node.dock_widget)
        pump_node.dock_widget.show()
        dbl_ev = MagicMock()
        exp_node.mouseDoubleClickEvent(dbl_ev)
        self.assertFalse(pump_node.dock_widget.isVisible())

        # MaterialStream reroute source & destination + contextMenuEvent
        ms_in = MaterialStream()
        ms_in.name = "MS_Src"
        ms_mid = MaterialStream()
        ms_mid.name = "MS_Mid"
        ms_out = MaterialStream()
        ms_out.name = "MS_Dst"
        ni_in = self.gfx.create_node_item(ms_in, self.container)
        ni_mid = self.gfx.create_node_item(ms_mid, self.container)
        ni_out = self.gfx.create_node_item(ms_out, self.container)
        for n in (ni_in, ni_mid, ni_out):
            self.gfx.scene.addItem(n)

        l_src = NodeLine(ni_in.output[0].get_center(), ni_mid.input[0].get_center(), "op")
        l_src.source = ni_in.output[0]
        l_src.target = ni_mid.input[0]
        ni_in.output[0].out_lines.append(l_src)
        ni_mid.input[0].in_lines.append(l_src)
        self.gfx.scene.addItem(l_src)

        l_dst = NodeLine(ni_mid.output[0].get_center(), ni_out.input[0].get_center(), "op")
        l_dst.source = ni_mid.output[0]
        l_dst.target = ni_out.input[0]
        ni_mid.output[0].out_lines.append(l_dst)
        ni_out.input[0].in_lines.append(l_dst)
        self.gfx.scene.addItem(l_dst)

        # Context menu reroute destination & source
        def pick_first_enabled(pos):
            for act in self.app.activePopupWidget().actions() if self.app.activePopupWidget() else []:
                if act.isEnabled():
                    return act
            return None

        ni_mid._reroute_material_stream("destination")
        self.assertIsNone(l_dst.target)
        ni_mid._reroute_material_stream("source")
        self.assertIsNone(l_src.source)

        # findMainWindow fallback via container.graphicsView
        dummy = MagicMock(spec=["container"])
        dummy.container = self.container
        self.assertIsNotNone(findMainWindow(dummy))
        self.assertIsNone(findMainWindow(object()))



    def test_final_graphics_edge_cases(self):
        with patch.object(QtWidgets.QGraphicsItem, 'mousePressEvent'), patch.object(QtWidgets.QGraphicsItem, 'mouseMoveEvent'), patch.object(QtWidgets.QGraphicsItem, 'mouseReleaseEvent'):
            self._run_final_graphics_edge_cases()

    def _run_final_graphics_edge_cases(self):
        # 1. NodeItem attached to a real QMainWindow (line 1492) & MaterialStream chained snapshot (line 416)
        mw = QtWidgets.QMainWindow()
        mw_view = QtWidgets.QGraphicsView(mw)
        mw_cont = Container(QtWidgets.QTextBrowser(), mw_view)
        mw_gfx = Graphics(mw_cont, mw_view)
        mw_view.setScene(mw_gfx.scene)

        ms1 = MaterialStream(); ms1.name = "MS_Chain1"
        ms2 = MaterialStream(); ms2.name = "MS_Chain2"
        ms3 = MaterialStream(); ms3.name = "MS_Chain3"
        ni1 = mw_gfx.create_node_item(ms1, mw_cont)
        ni2 = mw_gfx.create_node_item(ms2, mw_cont)
        ni3 = mw_gfx.create_node_item(ms3, mw_cont)
        for idx, ni in enumerate((ni1, ni2, ni3)):
            mw_gfx.scene.addItem(ni)
            ni.setPos(100 + idx * 150, 100)

        for s_ni, t_ni in ((ni1, ni2), (ni2, ni3)):
            ln = NodeLine(s_ni.output[0].get_center(), t_ni.input[0].get_center(), "op")
            ln.source = s_ni.output[0]
            ln.target = t_ni.input[0]
            s_ni.output[0].out_lines.append(ln)
            t_ni.input[0].in_lines.append(ln)
            mw_gfx.scene.addItem(ln)

        snap = mw_gfx.save_canvas()
        mw_gfx.load_canvas_from_snapshot(snap, mw_cont)
        mw.close()

        # 2. Pure vertical route (_find_hops line 604) & overlapping hop skip (line 635)
        v_line = NodeLine(QtCore.QPointF(100, 100), QtCore.QPointF(100, 300), "op")
        v_line._route = [(100, 100), (100, 300)]
        self.assertEqual(v_line._find_hops(), {})

        h_line = NodeLine(QtCore.QPointF(0, 150), QtCore.QPointF(200, 150), "op")
        h_line._route = [(0, 150), (200, 150)]
        with patch.object(h_line, "_find_hops", return_value={0: [50, 52]}):
            h_line._rebuild_path()

        # 3. NodeLine ignored mouseMove/Release, detached scene guards (lines 765, 779, 783, 806)
        ev_ign = MagicMock()
        v_line.mouseMoveEvent(ev_ign)
        ev_ign.ignore.assert_called()
        ev_ign2 = MagicMock()
        v_line.mouseReleaseEvent(ev_ign2)
        ev_ign2.ignore.assert_called()
        v_line._set_all_sockets_visible(True)
        self.assertFalse(v_line._try_reconnect(QtCore.QPointF(0, 0)))

        # hoverEnterEvent with existing overrideCursor (line 882)
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        self.gfx.scene.addItem(v_line)
        v_line.hoverEnterEvent(None)
        v_line.hoverLeaveEvent(None)
        self.gfx.scene.removeItem(v_line)

        # 4. _try_reconnect failure branches (lines 824, 837, 847)
        sp1 = Splitter(); sp1.name = "SP_Rec1"
        sp2 = Splitter(); sp2.name = "SP_Rec2"
        nsp1 = self.gfx.create_node_item(sp1, self.container)
        nsp2 = self.gfx.create_node_item(sp2, self.container)
        self.gfx.scene.addItem(nsp1)
        self.gfx.scene.addItem(nsp2)
        nsp1.setPos(100, 400)
        nsp2.setPos(400, 400)

        p_out = NodeLine(nsp1.output[0].get_center(), QtCore.QPointF(300, 400), "op")
        p_out.source = nsp1.output[0]
        self.gfx.scene.addItem(p_out)
        # Candidate is an 'op' socket instead of 'in' -> line 824
        self.assertFalse(p_out._try_reconnect(nsp2.output[0].get_center()))

        p_in = NodeLine(QtCore.QPointF(300, 450), nsp2.input[0].get_center(), "in")
        p_in.target = nsp2.input[0]
        self.gfx.scene.addItem(p_in)
        # Candidate is an 'in' socket instead of 'op' -> line 837
        self.assertFalse(p_in._try_reconnect(nsp1.input[0].get_center()))
        # Same parent -> line 840
        self.assertFalse(p_in._try_reconnect(nsp2.output[0].get_center()))
        # Both source and target already None -> line 847
        p_none = NodeLine(QtCore.QPointF(0, 0), QtCore.QPointF(10, 10), "op")
        self.gfx.scene.addItem(p_none)
        self.assertFalse(p_none._try_reconnect(nsp1.input[0].get_center()))
        for item in (p_out, p_in, p_none):
            self.gfx.scene.removeItem(item)

        # 5. NodeSocket press when busy (1066), bad socket type & move exception (1099-1102),
        #    Splitter Case 1 & Case 2 connections + push_snapshot exceptions (1132-1234),
        #    and Case 3 cancel on 'in' socket (1241)
        nsp1.output[0].out_lines.append(MagicMock())
        nsp1.output[0].mousePressEvent(MagicMock())
        nsp1.output[0].out_lines.clear()

        weird_sock = NodeSocket(QtCore.QRect(0, 0, 10, 10), nsp1, "weird", 9)
        weird_sock.mouseMoveEvent(MagicMock())
        weird_sock.type = "op"
        bad_ev = MagicMock()
        bad_ev.scenePos.side_effect = RuntimeError("bad pos")
        weird_sock.mouseMoveEvent(bad_ev)

        # Case 1: nsp1.output[0] -> nsp2.input[0] with push_snapshot raising
        p1 = MagicMock(); p1.pos.return_value = QtCore.QPointF(6, 6)
        nsp1.output[0].mousePressEvent(p1)
        r1 = MagicMock(); r1.scenePos.return_value = nsp2.input[0].get_center()
        with patch.object(self.gfx, "push_snapshot", side_effect=RuntimeError("snap err")):
            nsp1.output[0].mouseReleaseEvent(r1)

        # Case 2: nsp1.input[0] -> nsp2.output[0] with push_snapshot raising
        p2 = MagicMock(); p2.pos.return_value = QtCore.QPointF(6, 6)
        nsp1.input[0].mousePressEvent(p2)
        r2 = MagicMock(); r2.scenePos.return_value = nsp2.output[0].get_center()
        with patch.object(self.gfx, "push_snapshot", side_effect=RuntimeError("snap err2")):
            nsp1.input[0].mouseReleaseEvent(r2)

        # Case 3: press on free 'in' socket then release in empty space -> line 1241
        mx = Mixer(); mx.name = "MX_Case3"
        nmx = self.gfx.create_node_item(mx, self.container)
        self.gfx.scene.addItem(nmx)
        nmx.setPos(700, 400)
        p3 = MagicMock(); p3.pos.return_value = QtCore.QPointF(6, 6)
        nmx.input[0].mousePressEvent(p3)
        r3 = MagicMock(); r3.scenePos.return_value = QtCore.QPointF(1900, 1900)
        nmx.input[0].mouseReleaseEvent(r3)

        # 6. ResizeHandle non-left press (1314) & non-dragging move (1324)
        rh = nmx._resize_handle
        rh_press = MagicMock(); rh_press.button.return_value = QtCore.Qt.RightButton
        rh.mousePressEvent(rh_press)
        rh._dragging = False
        rh.mouseMoveEvent(MagicMock())

        # 7. NodeItem mousePress/Move/Release (1815-1843), port update errors (1907, 1923, 2300, 2362),
        #    and MaterialStream reroute with non-stream neighbor + None endpoints (2497-2541)
        ni_press_r = MagicMock(); ni_press_r.button.return_value = QtCore.Qt.RightButton
        nmx.mousePressEvent(ni_press_r)
        nmx.mouseMoveEvent(MagicMock())

        ni_press_l = MagicMock(); ni_press_l.button.return_value = QtCore.Qt.LeftButton
        nmx.mousePressEvent(ni_press_l)
        nmx.setPos(720, 420)
        with patch.object(self.gfx, "push_snapshot", side_effect=RuntimeError("move snap")):
            nmx.mouseReleaseEvent(MagicMock())

        # Force cleanup/restore exceptions in update_input_ports & update_output_ports
        nmx.update_input_ports(3)
        ln_mx = NodeLine(nsp1.output[1].get_center(), nmx.input[0].get_center(), "op")
        ln_mx.source = nsp1.output[1]
        ln_mx.target = nmx.input[0]
        nsp1.output[1].out_lines.append(ln_mx)
        nmx.input[0].in_lines.append(ln_mx)
        self.gfx.scene.addItem(ln_mx)
        with patch.object(nsp1.obj, "remove_connection", side_effect=RuntimeError("rm src")),              patch.object(nmx.obj, "remove_connection", side_effect=RuntimeError("rm tgt")),              patch.object(nmx.obj, "add_connection", side_effect=RuntimeError("add tgt")):
            nmx.update_input_ports(2)

        # Output port reduction where connected socket id > new_count (line 2300) & restore error (2362)
        nsp2.update_output_ports(3)
        ln_sp = NodeLine(nsp2.output[2].get_center(), nmx.input[1].get_center(), "op")
        ln_sp.source = nsp2.output[2]
        ln_sp.target = nmx.input[1]
        nsp2.output[2].out_lines.append(ln_sp)
        nmx.input[1].in_lines.append(ln_sp)
        self.gfx.scene.addItem(ln_sp)
        nsp2.update_output_ports(2)

        with patch.object(nsp2.obj, "add_connection", side_effect=RuntimeError("out restore")):
            nsp2.update_output_ports(3)

        # MaterialStream reroute with non-stream neighbor (2509, 2541) and None endpoints (2497, 2526)
        ms_r = MaterialStream(); ms_r.name = "MS_RerouteUnit"
        nms_r = self.gfx.create_node_item(ms_r, self.container)
        self.gfx.scene.addItem(nms_r)

        l_u_in = NodeLine(nsp2.output[1].get_center(), nms_r.input[0].get_center(), "op")
        l_u_in.source = nsp2.output[1]
        l_u_in.target = nms_r.input[0]
        nsp2.output[1].out_lines.append(l_u_in)
        nms_r.input[0].in_lines.append(l_u_in)
        self.gfx.scene.addItem(l_u_in)

        l_u_out = NodeLine(nms_r.output[0].get_center(), nmx.input[1].get_center(), "op")
        l_u_out.source = nms_r.output[0]
        l_u_out.target = nmx.input[1]
        nms_r.output[0].out_lines.append(l_u_out)
        nmx.input[1].in_lines.append(l_u_out)
        self.gfx.scene.addItem(l_u_out)

        nms_r._reroute_material_stream("destination")
        nms_r._reroute_material_stream("source")

        # Reroute when source/target is already None (lines 2497, 2526)
        nms_r.output[0].out_lines.append(l_u_out)
        nms_r._reroute_material_stream("destination")
        nms_r.input[0].in_lines.append(l_u_in)
        nms_r._reroute_material_stream("source")


if __name__ == "__main__":
    unittest.main()
