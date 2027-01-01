# -*- coding: utf-8 -*-
"""Curve sampling for hit-testing graph wires in either text direction."""

import math

from isoxya.i18n import is_rtl


def _curve_point(start, end, t, rtl=None):
    """The point on a wire's Bezier, matching the painter's curve."""
    if rtl is None:
        rtl = is_rtl()
    x1, y1 = start
    x2, y2 = end
    reach = max(40.0, min(abs(x2 - x1) * 0.5, 240))
    direction = -1 if rtl else 1
    c1x, c1y = x1 + reach * direction, y1
    c2x, c2y = x2 - reach * direction, y2
    back = 1 - t
    x = (back ** 3 * x1 + 3 * back * back * t * c1x
         + 3 * back * t * t * c2x + t ** 3 * x2)
    y = (back ** 3 * y1 + 3 * back * back * t * c1y
         + 3 * back * t * t * c2y + t ** 3 * y2)
    return x, y


def _segment_distance(a, b, x, y):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    if length <= 0:
        return math.hypot(a[0] - x, a[1] - y)
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / length))
    return math.hypot(a[0] + t * dx - x, a[1] + t * dy - y)


def _curve_distance(start, end, x, y, rtl=None):
    """How far a point is from a drawn wire."""
    previous = start
    closest = float("inf")
    for step in range(1, 25):
        point = _curve_point(start, end, step / 24, rtl)
        closest = min(closest, _segment_distance(previous, point, x, y))
        previous = point
    return closest
