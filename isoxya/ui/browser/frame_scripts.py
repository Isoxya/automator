# -*- coding: utf-8 -*-
"""Page-side recorder, eyedropper, coordinate picker and element hider code.

The embedded browser injects this script through a WebKit user script with
``ALL_FRAMES`` so elements inside iframes are reachable too.  A small message
bridge lets the top frame hand the current capture state down to frames that
load later.
"""

import json
from pathlib import Path

DEFAULT_SELECTOR = "XPath"
HIGHLIGHT_CLASS = "isoxya-highlight"

_FRAME_SCRIPT_PATH = (
    Path(__file__).resolve().parents[3]
    / "assets" / "browser" / "frame_script.js"
)
FRAME_SCRIPT = "\n" + _FRAME_SCRIPT_PATH.read_text(
    encoding="utf-8"
).replace("__ISOXYA_HIGHLIGHT_CLASS__", HIGHLIGHT_CLASS)


NETWORK_IDLE_SCRIPT = r"""
(function() {
    if (window.__wsNetworkIdle) return;
    var state = window.__wsNetworkIdle = {
        pending: 0,
        last: Date.now(),
        events: 0
    };
    function begin() {
        state.pending += 1;
        state.events += 1;
        state.last = Date.now();
    }
    function end() {
        state.pending = Math.max(0, state.pending - 1);
        state.events += 1;
        state.last = Date.now();
    }

    var originalFetch = window.fetch;
    if (typeof originalFetch === 'function') {
        window.fetch = function() {
            begin();
            var promise;
            try {
                promise = originalFetch.apply(this, arguments);
            } catch (error) {
                end();
                throw error;
            }
            if (promise && typeof promise.then === 'function') {
                promise.then(end, end);
            } else {
                end();
            }
            return promise;
        };
    }

    var XHR = window.XMLHttpRequest;
    if (XHR && XHR.prototype && !XHR.prototype.__wsNetworkPatched) {
        XHR.prototype.__wsNetworkPatched = true;
        var originalSend = XHR.prototype.send;
        XHR.prototype.send = function() {
            begin();
            var finished = false;
            var xhr = this;
            function finish() {
                if (finished) return;
                finished = true;
                end();
            }
            try {
                xhr.addEventListener('loadend', finish);
                xhr.addEventListener('error', finish);
                xhr.addEventListener('abort', finish);
                xhr.addEventListener('timeout', finish);
            } catch (error) {}
            try {
                return originalSend.apply(this, arguments);
            } catch (error) {
                finish();
                throw error;
            }
        };
    }
})();
"""


def apply_mode_js(recorder, eyedropper, method=DEFAULT_SELECTOR, flush=True,
                  eyedropper_method=None, coordinates=False,
                  coordinate_picker=False, coordinate_picker_axis="X",
                  hide_element=False):
    """JavaScript that updates the mode in the top frame and its children."""
    picker_method = eyedropper_method or method or DEFAULT_SELECTOR
    picker_axis = str(coordinate_picker_axis or "X").strip().upper()
    if picker_axis not in ("X", "Y"):
        picker_axis = "X"
    return "".join([
        # The user script normally installs this bridge before the page loads.
        # If that hook was unavailable, at least keep the top frame working.
        "if (!window.__isoxyaApplyMode) {",
        FRAME_SCRIPT,
        "}\n",
        "if (window.__isoxyaApplyMode) {",
        " window.__isoxyaApplyMode({",
        f"recorder: {'true' if recorder else 'false'}, ",
        f"eyedropper: {'true' if eyedropper else 'false'}, ",
        f"coordinates: {'true' if coordinates else 'false'}, ",
        f"coordinate_picker: {'true' if coordinate_picker else 'false'}, ",
        f"coordinate_picker_axis: {json.dumps(picker_axis)}, ",
        f"hide_element: {'true' if hide_element else 'false'}, ",
        f"method: {json.dumps(str(method or DEFAULT_SELECTOR))}, ",
        f"eyedropper_method: {json.dumps(str(picker_method))}, ",
        f"flush: {'true' if flush else 'false'}",
        "}); }",
    ])
