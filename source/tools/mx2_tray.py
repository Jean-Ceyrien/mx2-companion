"""Native controls for reopening a hidden Companion window or quitting it."""
import logging
import sys
import threading

OVERLAY_LABEL = 'Show or hide the pads overlay'


def toggle_overlay(api):
    threading.Thread(target=api.toggle_overlay, daemon=True).start()  # Off the thread that draws the windows.


def install(window, api):
    if not window.events.shown.wait(10):
        return

    def setup():
        try:
            if sys.platform == 'darwin':
                api._register_tray(mac_tray(window, api, dispatch))
            elif sys.platform == 'win32':
                api._register_tray(windows_tray(window, api, dispatch))
        except Exception:
            logging.getLogger(__name__).exception('Could not create the Companion status icon')

    if sys.platform == 'darwin':
        from PyObjCTools.AppHelper import callAfter as dispatch
    elif sys.platform == 'win32':
        from System import Action

        def dispatch(callback):
            window.native.BeginInvoke(Action(callback))
    else:
        return
    dispatch(setup)


def mac_tray(window, api, dispatch):
    import AppKit
    import objc

    app = AppKit.NSApplication.sharedApplication()
    original_app_delegate = app.delegate()
    original_window_delegate = window.native.delegate()
    status_bar = AppKit.NSStatusBar.systemStatusBar()
    item = status_bar.statusItemWithLength_(AppKit.NSVariableStatusItemLength)
    item.setVisible_(False)
    try:
        button = item.button()
        image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(
            'dot.radiowaves.left.and.right', 'MX2 Companion')
        if image is None:
            button.setTitle_('MX2')
        else:
            image.setTemplate_(True)
            button.setImage_(image)
        button.setToolTip_('MX2 Companion')
        button.setAccessibilityLabel_('MX2 Companion')

        class MX2BackgroundWindowDelegate(type(original_window_delegate)):
            def windowShouldClose_(self, sender):
                if api._should_hide_window():
                    window.hide()
                    return False
                return objc.super(MX2BackgroundWindowDelegate, self).windowShouldClose_(sender)

            def showCompanion_(self, sender):
                window.show()

            def togglePadsOverlay_(self, sender):
                toggle_overlay(api)

            def quitCompanion_(self, sender):
                api.quit_app()

        class MX2BackgroundAppDelegate(type(original_app_delegate)):
            def applicationShouldTerminate_(self, sender):
                api.quit_app()
                return AppKit.NSTerminateCancel

            def applicationShouldHandleReopen_hasVisibleWindows_(self, sender, visible):
                window.show()  # The floating Controls window counts as visible: still bring the main one back.
                return True

        delegate = MX2BackgroundWindowDelegate.alloc().init()
        app_delegate = MX2BackgroundAppDelegate.alloc().init()
        menu = AppKit.NSMenu.alloc().initWithTitle_('MX2 Companion')
        for label, action in (('Open MX2 Companion', 'showCompanion:'),
                              (OVERLAY_LABEL, 'togglePadsOverlay:'),
                              ('Stop connection and quit', 'quitCompanion:')):
            entry = menu.addItemWithTitle_action_keyEquivalent_(label, action, '')
            entry.setTarget_(delegate)
        item.setMenu_(menu)
        window.native.setDelegate_(delegate)
        app.setDelegate_(app_delegate)
    except Exception:
        status_bar.removeStatusItem_(item)
        raise

    def set_visible(visible):
        dispatch(lambda: item.setVisible_(visible))

    def dispose():
        # Menu targets and the window delegate are weak Cocoa references.
        window.native.setDelegate_(original_window_delegate)
        app.setDelegate_(original_app_delegate)
        status_bar.removeStatusItem_(item)

    def reclaim():
        # pywebview makes each new window's delegate the app delegate; take ours back so a Dock click
        # still shows Companion and Quit still stops the connection cleanly.
        dispatch(lambda: app.setDelegate_(app_delegate))

    return Tray(set_visible, dispose, (delegate, app_delegate), reclaim)


