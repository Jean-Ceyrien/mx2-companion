"""Pads overlay: a small window above djay that shows both decks' pads as they light on the MX2, and plays them.

The app (DesktopAPI) owns the window and writes clicks to a request file; the bridge plays them through its Router,
so a click does what the same pad does on the controller. No djay mapping change and no direct device operation.
"""
import json
import os
import sys
import time

FILENAME = 'overlay.json'
REQUEST = 'overlay-press.request'
HTML = 'distribution/ui/overlay.html'
DECKS = ('both', 'left', 'right')
DEFAULTS = {'opacity': 100, 'decks': 'both', 'compact': False, 'auto_open': False}
SIZES = {'small': (420, 190), 'medium': (640, 270), 'large': (960, 400)}
MIN_SIZE = (280, 130)
SHIFT = 12
CONTROLS = frozenset([SHIFT, *range(16, 28)])  # Deck notes a click may play: SHIFT, the mode buttons and the pads.
HISTORY = 32  # Clicks kept in the file, so one read late never loses a press or its release.
HOLD_SECONDS = 1.5  # A held click must be renewed: if the window dies, the bridge lets go of the pad.


def valid(name, value):
    if name == 'opacity':
        return type(value) is int and 25 <= value <= 100
    if name == 'decks':
        return isinstance(value, str) and value in DECKS
    return name in DEFAULTS and type(value) is bool


def load(path):
    try:
        stored = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        stored = {}
    if not isinstance(stored, dict):
        stored = {}
    return {name: stored[name] if valid(name, stored.get(name)) else default for name, default in DEFAULTS.items()}


def save(path, name, value):
    if not valid(name, value):
        raise ValueError('Unknown overlay setting.')
    return _write(path, dict(load(path), **{name: value}))


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value))
    temporary.replace(path)
    return value


class PressWriter:
    """App side: the overlay's clicks, for the bridge process `pid`."""

    def __init__(self, path):
        self.path = path
        self.pid = None
        self.count = time.time_ns()  # Above any number the bridge has seen, even from a window closed since.
        self.events = []
        self.held = set()
        self.unwritten = False

    def press(self, pid, deck, number, down):
        if pid != self.pid:  # A new bridge has nothing held.
            self.pid, self.count, self.events, self.held = pid, time.time_ns(), [], set()
        key = (deck, number)
        if down == (key in self.held):
            return
        (self.held.add if down else self.held.discard)(key)
        self.count += 1
        self.events = [*self.events, [self.count, deck, number, down]][-HISTORY:]
        self.write()

    def write(self):
        self.unwritten = True  # Until it is: Windows refuses while the bridge reads the file, and renew() tries again.
        _write(self.path, {'pid': self.pid, 'time': time.time(), 'events': self.events})
        self.unwritten = False

    def renew(self):
        if self.held or self.unwritten:
            self.write()

    def release_all(self):
        for deck, number in sorted(self.held, reverse=True):  # Pads before SHIFT.
            self.press(self.pid, deck, number, False)


class PressReader:
    """Bridge side: plays new clicks through the Router, and lets go when the overlay stops renewing them."""

    def __init__(self, path):
        self.path = path
        self.stamp = None
        self.last = 0
        self.held = set()
        self.deadline = 0.0
        self.events = []

    @property
    def interval(self):
        """Seconds until the next look: quick while the overlay is in use, or a click would feel late."""
        return 0.01 if self.stamp is not None else 0.1

    def read(self, now):
        """True when play() has something to do. Needs no lock: only this reader's own state changes."""
        try:
            stamp = self.path.stat().st_mtime_ns
        except OSError:
            self.stamp = None
            return bool(self.held)
        if stamp != self.stamp:
            try:
                request = json.loads(self.path.read_text())
            except (OSError, ValueError):
                return False  # Being replaced: the next look reads it.
            self.stamp = stamp
            if isinstance(request, dict) and request.get('pid') == os.getpid() and isinstance(request.get('events'), list):
                self.deadline = now + HOLD_SECONDS
                self.events = [event for event in request['events'] if self.valid(event) and event[0] > self.last]
        return bool(self.events) or bool(self.held and now > self.deadline)

    @staticmethod
    def valid(event):
        return (isinstance(event, list) and len(event) == 4 and all(type(value) is int for value in event[:3])
                and event[1] in (0, 1) and event[2] in CONTROLS and type(event[3]) is bool)

    def play(self, router, now):
        """The MIDI messages for djay. Call with the Router's lock held."""
        output = []
        for count, deck, number, down in self.events:
            self.last = count
            if down and not router.pad_game.active:
                if router.show_active:  # A click ends the idle light show and plays, as a pad does.
                    router.activity += 1
                    router.show_active = False
                self.held.add((deck, number))
                output += router.input(0x90 | deck, [number, 127])
            elif not down and (deck, number) in self.held:
                self.held.discard((deck, number))
                output += router.input(0x80 | deck, [number, 0])
        self.events = []
        if self.held and (now > self.deadline or self.stamp is None):
            for deck, number in sorted(self.held, reverse=True):
                output += router.input(0x80 | deck, [number, 0])
            self.held.clear()
        return output


