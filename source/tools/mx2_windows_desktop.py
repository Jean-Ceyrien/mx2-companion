"""Launch the Windows workspace and its bundled MIDI worker."""
from pathlib import Path
import shutil
import sys
import tempfile

from mx2_desktop import dispatch, resources


TITLE = 'MX2 Companion'
PAGE = 'windows.html'


def stage_shell(ui, shell):
    """Build the Windows document from the shared controls and asset paths."""
    for name in ('windows.css', 'windows.js', 'setup.html'):
        shutil.copy2(shell / name, ui / name)
    template = (ui / 'index.html').read_text(encoding='utf-8')
    document = (template
                .replace('<html lang="en">', '<html lang="en" data-edition="windows">', 1)
                .replace('<title>MX2 Companion</title>', f'<title>{TITLE}</title>', 1)
                .replace('</head>', '<link rel="stylesheet" href="windows.css"></head>', 1)
                .replace('</body>', '<script src="windows.js"></script></body>', 1))
    (ui / PAGE).write_text(document, encoding='utf-8')


def main():
    from mx2_webapp import run

    ui = resources() / 'distribution/ui'
    options = dict(title=TITLE, width=1180, height=760, min_size=(1100, 700))  # Smaller screens of 1366×768 laptops still fit.
    if getattr(sys, 'frozen', False):
        run(ui_page=ui / PAGE, **options)
    else:
        with tempfile.TemporaryDirectory(prefix='mx2-win-ui-') as directory:
            preview = Path(directory) / 'ui'
            shutil.copytree(ui, preview)
            stage_shell(preview, resources() / 'distribution/windows')
            run(ui_page=preview / PAGE, **options)


def self_check():
    from mx2_desktop import self_check as check_shared
    import sysconfig

    result = check_shared()
    ui = resources() / 'distribution/ui'
    page = (ui / PAGE).read_text(encoding='utf-8')
    if 'data-edition="windows"' not in page or not all((ui / asset).is_file()
                                                       for asset in ('windows.css', 'windows.js')):
        raise RuntimeError('Missing Windows workspace resources.')
    return dict(result, edition='windows', binary_platform=sysconfig.get_platform())


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--stage-ui':
        stage_shell(Path(sys.argv[2]), resources() / 'distribution/windows')
    elif sys.argv[1:] == ['--uninstall']:  # Apps > Installed apps runs this from the install folder.
        from mx2_windows_setup import main as setup
        setup(uninstall=True)
    else:
        dispatch(main, self_check)
