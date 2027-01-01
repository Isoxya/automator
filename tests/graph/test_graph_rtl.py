# -*- coding: utf-8 -*-
"""Right-to-left graph layout, anchors, controls and hit testing."""

import unittest
from unittest import mock

from isoxya.graph.layout import (
    FLOW_IN, hit_test, layout_level, menu_rect, open_rect, pin_anchor_key,
    _curve_point,
)
from isoxya.graph.scene import build_scene
from tests.graph.test_graph_level import level_of, loop, setv


class GraphRtlTest(unittest.TestCase):
    def setUp(self):
        for target in (
                "isoxya.graph.layout.is_rtl",
                "isoxya.graph.wire_hit.is_rtl"):
            patcher = mock.patch(target, return_value=True)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_flow_actions_and_pins_run_right_to_left(self):
        level = level_of([setv("a = 1"), setv("b = 2")])
        layout = layout_level(level)
        self.assertTrue(layout.rtl)
        self.assertGreater(layout.boxes["@start"].x,
                           layout.boxes["a1"].x)
        self.assertGreater(layout.boxes["a1"].x,
                           layout.boxes["a2"].x)
        self.assertGreater(layout.boxes["a2"].x,
                           layout.boxes["@end"].x)
        for edge in level.flow_edges:
            start = layout.anchor(edge.src, pin_anchor_key(edge.kind))
            end = layout.anchor(edge.dst, FLOW_IN)
            self.assertGreater(start[0], end[0])

    def test_saved_display_position_is_not_mirrored_again(self):
        level = level_of([setv("a = 1"), setv("b = 2")])
        layout = layout_level(level, positions={"a2": [900, 700]})
        box = layout.boxes["a2"]
        self.assertEqual((box.x, box.y), (900, 700))
        self.assertEqual(layout.anchor("a2", FLOW_IN)[0], box.right)

    def test_menu_and_open_button_move_to_the_left(self):
        level = level_of([loop(setv("a = 1"))], variables={"rows": [1]})
        layout = layout_level(level)
        box = layout.boxes["a1"]
        menu = menu_rect(box, layout.rtl)
        self.assertEqual(menu.x, box.x + 10)
        hit = hit_test(level, layout, menu.x + menu.w / 2,
                       menu.y + menu.h / 2)
        self.assertEqual((hit.kind, hit.card), ("menu", "a1"))
        button = open_rect(box, layout.rtl)
        self.assertGreater(button.x, menu.right)
        hit = hit_test(level, layout, button.x + 5, button.y + 5)
        self.assertEqual(hit.kind, "open")

    def test_flow_in_and_row_ports_use_the_right_edge(self):
        level = level_of([setv("a = @x")], variables={"x": 1})
        layout = layout_level(level)
        box = layout.boxes["a1"]
        self.assertEqual(layout.anchor("a1", FLOW_IN)[0], box.right)
        self.assertEqual(hit_test(level, layout, *layout.anchor(
            "a1", FLOW_IN)).kind, "flow_in")
        port = level.cards["a1"].inputs[0]
        point = layout.anchor("a1", port.key)
        self.assertEqual(point[0], box.right)
        self.assertEqual(hit_test(level, layout, *point).kind, "port")

    def test_wire_hit_test_uses_the_right_to_left_curve(self):
        actions = [
            {"id": "a1", "name": "Get_Page_Title",
             "save_to": "page_title"},
            {"id": "a2", "name": "String_Operation", "operation": "Length",
             "text": "@page_title", "save_to": ""},
        ]
        scene = build_scene(actions, {})
        edge = scene.level.data_edges[0]
        start = scene.layout.anchor(edge.src, edge.src_key)
        end = scene.layout.anchor(edge.dst, edge.dst_key)
        self.assertGreater(start[0], end[0])
        point = _curve_point(start, end, 0.2)
        hit = hit_test(scene.level, scene.layout, point[0], point[1])
        self.assertEqual((hit.kind, hit.key), ("wire", edge))


if __name__ == "__main__":
    unittest.main()