def run_reader(reader, stopping, lock, router, send):
    """Bridge thread: clicks reach djay within about 10 ms of the overlay writing them."""
    while not stopping.wait(reader.interval):
        try:
            now = time.monotonic()
            if reader.read(now):
                with lock:
                    send(reader.play(router, now))
        except (OSError, ValueError):
            pass  # The transport is closing.


# The window. macOS: a panel that never takes the keyboard from djay and stays over its full screen.

def _mac_classes():
    import AppKit
    import objc
    from webview.platforms.cocoa import BrowserView
    if not hasattr(_mac_classes, 'made'):
        class MX2OverlayPanel(AppKit.NSPanel):
            def initWithContentRect_styleMask_backing_defer_(self, rect, mask, backing, defer):
                return objc.super(MX2OverlayPanel, self).initWithContentRect_styleMask_backing_defer_(
                    rect, mask | 1 << 7, backing, defer)  # NSWindowStyleMaskNonactivatingPanel

            def canBecomeKeyWindow(self):
                return False

            def makeKeyAndOrderFront_(self, sender):  # pywebview's first show, once the window is set up.
                self.setHidesOnDeactivate_(False)
                self.setCollectionBehavior_(1 << 0 | 1 << 8)  # Every Space, and beside a full screen app.
                self.setFrameAutosaveName_('MX2 Pads Overlay')  # Remembers its place and size.
                self.orderFrontRegardless()

        class MX2OverlayWebView(BrowserView.WebKitHost):
            def acceptsFirstMouse_(self, event):  # The first click plays the pad, although djay is in front.
                return True

        _mac_classes.made = MX2OverlayPanel, MX2OverlayWebView
    return _mac_classes.made


class _Once:
    """Stands in for one of pywebview's classes until it makes its next object."""

    def __init__(self, owner, name, replacement):
        self.owner, self.name, self.replacement = owner, name, replacement
        self.original = getattr(owner, name)
        setattr(owner, name, self)

    def alloc(self):
        setattr(self.owner, self.name, self.original)
        return self.replacement.alloc()


def create_window(api, page):
    import webview
    mac = sys.platform == 'darwin'
    width, height = SIZES['medium']
    if mac:
        from webview.platforms.cocoa import BrowserView
        panel, view = _mac_classes()
        _Once(BrowserView, 'WindowHost', panel)
        _Once(BrowserView, 'WebKitHost', view)
    return webview.create_window('MX2 Pads', str(page), js_api=api, width=width, height=height, min_size=MIN_SIZE,
                                 on_top=True, focus=False, background_color='#101317', text_select=False,
                                 frameless=mac, easy_drag=False)


def set_opacity(window, percent):
    if sys.platform == 'darwin':
        from PyObjCTools import AppHelper
        AppHelper.callAfter(window.native.setAlphaValue_, percent / 100)
    elif sys.platform == 'win32':
        from System import Action
        window.native.BeginInvoke(Action(lambda: setattr(window.native, 'Opacity', percent / 100)))


def set_fixed(window, fixed):
    """Locked: the window keeps its place and size. It still takes every click, so none reaches what is behind it."""
    if sys.platform == 'darwin':
        from PyObjCTools import AppHelper

        def apply():
            panel, resizable = window.native, 1 << 3  # NSWindowStyleMaskResizable
            frame, mask = panel.frame(), panel.styleMask()
            panel.setStyleMask_(mask & ~resizable if fixed else mask | resizable)
            panel.setFrame_display_(frame, True)
            panel.setMovable_(not fixed)
        AppHelper.callAfter(apply)
    elif sys.platform == 'win32':
        import ctypes
        from System import Action

        def apply():
            user32 = ctypes.windll.user32
            user32.GetSystemMenu.restype = ctypes.c_void_p
            handle = ctypes.c_void_p(window.native.Handle.ToInt64())
            menu = ctypes.c_void_p(user32.GetSystemMenu(handle, not fixed))  # True puts the window's own menu back.
            for command in (0xF000, 0xF010, 0xF020, 0xF030, 0xF060) if fixed else ():
                user32.DeleteMenu(menu, command, 0)  # SC_SIZE, MOVE, MINIMIZE, MAXIMIZE, CLOSE: the frame then ignores them.
            user32.DrawMenuBar(handle)
        window.native.BeginInvoke(Action(apply))
