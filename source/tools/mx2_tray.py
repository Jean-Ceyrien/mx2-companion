"""Native controls for reopening a hidden Companion window or quitting it."""
import ctypes
import logging
import sys

from mx2_desktop import resources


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
        title = MenuItem('MX2 Companion')
        title.Enabled = False  # A header, like Discord's or Teams' tray menus.
        menu.MenuItems.Add(title)
        menu.MenuItems.Add('-')
        open_item = MenuItem('Open MX2 Companion')
        open_item.DefaultItem = True  # Bold, like the double-click action it matches.
        open_item.Click += show
        quit_item = MenuItem('Stop connection and quit')
        quit_item.Click += quit_app
        menu.MenuItems.Add(open_item)
        menu.MenuItems.Add('-')
        menu.MenuItems.Add(quit_item)
        try:
            title_icon = menu_bitmap(resources() / 'distribution/ui/app-icon.png')
            # WinForms may rebuild the native items before each popup, so set the icon every time.
            menu.Popup += lambda sender, event: set_item_bitmap(menu.Handle, 0, title_icon)
        except Exception:
            logging.getLogger(__name__).exception('Could not add the icon to the tray menu')
        tray.DoubleClick += show
        form.FormClosing += closing
        form.FormClosed += dispose
    except Exception:
        dispose()
        raise

    def set_visible(visible):
        dispatch(lambda: setattr(tray, 'Visible', visible) if not form.IsDisposed else None)

    return Tray(set_visible)


def set_item_bitmap(hmenu, position, bitmap):
    from ctypes import wintypes

    class MENUITEMINFOW(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.UINT), ('fMask', wintypes.UINT), ('fType', wintypes.UINT),
                    ('fState', wintypes.UINT), ('wID', wintypes.UINT), ('hSubMenu', wintypes.HMENU),
                    ('hbmpChecked', wintypes.HBITMAP), ('hbmpUnchecked', wintypes.HBITMAP),
                    ('dwItemData', ctypes.c_size_t), ('dwTypeData', wintypes.LPWSTR), ('cch', wintypes.UINT),
                    ('hbmpItem', wintypes.HBITMAP)]

    info = MENUITEMINFOW(cbSize=ctypes.sizeof(MENUITEMINFOW), fMask=0x80, hbmpItem=bitmap)  # MIIM_BITMAP
    ctypes.windll.user32.SetMenuItemInfoW(wintypes.HMENU(hmenu.ToInt64()), position, True, ctypes.byref(info))


def menu_bitmap(path):
    """A menu item icon: a 32-bit premultiplied DIB, the format Windows menus draw with alpha."""
    from ctypes import wintypes
    from System.Drawing import Bitmap, Graphics, Rectangle
    from System.Drawing.Drawing2D import InterpolationMode
    from System.Drawing.Imaging import ImageLockMode, PixelFormat

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG), ('biHeight', wintypes.LONG),
                    ('biPlanes', wintypes.WORD), ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                    ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                    ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD), ('biClrImportant', wintypes.DWORD)]

    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
                                       ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
    size = user32.GetSystemMetrics(49)  # SM_CXSMICON, already scaled for the display.

    source = Bitmap(str(path))
    scaled = Bitmap(size, size, PixelFormat.Format32bppArgb)
    graphics = Graphics.FromImage(scaled)
    graphics.InterpolationMode = InterpolationMode.HighQualityBicubic
    graphics.DrawImage(source, 0, 0, size, size)
    graphics.Dispose()
    source.Dispose()
    data = scaled.LockBits(Rectangle(0, 0, size, size), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb)
    try:
        pixels = bytearray((ctypes.c_ubyte * (size * size * 4)).from_address(data.Scan0.ToInt64()))
    finally:
        scaled.UnlockBits(data)
        scaled.Dispose()
    for i in range(0, len(pixels), 4):  # BGRA, premultiplied by alpha.
        alpha = pixels[i + 3]
        for c in range(i, i + 3):
            pixels[c] = pixels[c] * alpha // 255

    header = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), size, -size, 1, 32, 0)  # Top-down, BI_RGB.
    bits = ctypes.c_void_p()
    bitmap = gdi32.CreateDIBSection(None, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
    if not bitmap:
        raise ctypes.WinError()
    ctypes.memmove(bits, bytes(pixels), len(pixels))
    return bitmap


class Tray:
    def __init__(self, set_visible, dispose=None, delegate=None):
        self.set_visible = set_visible
        self.dispose = dispose
        self.delegate = delegate

    def close(self):
        if self.dispose:
            self.dispose()