def windows_tray(window, api, dispatch):
    from System.Drawing import Icon
    from System.Windows.Forms import CloseReason, FormWindowState, MouseButtons, NotifyIcon

    form = window.native
    icon = Icon.ExtractAssociatedIcon(sys.executable)
    tray = NotifyIcon()

    def show(*_):
        window.show()
        if form.WindowState == FormWindowState.Minimized:
            form.WindowState = FormWindowState.Normal
        form.Activate()

    menu = TrayMenu('MX2 Companion', [('Open MX2 Companion', show),
                                      (OVERLAY_LABEL, lambda: toggle_overlay(api)), None,
                                      ('Stop connection and quit', lambda: api.quit_app())])

    def clicked(sender, event):
        if event.Button == MouseButtons.Right:
            menu.popup()

    def closing(sender, event):
        if not event.Cancel and event.CloseReason == CloseReason.UserClosing and api._should_hide_window():
            event.Cancel = True
            form.Hide()

    def dispose(sender=None, event=None):
        tray.Visible = False
        tray.Dispose()
        menu.dispose()
        icon.Dispose()

    try:
        tray.Icon = icon
        tray.Text = 'MX2 Companion'
        tray.MouseUp += clicked
        tray.DoubleClick += show
        form.FormClosing += closing
        form.FormClosed += dispose
    except Exception:
        dispose()
        raise

    def set_visible(visible):
        dispatch(lambda: setattr(tray, 'Visible', visible) if not form.IsDisposed else None)

    return Tray(set_visible)


