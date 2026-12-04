"""Per-user Windows installer and uninstaller drawn with the Companion window styles (no admin rights)."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import zipfile

from mx2_desktop import VERSION, resources

APP = 'MX2 Companion'
EXE = 'MX2 Companion for Windows.exe'
KEY = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\MX2Companion'
NO_WINDOW = 0x08000000


def default_target():
    return Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local')) / 'Programs' / APP


def extract(payload, target, progress=lambda done, total: None):
    """Unpack next to the target, then swap folders so a running copy fails cleanly instead of half-updating."""
    staging, previous = target.with_name(target.name + '.new'), target.with_name(target.name + '.old')
    for leftover in (staging, previous):
        shutil.rmtree(leftover, ignore_errors=True)
    with zipfile.ZipFile(payload) as archive:
        members = archive.infolist()
        for done, member in enumerate(members, 1):
            archive.extract(member, staging)
            progress(done, len(members))
    if not (staging / EXE).is_file():
        shutil.rmtree(staging, ignore_errors=True)
        raise RuntimeError('The installer payload is incomplete.')
    if target.exists():
        try:
            target.rename(previous)
        except OSError:
            shutil.rmtree(staging, ignore_errors=True)
            raise RuntimeError(f'Quit {APP}, then try again.') from None
    staging.rename(target)
    shutil.rmtree(previous, ignore_errors=True)


def powershell(script):
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                   check=True, creationflags=NO_WINDOW, capture_output=True)


def quote(path):
    return str(path).replace("'", "''")


def shortcut_script(target, desktop):
    exe = quote(target / EXE)
    folders = ["[Environment]::GetFolderPath('Programs')"] + (["[Environment]::GetFolderPath('Desktop')"] if desktop else [])
    return ('$w = New-Object -ComObject WScript.Shell; foreach ($f in @(' + ','.join(folders) + ')) { '
            f"$s = $w.CreateShortcut((Join-Path $f '{APP}.lnk')); $s.TargetPath = '{exe}'; "
            f"$s.WorkingDirectory = '{quote(target)}'; $s.IconLocation = '{exe},0'; $s.Save() }}")


REMOVE_SHORTCUTS = ("foreach ($f in @([Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('Desktop'))) "
                    f"{{ Remove-Item -LiteralPath (Join-Path $f '{APP}.lnk') -ErrorAction SilentlyContinue }}")


def cleanup_script(pid, target):
    return (f"Wait-Process -Id {int(pid)} -ErrorAction SilentlyContinue; Start-Sleep -Seconds 1; "
            f"Remove-Item -LiteralPath '{quote(target)}' -Recurse -Force")


def register(target):
    import winreg
    size = sum(f.stat().st_size for f in target.rglob('*') if f.is_file()) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as key:
        for name, value in (('DisplayName', APP), ('DisplayVersion', VERSION), ('Publisher', 'MX2 Companion contributors'),
                            ('DisplayIcon', str(target / EXE)), ('InstallLocation', str(target)),
                            ('UninstallString', f'"{target / EXE}" --uninstall')):
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for name, value in (('NoModify', 1), ('NoRepair', 1), ('EstimatedSize', size)):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)


def unregister():
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)
    except FileNotFoundError:
        pass


def others_running(tasklist_csv, own_pid):
    """Another Companion window or bridge (not this uninstaller) appears in `tasklist /FO CSV /NH`."""
    for line in tasklist_csv.splitlines():
        cells = line.strip('"').split('","')
        if len(cells) > 1 and cells[0] in (EXE, 'MX2BridgeWorker.exe', 'MX2MidiPort.exe') and cells[1] != str(own_pid):
            return True
    return False


def sharp_text():
    """Per-monitor DPI awareness, so Windows renders text at the screen's scale instead of stretching a bitmap."""
    import ctypes
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except AttributeError:
        pass  # Before Windows 10 1703.


def bgr(rgb):
    return (rgb & 0xff) << 16 | rgb & 0xff00 | rgb >> 16


def paint_title_bar(window, theme):
    """Windows 11 paints the title bar in the sidebar color so the window reads as one surface."""
    import ctypes
    dark = theme != 'light'
    side, text, line = (0x15191e, 0xaab3be, 0x262d35) if dark else (0xeaedf0, 0x4f5965, 0xe0e4e9)
    try:
        hwnd = ctypes.c_void_p(window.native.Handle.ToInt64())
        for attribute, value in ((20, int(dark)), (34, bgr(line)), (35, bgr(side)), (36, bgr(text))):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(ctypes.c_int(value)), 4)
    except (AttributeError, OSError):
        pass  # Older Windows keeps its default title bar.


class SetupAPI:
    def __init__(self, uninstall, payload, target):
        self.uninstall, self.payload, self.target = uninstall, payload, target
        self.window = None
        self.state = dict(step='ready', done=0, total=0, error=None)

    def info(self):
        return dict(version=VERSION, target=str(self.target), uninstall=self.uninstall,
                    installed=(self.target / EXE).is_file())

    def progress(self):
        return dict(self.state)

    def start(self, desktop=True):
        if self.state['step'] == 'working':
            return
        self.state = dict(step='working', done=0, total=0, error=None)
        threading.Thread(target=self._run, args=(bool(desktop),), daemon=True).start()

    def _run(self, desktop):
        try:
            if self.uninstall:
                self._remove()
            else:
                extract(self.payload, self.target, lambda done, total: self.state.update(done=done, total=total))
                powershell(shortcut_script(self.target, desktop))
                register(self.target)
            self.state['step'] = 'done'
        except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
            self.state.update(step='error', error=str(error))

    def _remove(self):
        tasks = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True,
                               creationflags=NO_WINDOW).stdout
        if others_running(tasks, os.getpid()):
            raise RuntimeError(f'Quit {APP} first, then try again.')
        powershell(REMOVE_SHORTCUTS)
        unregister()
        # This process runs from the folder, so a detached PowerShell deletes it once we have exited.
        subprocess.Popen(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', cleanup_script(os.getpid(), self.target)],
                         creationflags=NO_WINDOW | 0x00000008, close_fds=True)

    def launch(self):
        subprocess.Popen([str(self.target / EXE)], cwd=self.target, close_fds=True)
        self.close()

    def set_chrome(self, theme):
        paint_title_bar(self.window, theme)

    def close(self):
        if self.window:
            self.window.destroy()


def main(uninstall=False):
    sharp_text()
    import webview
    target = Path(sys.executable).parent if uninstall else default_target()
    api = SetupAPI(uninstall, resources() / 'payload.zip', target)
    title = ('Uninstall ' if uninstall else 'Install ') + APP
    api.window = webview.create_window(title, str(resources() / 'distribution/ui/setup.html'), js_api=api,
                                       width=840, height=520, resizable=False, background_color='#101317',
                                       text_select=False)
    webview.start(gui='edgechromium', debug=False)


if __name__ == '__main__':
    main('--uninstall' in sys.argv)
