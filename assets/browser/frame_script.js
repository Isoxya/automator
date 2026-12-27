(function() {
    if (window.__isoxyaFrameBridge) return;
    window.__isoxyaFrameBridge = true;

    var DEFAULT_METHOD = 'XPath';
    // One token drives the CSS rule and every class mutation below.
    var highlightClass = '__ISOXYA_HIGHLIGHT_CLASS__';
    var currentMode = {recorder: false, eyedropper: false, method: DEFAULT_METHOD,
                       eyedropper_method: DEFAULT_METHOD, coordinates: false,
                       coordinate_picker: false, coordinate_picker_axis: 'X',
                       hide_element: false};
    window.__isoxyaMode = currentMode;
    window.__recorderActive = false;
    window.__recorderBy = DEFAULT_METHOD;
    window.__eyedropperBy = DEFAULT_METHOD;
    window.__eyedropperEnabled = false;
    window.__isoxyaCoordinates = false;
    window.__coordinatePickerEnabled = false;
    window.__coordinatePickerAxis = 'X';
    window.__hideElementEnabled = false;

    // Remember the pointer so re-applying the eyedropper mode (after a tab
    // switch, reload, or iframe ready message) can restore its highlight
    // without waiting for the next mouseover.
    var pointerX = null;
    var pointerY = null;
    document.addEventListener('mousemove', function(e) {
        pointerX = e.clientX;
        pointerY = e.clientY;
    }, true);

    function getFramePath() {
        var path = [];
        var win = window;
        var depth = 0;
        while (win && win !== win.parent && depth < 20) {
            var parent = win.parent;
            var index = -1;
            var name = '';
            // Prefer the document's iframe/frame order, which is what the
            // automation drivers use.  Cross-origin parents fall back to the
            // window.frames collection.
            try {
                var frameNodes = parent.document.querySelectorAll('iframe, frame');
                for (var j = 0; j < frameNodes.length; j++) {
                    var frameNode = frameNodes[j];
                    var matches = false;
                    try { matches = frameNode.contentWindow === win; }
                    catch (e) { matches = false; }
                    if (matches) {
                        index = j;
                        name = frameNode.name || frameNode.id || '';
                        break;
                    }
                }
            } catch (e) {}
            if (index < 0) {
                try {
                    for (var k = 0; k < parent.frames.length; k++) {
                        if (parent.frames[k] === win) { index = k; break; }
                    }
                } catch (e) { index = -1; }
            }
            if (index < 0) break;
            if (!name) {
                try {
                    var frameElement = win.frameElement;
                    if (frameElement) name = frameElement.name || frameElement.id || '';
                } catch (e) { name = ''; }
            }
            path.unshift({index: index, name: String(name || '')});
            win = parent;
            depth++;
        }
        return path;
    }

    function postNative(handler, payload) {
        var text = typeof payload === 'string' ? payload : JSON.stringify(payload);
        try {
            if (window.webkit && window.webkit.messageHandlers &&
                window.webkit.messageHandlers[handler]) {
                window.webkit.messageHandlers[handler].postMessage(text);
                return true;
            }
        } catch (e) {}
        if (window.top && window.top !== window) {
            try {
                window.top.postMessage(
                    {__isoxyaNative: {handler: handler, payload: text}}, '*');
            } catch (e) {}
        }
        return false;
    }

    function broadcast(mode) {
        try {
            for (var i = 0; i < window.frames.length; i++) {
                try { window.frames[i].postMessage({__isoxyaMode: mode}, '*'); }
                catch (e) {}
            }
        } catch (e) {}
    }

    function clearHighlight() {
        if (window.__isoxyaLastHovered) {
            try {
                window.__isoxyaLastHovered.classList.remove(highlightClass);
            } catch (e) {}
            window.__isoxyaLastHovered = null;
        }
        try {
            var marked = document.querySelectorAll('.' + highlightClass);
            for (var i = 0; i < marked.length; i++) {
                try { marked[i].classList.remove(highlightClass); } catch (e) {}
            }
        } catch (e) {}
    }

    function highlightAtPointer() {
        if (pointerX === null || pointerY === null) return;
        try {
            var hovered = document.elementFromPoint(pointerX, pointerY);
            if (!hovered || hovered === document.documentElement ||
                hovered === document.body) {
                return;
            }
            clearHighlight();
            window.__isoxyaLastHovered = hovered;
            hovered.classList.add(highlightClass);
        } catch (e) {}
    }

    function applyMode(mode) {
        mode = mode || {};
        var wasRecorder = !!window.__recorderActive;
        var wasEyedropper = !!window.__eyedropperEnabled;
        var wasCoordinatePicker = !!window.__coordinatePickerEnabled;
        var opensPicker = (!!mode.eyedropper && !wasEyedropper) ||
            (!!mode.coordinate_picker && !wasCoordinatePicker);
        var flushBeforeSwitch = wasRecorder &&
            (!mode.recorder || opensPicker || !!mode.hide_element);
        if (flushBeforeSwitch) {
            if (mode.flush === false) {
                if (window.__isoxyaRecorderDiscardPending) {
                    try { window.__isoxyaRecorderDiscardPending(); } catch (e) {}
                }
            } else if (window.__recorderFlush) {
                try { window.__recorderFlush(); } catch (e) {}
            }
        }
        var pickerAxis = String(mode.coordinate_picker_axis ||
            currentMode.coordinate_picker_axis || 'X').trim().toUpperCase();
        if (pickerAxis !== 'X' && pickerAxis !== 'Y') pickerAxis = 'X';
        currentMode = {
            recorder: !!mode.recorder,
            eyedropper: !!mode.eyedropper,
            method: mode.method || currentMode.method || DEFAULT_METHOD,
            eyedropper_method: mode.eyedropper_method ||
                mode.method || currentMode.eyedropper_method || DEFAULT_METHOD,
            coordinates: !!mode.coordinates,
            coordinate_picker: !!mode.coordinate_picker,
            coordinate_picker_axis: pickerAxis,
            hide_element: !!mode.hide_element
        };
        window.__isoxyaMode = currentMode;
        window.__recorderActive = currentMode.recorder;
        window.__recorderBy = currentMode.method;
        window.__eyedropperBy = currentMode.eyedropper_method;
        window.__eyedropperEnabled = currentMode.eyedropper;
        window.__isoxyaCoordinates = currentMode.coordinates;
        window.__coordinatePickerEnabled = currentMode.coordinate_picker;
        window.__coordinatePickerAxis = currentMode.coordinate_picker_axis;
        window.__hideElementEnabled = currentMode.hide_element;
        if (window.__isoxyaCoordinatePickerSetActive) {
            try {
                window.__isoxyaCoordinatePickerSetActive(
                    currentMode.coordinate_picker,
                    currentMode.coordinate_picker_axis);
            } catch (e) {}
        }
        if (window.__isoxyaHideElementSetActive) {
            try {
                window.__isoxyaHideElementSetActive(
                    currentMode.hide_element);
            } catch (e) {}
        }
        if (!currentMode.eyedropper && !currentMode.hide_element) {
            clearHighlight();
        } else {
            if (window.__isoxyaEnsureEyedropperStyle) {
                try { window.__isoxyaEnsureEyedropperStyle(); } catch (e) {}
            }
            highlightAtPointer();
        }
        if (currentMode.recorder && !wasRecorder &&
            window.__isoxyaRecorderResetScroll) {
            try { window.__isoxyaRecorderResetScroll(); } catch (e) {}
        }
        if (window.__isoxyaRecorderSetActive) {
            try {
                window.__isoxyaRecorderSetActive(currentMode.recorder);
            } catch (e) {}
        }
        broadcast(currentMode);
    }
    window.__isoxyaApplyMode = applyMode;

    function getLocator(node, method) {
        if (!node || node.nodeType !== 1) return '';
        var classText = '';
        try {
            classText = node.getAttribute ? (node.getAttribute('class') || '')
                                          : String(node.className || '');
        } catch (e) { classText = ''; }
        if (method === 'ID' && node.id) return node.id;
        if (method === 'Class Name' && classText) return classText.split(' ')[0];
        if (method === 'Name' && node.name) return node.name;
        if (method === 'Tag Name') return node.tagName.toLowerCase();
        if (method === 'CSS Selector') {
            if (node.id) return '#' + node.id;
            var cssPath = node.tagName.toLowerCase();
            if (classText) {
                var cls = classText.trim().replace(/\s+/g, '.');
                if (cls) cssPath += '.' + cls;
            }
            return cssPath;
        }
        if (node.id !== '') return '//*[@id="' + node.id + '"]';
        if (node === document.body) return '/html/body';
        var siblings = node.parentNode ? node.parentNode.childNodes : [];
        var sameTagCount = 0, sameTagIndex = 1;
        var tagName = node.tagName.toLowerCase();
        for (var j = 0; j < siblings.length; j++) {
            var sibling = siblings[j];
            if (sibling.nodeType === 1 && sibling.tagName.toLowerCase() === tagName) {
                sameTagCount++;
                if (sibling === node) sameTagIndex = sameTagCount;
            }
        }
        var path = getLocator(node.parentNode, 'XPath') + '/' + tagName;
        return sameTagCount > 1 ? path + '[' + sameTagIndex + ']' : path;
    }
    window.__isoxyaGetLocator = getLocator;

    if (!window.__isoxyaRecorderInjected) {
        window.__isoxyaRecorderInjected = true;

        var pending = null;
        var lastX = window.scrollX, lastY = window.scrollY, scrollTimer = null;
        // Coordinate recording captures keys directly so shortcuts work on
        // pages without a focused text field.  Consecutive printable keys are
        // coalesced into one literal-text Press_Keys action.
        var keyBuffer = '', keyTimer = null;

        function eventPoint(e) {
            return {
                x: Math.round(Number(e.clientX) || 0),
                y: Math.round(Number(e.clientY) || 0)
            };
        }

        function recorderActive() {
            return !!window.__recorderActive && !window.__eyedropperEnabled
                && !window.__coordinatePickerEnabled
                && !window.__hideElementEnabled;
        }

        function canRecord(locator) {
            return !!locator || !!window.__isoxyaCoordinates;
        }

        function flushKeyBuffer() {
            if (keyTimer) {
                clearTimeout(keyTimer);
                keyTimer = null;
            }
            if (!keyBuffer) return;
            var text = keyBuffer;
            keyBuffer = '';
            postNative('recorderHandler', {
                type: 'keytext', by: window.__recorderBy,
                selector: '', value: text, flush: true,
                coordinates: true, frame_path: getFramePath()
            });
        }

        function scheduleKeyFlush() {
            if (keyTimer) clearTimeout(keyTimer);
            keyTimer = setTimeout(function() {
                keyTimer = null;
                if (!recorderActive()) {
                    keyBuffer = '';
                    return;
                }
                flushKeyBuffer();
            }, 350);
        }

        function appendKeyText(text) {
            if (!text) return;
            keyBuffer += text;
            scheduleKeyFlush();
        }

        function flushPending() {
            flushKeyBuffer();
            if (!pending) return;
            var target = pending;
            pending = null;
            if (!recorderActive()) return;
            var locator = getLocator(target, window.__recorderBy);
            if (canRecord(locator)) {
                postNative('recorderHandler', {
                    type: 'type', by: window.__recorderBy,
                    selector: locator || '',
                    value: target.value || '', flush: true,
                    coordinates: !!window.__isoxyaCoordinates,
                    frame_path: getFramePath()
                });
            }
        }
        window.__recorderFlush = flushPending;
        window.__isoxyaRecorderDiscardPending = function() {
            pending = null;
            keyBuffer = '';
            if (keyTimer) {
                clearTimeout(keyTimer);
                keyTimer = null;
            }
        };
        window.__isoxyaRecorderResetScroll = function() {
            lastX = window.scrollX;
            lastY = window.scrollY;
        };

        // Visibility changes made by the page become Hide_Element and
        // Show_Element actions.  Baseline every element when recording
        // starts so content that was already hidden is not reported.
        var visibilityObserver = null;
        var visibilityStates = null;

        function elementVisibleToRecorder(element) {
            if (!element || element.nodeType !== 1) return true;
            var node = element;
            while (node && node.nodeType === 1) {
                try {
                    var style = window.getComputedStyle(node);
                    if (style && (style.display === 'none' ||
                            style.visibility === 'hidden' ||
                            style.visibility === 'collapse')) {
                        return false;
                    }
                } catch (error) {}
                if (node.parentElement) {
                    node = node.parentElement;
                } else {
                    var root = node.getRootNode ? node.getRootNode() : null;
                    node = root && root.host ? root.host : null;
                }
            }
            return true;
        }

        function rememberVisibility(element) {
            if (!element || element.nodeType !== 1 || !visibilityStates) {
                return;
            }
            try {
                visibilityStates.set(
                    element, elementVisibleToRecorder(element));
            } catch (error) {}
        }

        function rememberSubtreeVisibility(element) {
            if (!element || element.nodeType !== 1) return;
            rememberVisibility(element);
            var descendants = element.querySelectorAll
                ? element.querySelectorAll('*') : [];
            for (var i = 0; i < descendants.length; i++) {
                rememberVisibility(descendants[i]);
            }
        }

        function reportVisibilityChange(element, visible) {
            if (!recorderActive()) return;
            try {
                if (element === document.documentElement ||
                    element === document.body) {
                    return;
                }
            } catch (error) {}
            var locator = getLocator(element, window.__recorderBy);
            if (!canRecord(locator)) return;
            postNative('recorderHandler', {
                type: visible ? 'show' : 'hide',
                by: window.__recorderBy, selector: locator || '',
                frame_path: getFramePath()
            });
        }

        function handleVisibilityMutations(records) {
            if (!recorderActive() || !visibilityStates) return;
            var changed = [];
            for (var i = 0; i < records.length; i++) {
                var record = records[i];
                if (record.type === 'childList') {
                    for (var j = 0; j < record.addedNodes.length; j++) {
                        var added = record.addedNodes[j];
                        if (added && added.nodeType === 1) {
                            rememberSubtreeVisibility(added);
                        }
                    }
                    continue;
                }
                if (record.type !== 'attributes') continue;
                var target = record.target;
                if (!target || target.nodeType !== 1) continue;
                if (changed.indexOf(target) === -1) changed.push(target);
            }
            for (var k = 0; k < changed.length; k++) {
                var element = changed[k];
                if (!visibilityStates.has(element)) {
                    rememberVisibility(element);
                    continue;
                }
                var wasVisible = !!visibilityStates.get(element);
                var isVisible = elementVisibleToRecorder(element);
                visibilityStates.set(element, isVisible);
                if (wasVisible !== isVisible) {
                    reportVisibilityChange(element, isVisible);
                }
            }
        }

        function setRecorderObserverActive(active) {
            if (!active) {
                if (visibilityObserver) {
                    try { visibilityObserver.disconnect(); } catch (error) {}
                }
                visibilityObserver = null;
                visibilityStates = null;
                return;
            }
            if (visibilityObserver) return;
            if (typeof MutationObserver === 'undefined' || !document.documentElement) {
                return;
            }
            visibilityStates = typeof WeakMap === 'function'
                ? new WeakMap() : null;
            if (!visibilityStates) return;
            var all = document.querySelectorAll('*');
            for (var i = 0; i < all.length; i++) {
                rememberVisibility(all[i]);
            }
            visibilityObserver = new MutationObserver(
                handleVisibilityMutations);
            visibilityObserver.observe(document.documentElement, {
                subtree: true,
                attributes: true,
                attributeOldValue: true,
                attributeFilter: [
                    'style', 'class', 'hidden', 'aria-hidden', 'open'
                ],
                childList: true
            });
        }
        window.__isoxyaRecorderSetActive = setRecorderObserverActive;

        function isToggle(target) {
            return target.type === 'checkbox' || target.type === 'radio';
        }

        document.addEventListener('input', function(e) {
            if (!recorderActive()) return;
            var target = e.target;
            if (!target || !target.tagName) return;
            if (target.tagName.toLowerCase() === 'select' || isToggle(target)) return;
            // File inputs are recorded via mousedown → fileinput, not type.
            if (target.tagName.toLowerCase() === 'input'
                && target.type === 'file') return;
            if (window.__isoxyaCoordinates) {
                // Keydown records ordinary typing.  Keep this fallback for
                // text inserted without a key event, such as a virtual
                // keyboard; composition is reported on compositionend.
                if (keyBuffer || e.isComposing) return;
                if (e.inputType === 'insertText' && e.data) {
                    appendKeyText(e.data);
                }
                return;
            }
            if (pending && pending !== target) flushPending();
            pending = target;
        }, true);

        document.addEventListener('compositionend', function(e) {
            if (!recorderActive() || !window.__isoxyaCoordinates) return;
            if (e.data) appendKeyText(e.data);
        }, true);

        document.addEventListener('paste', function(e) {
            if (!recorderActive() || !window.__isoxyaCoordinates) return;
            var text = '';
            try {
                var clipboard = e.clipboardData || window.clipboardData;
                text = clipboard ? clipboard.getData('text') || '' : '';
            } catch (err) {
                text = '';
            }
            if (text) appendKeyText(text);
        }, true);

        document.addEventListener('change', function(e) {
            if (!recorderActive()) return;
            var target = e.target;
            if (!target || !target.tagName) return;
            var locator = getLocator(target, window.__recorderBy);
            if (!locator) return;
            // File inputs are recorded via mousedown → fileinput, not type.
            if (target.tagName.toLowerCase() === 'input'
                && target.type === 'file') return;
            if (target.tagName.toLowerCase() === 'select') {
                flushPending();
                postNative('recorderHandler', {
                    type: 'select', by: window.__recorderBy, selector: locator,
                    value: target.value || '', frame_path: getFramePath()
                });
            } else if (isToggle(target)) {
                if (target.checked) {
                    postNative('recorderHandler', {
                        type: 'check', by: window.__recorderBy,
                        selector: locator, frame_path: getFramePath()
                    });
                }
            } else if (pending === target) {
                flushPending();
            }
        }, true);

        document.addEventListener('mousedown', function(e) {
            if (!recorderActive()) return;
            flushPending();
            var target = e.target;
            if (target && target.tagName === 'INPUT' && target.type === 'file') {
                var locator = getLocator(target, window.__recorderBy);
                if (!locator) return;
                postNative('recorderHandler', {
                    type: 'fileinput', by: window.__recorderBy, selector: locator,
                    frame_path: getFramePath()
                });
                return;
            }
            var locator = getLocator(target, window.__recorderBy);
            if (!canRecord(locator)) return;
            var point = eventPoint(e);
            postNative('recorderHandler', {
                type: 'click', by: window.__recorderBy,
                selector: locator || '',
                x: point.x, y: point.y, button: e.button,
                frame_path: getFramePath()
            });
        }, true);

        document.addEventListener('dblclick', function(e) {
            if (!recorderActive()) return;
            flushPending();
            var locator = getLocator(e.target, window.__recorderBy);
            if (!canRecord(locator)) return;
            var point = eventPoint(e);
            postNative('recorderHandler', {
                type: 'dblclick', by: window.__recorderBy,
                selector: locator || '',
                x: point.x, y: point.y,
                frame_path: getFramePath()
            });
        }, true);

        document.addEventListener('contextmenu', function(e) {
            if (!recorderActive()) return;
            e.preventDefault();
            flushPending();
            var locator = getLocator(e.target, window.__recorderBy);
            if (!canRecord(locator)) return;
            var point = eventPoint(e);
            postNative('recorderHandler', {
                type: 'contextmenu', by: window.__recorderBy,
                selector: locator || '',
                x: point.x, y: point.y,
                frame_path: getFramePath()
            });
        }, true);

        document.addEventListener('mouseover', function(e) {
            if (!recorderActive()) return;
            var target = e.target;
            if (!target || !target.tagName) return;
            var locator = getLocator(target, window.__recorderBy);
            if (!canRecord(locator)) return;
            var point = eventPoint(e);
            postNative('recorderHandler', {
                type: 'hover', by: window.__recorderBy,
                selector: locator || '',
                x: point.x, y: point.y,
                frame_path: getFramePath()
            });
        }, true);

        var dragSource = null;
        document.addEventListener('dragstart', function(e) {
            if (!recorderActive()) return;
            var target = e.target;
            if (!target || !target.tagName) return;
            var locator = getLocator(target, window.__recorderBy);
            if (!canRecord(locator)) return;
            var point = eventPoint(e);
            dragSource = {
                locator: locator || '',
                by: window.__recorderBy,
                x: point.x,
                y: point.y,
                frame_path: getFramePath()
            };
            postNative('recorderHandler', {
                type: 'dragstart', by: window.__recorderBy,
                selector: locator || '',
                x: point.x, y: point.y,
                frame_path: getFramePath()
            });
        }, true);

        document.addEventListener('drop', function(e) {
            if (!recorderActive()) return;
            e.preventDefault();
            var target = e.target;
            if (!target || !target.tagName) return;
            var locator = getLocator(target, window.__recorderBy);
            if (!canRecord(locator)) return;
            var point = eventPoint(e);
            var dragPayload = {
                type: 'drop', by: window.__recorderBy,
                selector: locator || '',
                x: point.x, y: point.y,
                frame_path: getFramePath()
            };
            if (dragSource) {
                dragPayload.drag_source = {
                    selector: dragSource.locator,
                    by: dragSource.by,
                    x: dragSource.x,
                    y: dragSource.y,
                    frame_path: dragSource.frame_path
                };
            }
            postNative('recorderHandler', dragPayload);
            dragSource = null;
        }, true);

        var modifierKeys = ['Shift', 'Control', 'Alt', 'Meta', 'CapsLock',
                            'AltGraph', 'OS', 'Super'];
        var specialKeyNames = {
            'Enter': 'ENTER', 'Tab': 'TAB', 'Escape': 'ESCAPE',
            'ArrowUp': 'ARROW_UP', 'ArrowDown': 'ARROW_DOWN',
            'ArrowLeft': 'ARROW_LEFT', 'ArrowRight': 'ARROW_RIGHT',
            'Backspace': 'BACKSPACE', 'Delete': 'DELETE', 'Insert': 'INSERT',
            'Home': 'HOME', 'End': 'END', 'PageUp': 'PAGE_UP',
            'PageDown': 'PAGE_DOWN'
        };
        function recorderKeyName(e) {
            if (!e.key || modifierKeys.indexOf(e.key) !== -1) return null;
            var named = specialKeyNames[e.key];
            if (named) return named;
            if (/^F([1-9]|1[0-2])$/.test(e.key)) return e.key;
            return null;
        }

        function printableKey(e) {
            if (!e.key || e.ctrlKey || e.metaKey || e.altKey) return '';
            if (e.key === 'Spacebar') return ' ';
            return e.key.length === 1 ? e.key : '';
        }

        document.addEventListener('keydown', function(e) {
            if (!recorderActive()) return;
            if (window.__isoxyaCoordinates) {
                // Composition keys belong to the IME, not the page; the
                // committed text arrives on compositionend.
                if (e.isComposing) return;
                var typed = printableKey(e);
                if (typed) {
                    appendKeyText(typed);
                    return;
                }
            }
            var keyName = recorderKeyName(e);
            if (!keyName) return;
            if (!window.__isoxyaCoordinates &&
                ['ENTER', 'TAB', 'ESCAPE'].indexOf(keyName) === -1) {
                return;
            }
            flushPending();
            var locator = getLocator(e.target, window.__recorderBy);
            if (!canRecord(locator)) return;
            postNative('recorderHandler', {
                type: 'keypress', by: window.__recorderBy,
                selector: locator || '',
                key: keyName, coordinates: !!window.__isoxyaCoordinates,
                frame_path: getFramePath()
            });
        }, true);

        window.addEventListener('scroll', function() {
            if (!recorderActive()) return;
            clearTimeout(scrollTimer);
            scrollTimer = setTimeout(function() {
                if (!recorderActive()) return;
                flushPending();
                var dx = Math.round(window.scrollX - lastX);
                var dy = Math.round(window.scrollY - lastY);
                lastX = window.scrollX;
                lastY = window.scrollY;
                if (dx || dy) {
                    postNative('recorderHandler', {
                        type: 'scroll', dx: dx, dy: dy, frame_path: getFramePath()
                    });
                }
            }, 250);
        }, true);
    }

    if (!window.__isoxyaCoordinatePickerInjected) {
        window.__isoxyaCoordinatePickerInjected = true;

        function ensureCoordinatePickerStyle() {
            if (document.getElementById('__isoxya_coordinate_picker_style')) {
                return;
            }
            var parent = document.head || document.documentElement;
            if (!parent) {
                document.addEventListener(
                    'DOMContentLoaded', ensureCoordinatePickerStyle,
                    { once: true });
                return;
            }
            var style = document.createElement('style');
            style.id = '__isoxya_coordinate_picker_style';
            // Use the operating system's standard crosshair pointer.  The
            // axes and coordinate strip are native GTK widgets over the page.
            style.textContent =
                'html.isoxya-coordinate-picking, ' +
                'html.isoxya-coordinate-picking * {' +
                    'cursor: crosshair !important;' +
                '}';
            parent.appendChild(style);
        }

        function setCoordinatePickerAxis(axis) {
            var chosen = String(axis || window.__coordinatePickerAxis || 'X')
                .toUpperCase();
            if (chosen !== 'Y') chosen = 'X';
            window.__coordinatePickerAxis = chosen;
            try {
                window.__isoxyaMode.coordinate_picker_axis = chosen;
            } catch (e) {}
            return chosen;
        }

        function setCoordinatePickerActive(active, axis) {
            ensureCoordinatePickerStyle();
            setCoordinatePickerAxis(axis);
            try {
                document.documentElement.classList.toggle(
                    'isoxya-coordinate-picking', !!active);
            } catch (e) {}
        }
        window.__isoxyaCoordinatePickerSetActive = setCoordinatePickerActive;

        var coordinatePickerMoveQueued = false;
        var coordinatePickerLastPoint = null;

        function reportCoordinatePickerMove() {
            coordinatePickerMoveQueued = false;
            if (!window.__coordinatePickerEnabled ||
                !coordinatePickerLastPoint) return;
            var point = coordinatePickerLastPoint;
            coordinatePickerLastPoint = null;
            var axis = String(window.__coordinatePickerAxis || 'X')
                .toUpperCase();
            if (axis !== 'Y') axis = 'X';
            postNative('coordinateHandler', {
                type: 'move',
                axis: axis,
                x: point.x,
                y: point.y,
                viewport_width: window.innerWidth || 0,
                viewport_height: window.innerHeight || 0,
                frame_path: getFramePath()
            });
        }

        document.addEventListener('mousemove', function(e) {
            if (!window.__coordinatePickerEnabled) return;
            coordinatePickerLastPoint = {
                x: Math.round(Number(e.clientX) || 0),
                y: Math.round(Number(e.clientY) || 0)
            };
            if (coordinatePickerMoveQueued) return;
            coordinatePickerMoveQueued = true;
            if (window.requestAnimationFrame) {
                window.requestAnimationFrame(reportCoordinatePickerMove);
            } else {
                setTimeout(reportCoordinatePickerMove, 16);
            }
        }, true);

        document.addEventListener('keydown', function(e) {
            if (!window.__coordinatePickerEnabled) return;
            if (e.isComposing || e.ctrlKey || e.metaKey || e.altKey) return;
            var key = String(e.key || '').toLowerCase();
            var axis = key === 'x' ? 'X' : key === 'y' ? 'Y' : '';
            if (!axis) {
                if (e.code === 'KeyX') axis = 'X';
                else if (e.code === 'KeyY') axis = 'Y';
            }
            if (!axis) return;
            e.preventDefault();
            e.stopPropagation();
            setCoordinatePickerAxis(axis);
            postNative('coordinateHandler', {type: 'axis', axis: axis});
        }, true);

        document.addEventListener('mousedown', function(e) {
            if (!window.__coordinatePickerEnabled) return;
            e.preventDefault();
            e.stopPropagation();
        }, true);

        document.addEventListener('click', function(e) {
            if (!window.__coordinatePickerEnabled) return;
            e.preventDefault();
            e.stopPropagation();
            var axis = String(window.__coordinatePickerAxis || 'X')
                .toUpperCase();
            if (axis !== 'Y') axis = 'X';
            var x = Math.round(Number(e.clientX) || 0);
            var y = Math.round(Number(e.clientY) || 0);
            window.__coordinatePickerEnabled = false;
            try { setCoordinatePickerActive(false, axis); } catch (err) {}
            postNative('coordinateHandler', {
                axis: axis,
                value: axis === 'Y' ? y : x,
                x: x,
                y: y,
                frame_path: getFramePath()
            });
        }, true);
    }

    if (!window.__isoxyaEyedropperInjected) {
        window.__isoxyaEyedropperInjected = true;

        function ensureStyle() {
            if (document.getElementById('__isoxya_style')) return;
            var parent = document.head || document.documentElement;
            if (!parent) {
                // Capture can be armed at COMMITTED, before the parser has
                // created <head>.  Retry once the document is ready.
                document.addEventListener(
                    'DOMContentLoaded', ensureStyle, { once: true });
                return;
            }
            var style = document.createElement('style');
            style.id = '__isoxya_style';
            style.textContent = '.' + highlightClass + ' {' +
                'outline: 3px solid #3584e4 !important;' +
                'background-color: rgba(53, 132, 228, 0.2) !important;' +
                'cursor: crosshair !important;' +
                '}';
            parent.appendChild(style);
        }
        window.__isoxyaEnsureEyedropperStyle = ensureStyle;
        try { ensureStyle(); } catch (e) {}

        document.addEventListener('mouseover', function(e) {
            if (!window.__eyedropperEnabled && !window.__hideElementEnabled) {
                return;
            }
            e.stopPropagation();
            clearHighlight();
            window.__isoxyaLastHovered = e.target;
            try { e.target.classList.add(highlightClass); } catch (err) {}
        }, true);

        document.addEventListener('mouseout', function(e) {
            if (!window.__eyedropperEnabled && !window.__hideElementEnabled) {
                return;
            }
            e.stopPropagation();
            if (e.target) {
                try { e.target.classList.remove(highlightClass); } catch (err) {}
            }
        }, true);

        document.addEventListener('click', function(e) {
            if (!window.__eyedropperEnabled) return;
            e.preventDefault();
            e.stopPropagation();
            var element = e.target;
            try { element.classList.remove(highlightClass); } catch (err) {}
            var method = window.__eyedropperBy || DEFAULT_METHOD;
            var locator = getLocator(element, method);
            window.__eyedropperEnabled = false;
            if (locator) {
                postNative('xpathHandler', {
                    locator: locator, by: method, frame_path: getFramePath()
                });
            }
        }, true);
    }

    if (!window.__isoxyaHideElementInjected) {
        window.__isoxyaHideElementInjected = true;

        var hiddenElements = [];
        var hiddenElementSequence = 0;

        function hiddenElementIsConnected(element) {
            try {
                if (typeof element.isConnected === 'boolean') {
                    return element.isConnected;
                }
                return !!(document.documentElement &&
                    document.documentElement.contains(element));
            } catch (e) {
                return false;
            }
        }

        function nextHiddenElementId() {
            hiddenElementSequence += 1;
            return 'isoxya-hidden-' + Date.now().toString(36) + '-' +
                hiddenElementSequence.toString(36) + '-' +
                Math.random().toString(36).slice(2, 8);
        }

        function hiddenElementLabel(element) {
            try {
                var label = String(
                    element.tagName || 'element').toLowerCase();
                var elementId = element.getAttribute
                    ? element.getAttribute('id') : '';
                if (elementId) {
                    label += '#' + String(elementId).slice(0, 32);
                }
                var classes = String(
                    (element.getAttribute &&
                     element.getAttribute('class')) || '')
                    .replace(/isoxya-highlight/g, '')
                    .trim().split(/\s+/);
                if (classes.length && classes[0]) {
                    label += '.' + classes.slice(0, 2).join('.');
                }
                var text = String(element.textContent || '')
                    .replace(/\s+/g, ' ').trim();
                if (text) {
                    label += ' — ' + text.slice(0, 48) +
                        (text.length > 48 ? '…' : '');
                }
                return label.slice(0, 120);
            } catch (e) {
                return String(
                    element.tagName || 'element').toLowerCase();
            }
        }

        function pruneHiddenElements() {
            for (var i = hiddenElements.length - 1; i >= 0; i--) {
                if (!hiddenElementIsConnected(hiddenElements[i].element)) {
                    hiddenElements.splice(i, 1);
                }
            }
        }

        function localHiddenEntries() {
            pruneHiddenElements();
            var framePath = getFramePath();
            var entries = [];
            for (var i = 0; i < hiddenElements.length; i++) {
                entries.push({
                    id: hiddenElements[i].id,
                    label: hiddenElements[i].label,
                    frame_path: framePath
                });
            }
            return entries;
        }

        function restoreLocalHidden(id) {
            id = String(id === undefined || id === null ? '' : id);
            for (var i = 0; i < hiddenElements.length; i++) {
                if (hiddenElements[i].id !== id) continue;
                var record = hiddenElements.splice(i, 1)[0];
                try {
                    if (record.usedStyleProperty && record.element &&
                        record.element.style) {
                        if (record.previousDisplay) {
                            record.element.style.setProperty(
                                'display', record.previousDisplay,
                                record.previousPriority || '');
                        } else {
                            record.element.style.removeProperty('display');
                        }
                    } else if (record.element &&
                               record.element.setAttribute) {
                        if (record.previousStyle === null) {
                            if (record.element.removeAttribute) {
                                record.element.removeAttribute('style');
                            }
                        } else {
                            record.element.setAttribute(
                                'style', record.previousStyle);
                        }
                    }
                } catch (err) {}
                return true;
            }
            return false;
        }

        function broadcastHiddenToChildren(payload) {
            try {
                for (var i = 0; i < window.frames.length; i++) {
                    try { window.frames[i].postMessage(payload, '*'); }
                    catch (e) {}
                }
            } catch (e) {}
        }

        function restoreHiddenEverywhere(id) {
            id = String(id === undefined || id === null ? '' : id);
            restoreLocalHidden(id);
            broadcastHiddenToChildren({__isoxyaHiddenRestore: id});
        }
        window.__isoxyaRestoreHidden = restoreHiddenEverywhere;

        function collectHiddenSubtree(requestId, done) {
            var own = localHiddenEntries();
            var children = [];
            try {
                for (var i = 0; i < window.frames.length; i++) {
                    children.push({slot: String(i), frame: window.frames[i]});
                }
            } catch (e) {}
            if (!children.length) {
                done(own);
                return;
            }
            var pending = children.length;
            var collected = {};
            var finished = false;
            var timer = null;
            function finish() {
                if (finished) return;
                finished = true;
                if (timer !== null) {
                    try { clearTimeout(timer); } catch (e) {}
                }
                try {
                    window.removeEventListener('message', onReply);
                } catch (e) {}
                var entries = own.slice();
                for (var j = 0; j < children.length; j++) {
                    var slot = children[j].slot;
                    if (Object.prototype.hasOwnProperty.call(
                            collected, slot)) {
                        entries = entries.concat(collected[slot]);
                    }
                }
                done(entries);
            }
            function onReply(event) {
                var data = event.data;
                if (!data || typeof data !== 'object' ||
                    data.__isoxyaHiddenListReply !== requestId) return;
                var slot = String(data.slot);
                if (Object.prototype.hasOwnProperty.call(collected, slot)) {
                    return;
                }
                var known = false;
                for (var k = 0; k < children.length; k++) {
                    if (children[k].slot === slot) {
                        known = true;
                        break;
                    }
                }
                if (!known) return;
                collected[slot] = Array.isArray(data.entries)
                    ? data.entries : [];
                pending -= 1;
                if (pending <= 0) finish();
            }
            window.addEventListener('message', onReply);
            // A blocked frame must not keep the dropdown waiting forever.
            try { timer = setTimeout(finish, 120); } catch (e) {}
            for (var c = 0; c < children.length; c++) {
                (function(child) {
                    try {
                        child.frame.postMessage({
                            __isoxyaHiddenListRequest: requestId,
                            slot: child.slot
                        }, '*');
                    } catch (e) {
                        pending -= 1;
                        if (pending <= 0) finish();
                    }
                })(children[c]);
            }
        }

        window.__isoxyaCollectHidden = function(requestId) {
            requestId = String(requestId === undefined || requestId === null
                ? '' : requestId);
            collectHiddenSubtree(requestId, function(entries) {
                postNative('hideHandler', {
                    type: 'hidden-list',
                    request_id: requestId,
                    entries: entries
                });
            });
        };

        window.__isoxyaHandleHiddenListRequest = function(requestId, slot) {
            requestId = String(requestId === undefined || requestId === null
                ? '' : requestId);
            slot = String(slot === undefined || slot === null ? '' : slot);
            collectHiddenSubtree(requestId, function(entries) {
                try {
                    if (window.parent && window.parent !== window) {
                        window.parent.postMessage({
                            __isoxyaHiddenListReply: requestId,
                            slot: slot,
                            entries: entries
                        }, '*');
                    }
                } catch (e) {}
            });
        };

        function ensureHideElementStyle() {
            if (document.getElementById('__isoxya_hide_style')) return;
            var parent = document.head || document.documentElement;
            if (!parent) {
                document.addEventListener(
                    'DOMContentLoaded', ensureHideElementStyle, { once: true });
                return;
            }
            var style = document.createElement('style');
            style.id = '__isoxya_hide_style';
            style.textContent =
                'html.isoxya-hiding-element, ' +
                'html.isoxya-hiding-element * {' +
                    'cursor: crosshair !important;' +
                '}';
            parent.appendChild(style);
        }
        window.__isoxyaEnsureHideElementStyle = ensureHideElementStyle;
        try { ensureHideElementStyle(); } catch (e) {}

        function setHideElementActive(active) {
            ensureHideElementStyle();
            try {
                document.documentElement.classList.toggle(
                    'isoxya-hiding-element', !!active);
            } catch (e) {}
            if (!active) clearHighlight();
        }
        window.__isoxyaHideElementSetActive = setHideElementActive;

        document.addEventListener('click', function(e) {
            if (!window.__hideElementEnabled) return;
            e.preventDefault();
            e.stopPropagation();
            if (e.stopImmediatePropagation) e.stopImmediatePropagation();
            var element = e.target;
            if (!element || element.nodeType !== 1 ||
                element === document.documentElement ||
                element === document.body) {
                return;
            }
            clearHighlight();
            var record = {
                id: nextHiddenElementId(),
                element: element,
                label: '',
                previousStyle: null,
                previousDisplay: '',
                previousPriority: '',
                usedStyleProperty: false
            };
            try {
                if (element.getAttribute) {
                    record.previousStyle =
                        element.getAttribute('style');
                }
                if (element.style &&
                    typeof element.style.setProperty === 'function' &&
                    typeof element.style.getPropertyValue === 'function') {
                    record.previousDisplay =
                        element.style.getPropertyValue('display') || '';
                    record.previousPriority =
                        typeof element.style.getPropertyPriority ===
                            'function'
                        ? (element.style.getPropertyPriority('display') || '')
                        : '';
                    element.style.setProperty(
                        'display', 'none', 'important');
                    record.usedStyleProperty = true;
                }
            } catch (err) {}
            if (!record.usedStyleProperty) {
                try {
                    element.setAttribute(
                        'style',
                        (record.previousStyle || '') +
                        '; display: none !important;');
                } catch (e2) {}
            }
            record.label = hiddenElementLabel(element);
            hiddenElements.push(record);
            postNative('hideHandler', {
                type: 'hidden',
                id: record.id,
                tag: String(element.tagName || '').toLowerCase(),
                label: record.label,
                frame_path: getFramePath()
            });
        }, true);
    }

    window.addEventListener('message', function(event) {
        var data = event.data;
        if (!data || typeof data !== 'object') return;
        if (data.__isoxyaMode) {
            if (event.source !== window.parent && event.source !== window.top) return;
            applyMode(data.__isoxyaMode);
            return;
        }
        if (data.__isoxyaReady) {
            applyMode(currentMode);
            return;
        }
        if (data.__isoxyaHiddenListRequest !== undefined) {
            if (window.parent !== window &&
                event.source === window.parent &&
                window.__isoxyaHandleHiddenListRequest) {
                window.__isoxyaHandleHiddenListRequest(
                    data.__isoxyaHiddenListRequest, data.slot);
            }
            return;
        }
        if (data.__isoxyaHiddenRestore !== undefined) {
            if (window.parent !== window &&
                event.source === window.parent &&
                window.__isoxyaRestoreHidden) {
                window.__isoxyaRestoreHidden(data.__isoxyaHiddenRestore);
            }
            return;
        }
        if (data.__isoxyaNative) {
            var native = data.__isoxyaNative;
            if (native && native.handler) postNative(native.handler, native.payload);
        }
    }, false);

    if (window.parent && window.parent !== window) {
        try { window.parent.postMessage({__isoxyaReady: true}, '*'); } catch (e) {}
    }
})();
