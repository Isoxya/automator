# -*- coding: utf-8 -*-
"""A scaled, non-interactive live preview managed by a project card.

The project manager peeks at the browser that belongs to a Project Manager
run.  It never borrows the editor's browser: the view reparented here is the
run session's own headless tab view, and it goes back into its own hidden
window when the peek closes.  Keeping the two browsers separate leaves a
running editor project untouched while a project-manager run is previewed.
"""

import gi

gi.require_version("Gtk", "4.0")

from gi.repository import Graphene, Gtk

# The preview takes the card's full width.  Its height follows the project's
# aspect ratio but stays compact enough for a project card.
PREVIEW_MIN_WIDTH = 240
PREVIEW_NATURAL_WIDTH = 640
PREVIEW_MIN_HEIGHT = 120
PREVIEW_MAX_HEIGHT = 360


def fit_rect(source_width, source_height, width, height):
    """Scale ``source`` to fit inside ``width`` x ``height``, centered.

    Returns ``(scale, offset_x, offset_y)``.  Both the width and the height
    constrain the scale, so portrait and landscape projects are always shown
    whole rather than cropped.
    """
    source_width = max(1, int(source_width))
    source_height = max(1, int(source_height))
    width = max(0, int(width))
    height = max(0, int(height))
    if width <= 0 or height <= 0:
        return 0.0, 0.0, 0.0
    scale = min(width / float(source_width),
                height / float(source_height))
    drawn_width = source_width * scale
    drawn_height = source_height * scale
    return (
        scale,
        (width - drawn_width) / 2.0,
        (height - drawn_height) / 2.0,
    )


class ScaledBrowserPreview(Gtk.Widget):
    """Host one live browser view at its logical size, scaled to fit.

    The child is always allocated at the project's configured viewport (the
    same size it gets in its hidden run window), then painted with a scale
    transform.  Automation therefore keeps working against its normal layout
    while the card shows the whole browser without scrollbars.
    """

    def __init__(self):
        super().__init__()
        self._child = None
        self._source_width = 1280
        self._source_height = 720
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.set_hexpand(True)
        self.set_vexpand(False)
        self.set_halign(Gtk.Align.FILL)

    # -- live child ------------------------------------------------------- #
    def get_preview(self):
        return self._child

    def do_unrealize(self):
        # The card hooks restore live previews before rebuilding or closing;
        # this is the last-resort guard for an unrealized card destroying the
        # run's own browser view along with it.
        child = self._child
        self._child = None
        if child is not None and child.get_parent() is self:
            child.unparent()
        Gtk.Widget.do_unrealize(self)

    def set_preview(self, child):
        """Show ``child``, or clear it with ``None``.

        The caller removes the view from its old container first; this widget
        owns it only while it is attached.  Clearing unparents the child so it
        can be put back into the run's own hidden window.
        """
        if child is self._child:
            return
        old = self._child
        self._child = child
        if old is not None and old.get_parent() is self:
            old.unparent()
        if child is not None and child.get_parent() is not self:
            child.set_parent(self)
        self.queue_resize()
        self.queue_draw()

    def set_source_size(self, width, height):
        """Remember the run viewport whose layout the preview represents."""
        try:
            width = max(1, int(width))
            height = max(1, int(height))
        except (TypeError, ValueError):
            return
        if (width, height) == (self._source_width, self._source_height):
            return
        self._source_width = width
        self._source_height = height
        self.queue_resize()
        self.queue_draw()

    # -- GTK layout and drawing ------------------------------------------ #
    def _height_for_width(self, width):
        try:
            width = max(1, int(width))
        except (TypeError, ValueError):
            width = PREVIEW_NATURAL_WIDTH
        height = round(
            width * self._source_height / float(self._source_width))
        return max(PREVIEW_MIN_HEIGHT, min(PREVIEW_MAX_HEIGHT, height))

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return (PREVIEW_MIN_WIDTH, PREVIEW_NATURAL_WIDTH, -1, -1)
        width = for_size if for_size > 0 else PREVIEW_NATURAL_WIDTH
        height = self._height_for_width(width)
        return (height, height, -1, -1)

    def do_size_allocate(self, width, height, baseline):
        child = self._child
        if child is not None:
            child.allocate(
                self._source_width, self._source_height, -1, None)

    def do_snapshot(self, snapshot):
        child = self._child
        width = self.get_width()
        height = self.get_height()
        if child is None or width <= 0 or height <= 0:
            return
        scale, offset_x, offset_y = fit_rect(
            self._source_width, self._source_height, width, height)
        if scale <= 0:
            return
        snapshot.save()
        try:
            snapshot.translate(Graphene.Point().init(offset_x, offset_y))
            snapshot.scale(scale, scale)
            self.snapshot_child(child, snapshot)
        finally:
            snapshot.restore()


__all__ = [
    "PREVIEW_MAX_HEIGHT", "PREVIEW_MIN_HEIGHT", "PREVIEW_MIN_WIDTH",
    "PREVIEW_NATURAL_WIDTH", "ScaledBrowserPreview", "fit_rect",
]
