# -*- coding: utf-8 -*-
"""Place Pango layouts by their drawn bounds in either text direction."""


def text_bounds(layout):
    """Return the layout's drawn x offset, width and line height."""
    logical = layout.get_pixel_extents()[1]
    height = layout.get_pixel_size()[1]
    return logical.x, logical.width, height


def move_text_left(cr, layout, left, y):
    """Place a layout so its drawn left edge lands at ``left``."""
    offset, _width, _height = text_bounds(layout)
    cr.move_to(left - offset, y)


def move_text_right(cr, layout, right, y):
    """Place a layout so its drawn right edge lands at ``right``."""
    offset, width, _height = text_bounds(layout)
    cr.move_to(right - offset - width, y)


def move_text_centered(cr, layout, center, y):
    """Place a layout so its drawn box is centred on ``center``."""
    offset, width, _height = text_bounds(layout)
    cr.move_to(center - width / 2 - offset, y)
