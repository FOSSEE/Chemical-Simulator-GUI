"""Tests for the Connections tab dropdowns in BaseDockWidget.

Choosing a component from an Upstream/Downstream dropdown calls
connect_material_stream(), which wires the two nodes together on the canvas
the same way a drag-to-connect does.
"""
import os
import sys
import unittest
from unittest.mock import patch, MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src', 'main'))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src', 'main', 'python'))

from PyQt5.QtCore import QPointF
from PyQt5.QtWidgets import QApplication, QFormLayout, QGraphicsScene, QGraphicsView

app = QApplication.instance() or QApplication(sys.argv)

import python.utils.Container  # import before Graphics (circular import)
from python.utils.ComponentSelector import compound_selected
from python.utils.Streams import MaterialStream
from python.utils.UnitOperations import Heater, Mixer, Splitter
from python.utils.Graphics import NodeLine, lst, dock_widget_lst
from python.utils.Container import Container
from python.DockWidgets.DockWidget import BaseDockWidget

dock_module = sys.modules[BaseDockWidget.__module__]


class ConnectionsDropdownTest(unittest.TestCase):

    def setUp(self):
        compound_selected[:] = ["Water(chemsep)", "Ethanol(chemsep)"]
        lst.clear()
        dock_widget_lst.clear()
        Mixer.counter = Heater.counter = Splitter.counter = MaterialStream.counter = 1
        self.container = Container(MagicMock(), QGraphicsView())
        self.snapshot = patch.object(self.container.graphics, "push_snapshot").start()
        self.warning = patch.object(dock_module.QMessageBox, "warning").start()
        self.timers = []
        timer = patch.object(dock_module, "QTimer").start()
        timer.singleShot.side_effect = lambda _ms, fn: self.timers.append(fn)

    def tearDown(self):
        patch.stopall()
        lst.clear()
        dock_widget_lst.clear()

    # ---------- helpers ----------

    def add(self, obj):
        return self.container.add_unit_operation(obj)

    def ms(self):
        return self.add(MaterialStream(compound_selected))

    def wire(self, src, src_idx, tgt, tgt_idx):
        line = NodeLine(QPointF(0, 0), QPointF(100, 0), 'op')
        line.source = src.output[src_idx]
        line.target = tgt.input[tgt_idx]
        src.output[src_idx].out_lines.append(line)
        tgt.input[tgt_idx].in_lines.append(line)
        self.container.scene.addItem(line)
        return line

    def combo(self, node, row):
        node.dock_widget.refresh_connections()
        layout = node.dock_widget.connections_layout
        return layout.itemAt(row, QFormLayout.FieldRole).layout().itemAt(0).widget()

    def choices(self, node, row):
        combo = self.combo(node, row)
        return [combo.itemText(i) for i in range(combo.count())]

    def choose(self, node, row, name):
        combo = self.combo(node, row)
        index = combo.findText(name)
        self.assertGreater(index, 0, f"{name} is not offered in this dropdown")
        combo.activated.emit(index)

    def connected(self, src_socket, tgt_socket):
        return any(line.target is tgt_socket for line in src_socket.out_lines)

    def warned(self, text):
        return any(text in call.args[2] for call in self.warning.call_args_list)

    # ---------- dropdown contents ----------

    def test_material_stream_offers_components_with_a_free_socket(self):
        ms, heater, mixer = self.ms(), self.add(Heater()), self.add(Mixer())
        busy_heater = self.add(Heater())
        self.wire(busy_heater, 0, self.ms(), 0)  # its only output is taken

        self.assertEqual(
            self.choices(ms, 0),
            ["Not Connected", heater.name, mixer.name],
        )

    def test_component_offers_only_free_material_streams(self):
        heater = self.add(Heater())
        free_ms, used_ms = self.ms(), self.ms()
        self.wire(used_ms, 0, self.add(Mixer()), 0)  # used_ms output already in use

        upstream = self.choices(heater, 0)
        self.assertIn(free_ms.name, upstream)
        self.assertNotIn(used_ms.name, upstream)

    def test_connected_dropdown_is_locked(self):
        ms, heater = self.ms(), self.add(Heater())
        self.wire(ms, 0, heater, 0)
        combo = self.combo(heater, 0)
        self.assertEqual(combo.currentText(), ms.name)
        self.assertFalse(combo.isEnabled())

    def test_choosing_not_connected_does_nothing(self):
        ms, heater = self.ms(), self.add(Heater())
        self.combo(ms, 0).activated.emit(0)
        self.assertEqual(heater.output[0].out_lines, [])

    # ---------- successful connections ----------

    def test_material_stream_upstream_connects_component_output(self):
        ms, heater = self.ms(), self.add(Heater())
        with patch.object(self.container, "invalidate_simulation_state") as invalidate:
            self.choose(ms, 0, heater.name)

        self.assertTrue(self.connected(heater.output[0], ms.input[0]))
        line = ms.input[0].in_lines[0]
        self.assertIs(line.scene(), self.container.scene)
        self.assertIs(heater.obj.output_stms[1], ms.obj)
        self.assertFalse(heater.simulation_valid)
        invalidate.assert_called_once()
        self.snapshot.assert_called_once()

        # Both property windows refresh on the next event loop pass
        for refresh in self.timers:
            refresh()
        self.assertEqual(self.combo(ms, 0).currentText(), heater.name)
        self.assertEqual(self.combo(heater, 1).currentText(), ms.name)

    def test_material_stream_downstream_connects_component_input(self):
        ms, heater = self.ms(), self.add(Heater())
        self.choose(ms, 1, heater.name)
        self.assertTrue(self.connected(ms.output[0], heater.input[0]))
        self.assertIs(heater.obj.input_stms[1], ms.obj)

    def test_component_upstream_connects_material_stream_output(self):
        ms, heater = self.ms(), self.add(Heater())
        self.choose(heater, 0, ms.name)
        self.assertTrue(self.connected(ms.output[0], heater.input[0]))
        self.assertIs(heater.obj.input_stms[1], ms.obj)

    def test_component_downstream_connects_material_stream_input(self):
        ms, heater = self.ms(), self.add(Heater())
        self.choose(heater, 1, ms.name)
        self.assertTrue(self.connected(heater.output[0], ms.input[0]))
        self.assertIs(heater.obj.output_stms[1], ms.obj)

    def test_splitter_target_redistributes_and_source_refreshes_names(self):
        feed, splitter, product = self.ms(), self.add(Splitter()), self.ms()
        dock = splitter.dock_widget
        with patch.object(dock, "auto_distribute_from_input") as distribute:
            self.choose(splitter, 0, feed.name)
        distribute.assert_called_once()

        self.timers.clear()
        self.choose(splitter, 2, product.name)  # rows: Upstream 1, Downstream 1, Downstream 2
        self.assertIn(dock.update_connected_component_names, self.timers)
        self.assertTrue(self.connected(splitter.output[1], product.input[0]))

    def test_connection_without_container_skips_snapshot(self):
        ms, heater = self.ms(), self.add(Heater())
        ms.container = None
        ms.dock_widget.connect_material_stream("Upstream", ms.input[0], heater)
        self.assertTrue(self.connected(heater.output[0], ms.input[0]))
        self.snapshot.assert_not_called()

    # ---------- rejected connections ----------

    def test_ignores_missing_node_or_selection(self):
        ms, heater = self.ms(), self.add(Heater())
        dock = ms.dock_widget
        dock.connect_material_stream("Upstream", ms.input[0], None)
        dock.node_item = None
        dock.connect_material_stream("Upstream", ms.input[0], heater)
        self.assertEqual(ms.input[0].in_lines, [])
        self.warning.assert_not_called()

    def test_ignores_stream_to_stream_and_unit_to_unit(self):
        ms1, ms2 = self.ms(), self.ms()
        heater, cooler = self.add(Heater()), self.add(Heater())
        ms1.dock_widget.connect_material_stream("Upstream", ms1.input[0], ms2)
        heater.dock_widget.connect_material_stream("Upstream", heater.input[0], cooler)
        self.assertEqual(ms1.input[0].in_lines, [])
        self.assertEqual(heater.input[0].in_lines, [])
        self.warning.assert_not_called()

    def test_component_on_another_canvas_is_rejected(self):
        ms, heater = self.ms(), self.add(Heater())
        other_scene = QGraphicsScene()
        self.container.scene.removeItem(heater)
        other_scene.addItem(heater)

        ms.dock_widget.connect_material_stream("Upstream", ms.input[0], heater)

        self.assertTrue(self.warned("not present on the current canvas"))
        self.assertEqual(ms.input[0].in_lines, [])

    def test_material_stream_side_already_connected_is_rejected(self):
        ms, heater1, heater2 = self.ms(), self.add(Heater()), self.add(Heater())
        self.wire(heater1, 0, ms, 0)
        ms.dock_widget.connect_material_stream("Upstream", ms.input[0], heater2)
        self.assertTrue(self.warned(f"{ms.name} input is already connected"))
        self.assertEqual(heater2.output[0].out_lines, [])

    def test_selected_material_stream_already_connected_is_rejected(self):
        ms, heater, mixer = self.ms(), self.add(Heater()), self.add(Mixer())
        self.wire(ms, 0, mixer, 0)
        heater.dock_widget.connect_material_stream("Upstream", heater.input[0], ms)
        self.assertTrue(self.warned(f"{ms.name} output is already connected"))
        self.assertEqual(heater.input[0].in_lines, [])

    def test_wrong_or_busy_socket_is_ignored(self):
        ms, heater, other = self.ms(), self.add(Heater()), self.ms()
        ms_dock, heater_dock = ms.dock_widget, heater.dock_widget

        # Wrong socket direction for each of the four cases
        ms_dock.connect_material_stream("Upstream", ms.output[0], heater)
        ms_dock.connect_material_stream("Downstream", ms.input[0], heater)
        heater_dock.connect_material_stream("Upstream", heater.output[0], ms)
        heater_dock.connect_material_stream("Downstream", heater.input[0], ms)

        # Socket already holding a line (but the other node side is free)
        self.wire(other, 0, heater, 0)
        heater_dock.connect_material_stream("Upstream", heater.input[0], ms)

        self.assertEqual(ms.input[0].in_lines, [])
        self.assertEqual(ms.output[0].out_lines, [])
        self.assertEqual(heater.output[0].out_lines, [])
        self.assertEqual(len(heater.input[0].in_lines), 1)
        self.warning.assert_not_called()

    def test_busy_socket_on_material_stream_side_is_ignored(self):
        ms, heater = self.ms(), self.add(Heater())
        line = MagicMock()
        ms.input[0].in_lines.append(line)
        ms.output[0].out_lines.append(line)
        with patch.object(ms.dock_widget, "is_material_stream_side_in_use", return_value=False):
            ms.dock_widget.connect_material_stream("Upstream", ms.input[0], heater)
            ms.dock_widget.connect_material_stream("Downstream", ms.output[0], heater)
        heater.dock_widget.connect_material_stream("Downstream", heater.output[0], self.ms())
        self.assertEqual(heater.input[0].in_lines, [])
        self.assertEqual(len(heater.output[0].out_lines), 1)
        self.assertEqual(ms.input[0].in_lines, [line])
        ms.input[0].in_lines.clear()
        ms.output[0].out_lines.clear()

    def test_component_without_free_socket_shows_error(self):
        ms, heater = self.ms(), self.add(Heater())
        self.wire(heater, 0, self.ms(), 0)
        ms.dock_widget.connect_material_stream("Upstream", ms.input[0], heater)
        self.assertTrue(self.warned("No available socket"))
        self.assertEqual(ms.input[0].in_lines, [])

    def test_failure_while_wiring_shows_error(self):
        ms, heater = self.ms(), self.add(Heater())
        with patch("python.utils.Graphics.NodeLine", side_effect=RuntimeError("boom")):
            ms.dock_widget.connect_material_stream("Upstream", ms.input[0], heater)
        self.assertTrue(self.warned("Could not create connection.\nboom"))
        self.assertEqual(ms.input[0].in_lines, [])


if __name__ == "__main__":
    unittest.main()
