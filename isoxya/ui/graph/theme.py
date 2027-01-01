# -*- coding: utf-8 -*-
"""Colours and small labels shared by the graph painter and its overlays."""

import colorsys
import zlib
from dataclasses import dataclass

from isoxya.i18n import _
from isoxya.graph import ports as kinds


@dataclass(frozen=True)
class Theme:
    background: tuple
    card_fill: tuple
    card_line: tuple
    header_line: tuple
    text: tuple
    dim: tuple
    flow: tuple
    accent: tuple
    warning: tuple
    error: tuple
    chip: tuple
    grid: tuple
    saturation: float
    lightness: float


DARK = Theme(
    background=(0.14, 0.14, 0.15, 1.0),
    card_fill=(0.21, 0.21, 0.22, 1.0),
    card_line=(1, 1, 1, 0.16),
    header_line=(1, 1, 1, 0.10),
    text=(0.96, 0.96, 0.97, 1.0),
    dim=(0.96, 0.96, 0.97, 0.58),
    flow=(0.78, 0.78, 0.82, 0.85),
    accent=(0.21, 0.52, 0.89, 1.0),
    warning=(0.96, 0.62, 0.10, 1.0),
    error=(0.90, 0.33, 0.35, 1.0),
    chip=(1, 1, 1, 0.10),
    grid=(1, 1, 1, 0.05),
    saturation=0.55, lightness=0.64)

LIGHT = Theme(
    background=(0.96, 0.96, 0.96, 1.0),
    card_fill=(1.0, 1.0, 1.0, 1.0),
    card_line=(0, 0, 0, 0.20),
    header_line=(0, 0, 0, 0.10),
    text=(0.12, 0.12, 0.13, 1.0),
    dim=(0.12, 0.12, 0.13, 0.58),
    flow=(0.30, 0.30, 0.34, 0.85),
    accent=(0.21, 0.52, 0.89, 1.0),
    warning=(0.80, 0.45, 0.0, 1.0),
    error=(0.75, 0.16, 0.18, 1.0),
    chip=(0, 0, 0, 0.07),
    grid=(0, 0, 0, 0.07),
    saturation=0.60, lightness=0.42)


def variable_color(name, theme):
    """A stable colour for a variable name, so its wires are easy to follow."""
    hue = (zlib.crc32(str(name).encode("utf-8")) % 360) / 360.0
    red, green, blue = colorsys.hls_to_rgb(
        hue, theme.lightness, theme.saturation)
    return (red, green, blue, 1.0)


# What the little mark before a variable's name says about its kind.
GLYPHS = {
    kinds.DICT: "{ }", kinds.LIST: "[ ]", kinds.TEXT: "Aa",
    kinds.NUMBER: "#", kinds.BOOL: "✓", kinds.FILE: "▤", kinds.ANY: "",
}
KIND_WORDS = {
    kinds.DICT: _("dictionary"), kinds.LIST: _("list"), kinds.TEXT: _("text"),
    kinds.NUMBER: _("number"), kinds.BOOL: _("true or false"),
    kinds.FILE: _("file"), kinds.ANY: _("value"),
}
_CONTAINERS = (kinds.DICT, kinds.LIST)
