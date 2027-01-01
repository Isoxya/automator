# -*- coding: utf-8 -*-
"""Painting a whole scene must never raise after cosmetic changes."""

import unittest
from unittest import mock

import cairo

from isoxya.graph.layout import Box, layout_level
from isoxya.graph.scene import build_scene
from isoxya.ui.graph.painter import DARK, PaintState, Painter
from isoxya.ui.graph.text_fit import (
    move_text_left, move_text_right, text_bounds,
)
from isoxya.variables import registry as reg


class PaintTest(unittest.TestCase):
    def test_paints_actions_and_variable_cards(self):
        actions = [
            {"id": "a1", "name": "Get_Page_Title", "save_to": "title"},
            {"id": "a2", "name": "String_Operation", "operation": "Length",
             "text": "@title", "save_to": "result"},
        ]
        state = {"graph": {"variable_cards": {}}, "actions": {"positions": {}}}
        scene = build_scene(
            actions, {"title": "x"},
            view_state=state,
            registry=[reg.Variable("title", type="string")])
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1200, 800)
        cr = cairo.Context(surface)
        painter = Painter(DARK)
        view = Box(-100, -100, 2000, 1400)
        painter.paint(cr, scene.level, scene.layout, view,
                      PaintState(zoom=1.0), None)
        painter.paint_overlay(cr, scene.level, scene.layout, view,
                              PaintState(zoom=1.0), __import__(
                                  "isoxya.ui.graph.painter",
                                  fromlist=["Overlay"]).Overlay(), {})

    def test_wire_culling_includes_the_curve_bulge(self):
        view = Box(690, -10, 100, 60)
        self.assertTrue(Painter._visible((100, 0), (500, 0), view))

    def test_paints_a_right_to_left_graph(self):
        actions = [
            {"id": "a1", "name": "Open_URL", "url": "https://example.com"},
            {"id": "a2", "name": "Get_Page_Title", "save_to": "title"},
        ]
        state = {"graph": {"variable_cards": {}}, "actions": {"positions": {}}}
        with mock.patch("isoxya.ui.graph.painter.is_rtl", return_value=True), \
                mock.patch("isoxya.graph.layout.is_rtl", return_value=True):
            scene = build_scene(
                actions, {"title": "x"}, view_state=state,
                registry=[reg.Variable("title", type="string")])
            self.assertTrue(scene.layout.rtl)
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1200, 800)
            cr = cairo.Context(surface)
            view = Box(0, 0, scene.layout.width, scene.layout.height)
            Painter(DARK).paint(cr, scene.level, scene.layout, view,
                                PaintState(zoom=1.0), None)

    def test_rtl_text_anchors_follow_pango_drawn_bounds(self):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 100)
        cr = cairo.Context(surface)
        painter = Painter(DARK)
        layout = painter.text.layout(cr, "فتح عنوان URL", 13, width=200)
        offset, width, _height = text_bounds(layout)
        self.assertGreater(offset, 0)
        move_text_right(cr, layout, 180, 20)
        x, _y = cr.get_current_point()
        self.assertAlmostEqual(x + offset + width, 180)
        move_text_left(cr, layout, 40, 20)
        x, _y = cr.get_current_point()
        self.assertAlmostEqual(x + offset, 40)

    def test_paints_an_expanded_variable_card(self):
        actions = [
            {"id": "a1", "name": "Set_Variable",
             "assignment": "user = {'name': 'A', 'age': 2}"},
            {"id": "a2", "name": "Open_URL", "url": "@user.name"},
        ]
        state = {"graph": {"variable_cards": {}}, "actions": {"positions": {}}}
        scene = build_scene(
            actions, {"user": {"name": "A", "age": 2}},
            expanded=("user",), view_state=state,
            registry=[reg.Variable("user", type="dictionary")],
            variable_cards=True)
        self.assertNotIn("@variables", scene.level.cards)
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1200, 800)
        cr = cairo.Context(surface)
        painter = Painter(DARK)
        view = Box(-100, -100, 2000, 1400)
        painter.paint(cr, scene.level, scene.layout, view,
                      PaintState(zoom=1.0), None)


if __name__ == "__main__":
    unittest.main()
