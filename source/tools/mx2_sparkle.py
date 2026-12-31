"""Use the native Sparkle installer when the build has a signed update feed."""
from pathlib import Path
import sys
import threading


def load_controller_class():
    if sys.platform != 'darwin' or not getattr(sys, 'frozen', False):
        return None
    import Foundation
    import objc

    host = Foundation.NSBundle.mainBundle()
    if not host.objectForInfoDictionaryKey_('SUPublicEDKey'):
        return None
    path = Path(host.bundlePath()) / 'Contents/Frameworks/Sparkle.framework'
    framework = Foundation.NSBundle.bundleWithPath_(str(path))
    if not framework or not framework.load():
        raise RuntimeError('The Sparkle framework could not be loaded.')
    return objc.lookUpClass('SPUStandardUpdaterController')


def make_installer(automatic):
    controller_class = load_controller_class()
    if controller_class is None:
        return None
    import Foundation
    import objc

    # This factory and Sparkle's native calls run on the Cocoa main thread.
    busy = threading.Event()
    waiting = threading.Event()  # The button was clicked during the background download.
    protocol = objc.protocolNamed('SPUUpdaterDelegate')

    progress = {'phase': None}  # downloading, ready (installs on quit) or failed: what the page says.

    class CompanionUpdateDelegate(Foundation.NSObject, protocols=[protocol]):
        def updater_willDownloadUpdate_withRequest_(self, updater, item, request):
            progress['phase'] = 'downloading'

        def updater_failedToDownloadUpdate_error_(self, updater, item, error):
            progress['phase'] = 'failed'

        def updater_willInstallUpdateOnQuit_immediateInstallationBlock_(self, updater, item, install):
            # NO: Sparkle still installs on quit and ends its session. YES would keep the session open until quit,
            # and the button would do nothing.
            progress['phase'] = 'ready'
            return False

        def updater_didFinishUpdateCycleForUpdateCheck_error_(self, updater, update_check, error):
            if progress['phase'] == 'downloading':
                progress['phase'] = 'failed' if error else None
            if waiting.is_set():
                waiting.clear()
                Foundation.NSOperationQueue.mainQueue().addOperationWithBlock_(show_update)
            else:
                busy.clear()

    delegate = CompanionUpdateDelegate.alloc().init()
    controller = controller_class.alloc().initWithStartingUpdater_updaterDelegate_userDriverDelegate_(
        False, delegate, None)
    if not controller:
        raise RuntimeError('Sparkle could not be initialized.')

    updater = controller.updater()
    # Never let Sparkle schedule its own checks (it would recheck every day while the app stays open).
    # Info.plist sets SUAllowsAutomaticUpdates, so background downloads stay allowed without them.
    updater.setAutomaticallyChecksForUpdates_(False)
    updater.setAutomaticallyDownloadsUpdates_(automatic)
    controller.startUpdater()
    if automatic:
        # One silent check per launch; a found update downloads and installs when the user quits.
        Foundation.NSOperationQueue.mainQueue().addOperationWithBlock_(lambda: updater.checkForUpdatesInBackground())

    def show_update():
        if updater.canCheckForUpdates():
            controller.checkForUpdates_(None)
        elif updater.sessionInProgress():
            waiting.set()  # Opens as soon as the background download ends.
        else:
            busy.clear()

    class Installer:
        def __init__(self):
            self.controller = controller
            self.delegate = delegate  # Sparkle holds a weak reference.
            self.busy = busy
            self.waiting = waiting

        @property
        def phase(self):
            return progress['phase']

        def check(self):
            self.busy.set()
            Foundation.NSOperationQueue.mainQueue().addOperationWithBlock_(show_update)

        def set_automatic(self, enabled):
            # Takes effect at the next launch: updates are only looked for when Companion opens.
            Foundation.NSOperationQueue.mainQueue().addOperationWithBlock_(
                lambda: self.controller.updater().setAutomaticallyDownloadsUpdates_(enabled))

    return Installer()