class TrayMenu:
    """Windows 11-style tray menu: a grey title, roomy rows, full-width separators and rounded corners.
    Drawn by hand because a Win32 menu keeps its tight classic metrics."""
    ROW, SEPARATOR, PAD, INSET, MIN_WIDTH = 36, 9, 4, 16, 232  # Logical pixels.

    def __init__(self, title, items):
        import clr
        import ctypes
        from System.Drawing import Font, Size
        from System.Reflection import BindingFlags
        from System.Windows.Forms import Control, Form, FormBorderStyle, FormStartPosition, Keys, TextRenderer

        self.title, self.items, self.hover = title, items, None
        self.scale = ctypes.windll.user32.GetDpiForSystem() / 96  # ponytail: system DPI; per-monitor if needed.
        self.font = Font('Segoe UI Variable Text', 10.5)
        if self.font.Name != 'Segoe UI Variable Text':  # Windows 10 has no Variable font.
            self.font = Font('Segoe UI', 10.5)
        form = self.form = Form()
        form.FormBorderStyle = getattr(FormBorderStyle, 'None')  # 'None' is a Python keyword.
        form.ShowInTaskbar = False
        form.TopMost = True
        form.StartPosition = FormStartPosition.Manual
        form.KeyPreview = True
        clr.GetClrType(Control).GetProperty('DoubleBuffered', BindingFlags.Instance | BindingFlags.NonPublic) \
            .SetValue(form, True)  # No flicker on hover.
        texts = [title] + [item[0] for item in items if item]
        width = max(TextRenderer.MeasureText(text, self.font).Width for text in texts) + self.px(self.INSET * 2 + 24)
        self.rows = []  # (top, height, index into items or None for title/separator)
        y = self.px(self.PAD)
        for index, item in enumerate([None] + [None] + items):
            if index == 0:
                self.rows.append((y, self.px(self.ROW), 'title')); y += self.px(self.ROW)
            elif index == 1 or item is None:
                self.rows.append((y, self.px(self.SEPARATOR), 'separator')); y += self.px(self.SEPARATOR)
            else:
                self.rows.append((y, self.px(self.ROW), index - 2)); y += self.px(self.ROW)
        form.ClientSize = Size(max(width, self.px(self.MIN_WIDTH)), y + self.px(self.PAD))
        form.Paint += self.paint
        form.MouseMove += lambda sender, event: self.set_hover(self.row_at(event.Y))
        form.MouseLeave += lambda sender, event: self.set_hover(None)
        form.MouseUp += lambda sender, event: self.choose(self.row_at(event.Y))
        form.Deactivate += lambda sender, event: form.Hide()
        form.KeyDown += self.key
        self.keys = Keys
        # Windows 11 rounds the corners and adds its border and shadow (DWMWA_WINDOW_CORNER_PREFERENCE = round).
        ctypes.windll.dwmapi.DwmSetWindowAttribute(form.Handle.ToInt64(), 33, ctypes.byref(ctypes.c_int(2)), 4)

    def px(self, value):
        return round(value * self.scale)

    def dark(self):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                return winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] == 0
        except OSError:
            return False

    def popup(self):
        import ctypes
        from System.Drawing import Color, Point
        from System.Windows.Forms import Cursor, Screen
        self.colors = ({'back': Color.FromArgb(44, 44, 44), 'text': Color.FromArgb(255, 255, 255),
                        'title': Color.FromArgb(157, 157, 157), 'line': Color.FromArgb(61, 61, 61),
                        'hover': Color.FromArgb(56, 56, 56)} if self.dark() else
                       {'back': Color.FromArgb(249, 249, 249), 'text': Color.FromArgb(26, 26, 26),
                        'title': Color.FromArgb(112, 112, 112), 'line': Color.FromArgb(229, 229, 229),
                        'hover': Color.FromArgb(234, 234, 234)})
        self.form.BackColor = self.colors['back']
        self.hover = None
        cursor, area = Cursor.Position, Screen.FromPoint(Cursor.Position).WorkingArea
        size = self.form.Size
        # Like a tray menu: above and to the left of the pointer, kept on screen.
        x = min(max(cursor.X - size.Width, area.Left), area.Right - size.Width)
        y = cursor.Y - size.Height if cursor.Y - size.Height >= area.Top else cursor.Y
        self.form.Location = Point(x, min(y, area.Bottom - size.Height))
        self.form.Show()
        ctypes.windll.user32.SetForegroundWindow(self.form.Handle.ToInt64())  # So clicking elsewhere closes it.
        self.form.Activate()

    def row_at(self, y):
        for top, height, kind in self.rows:
            if top <= y < top + height and isinstance(kind, int):
                return kind
        return None

    def set_hover(self, index):
        if index != self.hover:
            self.hover = index
            self.form.Invalidate()

    def choose(self, index):
        if index is not None:
            self.form.Hide()
            self.items[index][1]()

    def key(self, sender, event):
        choices = [i for i, item in enumerate(self.items) if item]
        if event.KeyCode == self.keys.Escape:
            self.form.Hide()
        elif event.KeyCode in (self.keys.Down, self.keys.Up):
            step = 1 if event.KeyCode == self.keys.Down else -1
            position = choices.index(self.hover) + step if self.hover in choices else (0 if step > 0 else -1)
            self.set_hover(choices[position % len(choices)])
        elif event.KeyCode == self.keys.Enter:
            self.choose(self.hover)

    def paint(self, sender, event):
        from System.Drawing import Rectangle, SolidBrush, Pen
        from System.Drawing.Drawing2D import GraphicsPath, SmoothingMode
        from System.Windows.Forms import TextFormatFlags, TextRenderer
        g, width, inset = event.Graphics, self.form.ClientSize.Width, self.px(self.INSET)
        flags = TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.NoPrefix
        for top, height, kind in self.rows:
            if kind == 'separator':
                with Pen(self.colors['line'], max(1, self.px(1))) as pen:
                    g.DrawLine(pen, 0, top + height // 2, width, top + height // 2)
                continue
            if kind == self.hover:
                g.SmoothingMode = SmoothingMode.AntiAlias
                left, radius = self.px(self.PAD), self.px(4) * 2
                path = GraphicsPath()
                box = Rectangle(left, top, width - left * 2, height)
                path.AddArc(box.Left, box.Top, radius, radius, 180, 90)
                path.AddArc(box.Right - radius, box.Top, radius, radius, 270, 90)
                path.AddArc(box.Right - radius, box.Bottom - radius, radius, radius, 0, 90)
                path.AddArc(box.Left, box.Bottom - radius, radius, radius, 90, 90)
                path.CloseFigure()
                with SolidBrush(self.colors['hover']) as brush:
                    g.FillPath(brush, path)
                path.Dispose()
            text = self.title if kind == 'title' else self.items[kind][0]
            color = self.colors['title'] if kind == 'title' else self.colors['text']
            TextRenderer.DrawText(g, text, self.font, Rectangle(inset, top, width - inset * 2, height), color, flags)

    def dispose(self):
        self.form.Dispose()
        self.font.Dispose()


class Tray:
    def __init__(self, set_visible, dispose=None, delegate=None, reclaim=None):
        self.set_visible = set_visible
        self.dispose = dispose
        self.delegate = delegate
        self.reclaim = reclaim or (lambda: None)

    def close(self):
        if self.dispose:
            self.dispose()
