"""Native controls for reopening a hidden Companion window or quitting it."""
import logging
import sys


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

            def quitCompanion_(self, sender):
                api.quit_app()

        class MX2BackgroundAppDelegate(type(original_app_delegate)):
            def applicationShouldTerminate_(self, sender):
                api.quit_app()
                return AppKit.NSTerminateCancel

            def applicationShouldHandleReopen_hasVisibleWindows_(self, sender, visible):
                if not visible:
                    window.show()
                return True

        delegate = MX2BackgroundWindowDelegate.alloc().init()
        app_delegate = MX2BackgroundAppDelegate.alloc().init()
        menu = AppKit.NSMenu.alloc().initWithTitle_('MX2 Companion')
        for label, action in (('Open MX2 Companion', 'showCompanion:'),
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

    return Tray(set_visible, dispose, (delegate, app_delegate))


def windows_tray(window, api, dispatch):
    from System.Drawing import Icon
    # ContextMenu (.NET Framework) is a real Win32 menu: system font, DPI, theme and placement.
    from System.Windows.Forms import CloseReason, ContextMenu, FormWindowState, MenuItem, NotifyIcon

    form = window.native
    icon = Icon.ExtractAssociatedIcon(sys.executable)
    tray = NotifyIcon()
    menu = ContextMenu()

    def show(sender, event):
        window.show()
        if form.WindowState == FormWindowState.Minimized:
            form.WindowState = FormWindowState.Normal
        form.Activate()

    def quit_app(sender, event):
        api.quit_app()

    def closing(sender, event):
        if not event.Cancel and event.CloseReason == CloseReason.UserClosing and api._should_hide_window():
            event.Cancel = True
            form.Hide()

    def dispose(sender=None, event=None):
        tray.Visible = False
        tray.Dispose()
        menu.Dispose()
        icon.Dispose()

    try:
        tray.Icon = icon
        tray.Text = 'MX2 Companion'
        tray.ContextMenu = menu
        open_item = MenuItem('Open MX2 Companion')
        open_item.DefaultItem = True  # Bold, like the double-click action it matches.
        open_item.Click += show
        quit_item = MenuItem('Stop connection and quit')
        quit_item.Click += quit_app
        menu.MenuItems.Add(open_item)
        menu.MenuItems.Add('-')
        menu.MenuItems.Add(quit_item)
        tray.DoubleClick += show
        form.FormClosing += closing
        form.FormClosed += dispose
    except Exception:
        dispose()
        raise

    def set_visible(visible):
        dispatch(lambda: setattr(tray, 'Visible', visible) if not form.IsDisposed else None)

    return Tray(set_visible)


class Tray:
    def __init__(self, set_visible, dispose=None, delegate=None):
        self.set_visible = set_visible
        self.dispose = dispose
        self.delegate = delegate

    def close(self):
        if self.dispose:
            self.dispose()
