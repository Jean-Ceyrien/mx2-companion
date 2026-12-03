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


def make_installer():
    controller_class = load_controller_class()
    if controller_class is None:
        return None
    import Foundation
    import objc

    # This factory and Sparkle's native calls run on the Cocoa main thread.
    busy = threading.Event()
    protocol = objc.protocolNamed('SPUUpdaterDelegate')

    class CompanionUpdateDelegate(Foundation.NSObject, protocols=[protocol]):
        def updater_didFinishUpdateCycleForUpdateCheck_error_(self, updater, update_check, error):
            busy.clear()

        def updater_willInstallUpdateOnQuit_immediateInstallationBlock_(self, updater, item, install):
            # Keep the downloaded update pending until the user quits the app.
            return True

    delegate = CompanionUpdateDelegate.alloc().init()
    controller = controller_class.alloc().initWithStartingUpdater_updaterDelegate_userDriverDelegate_(
        False, delegate, None)
    if not controller:
        raise RuntimeError('Sparkle could not be initialized.')

    controller.startUpdater()

    class Installer:
        def __init__(self):
            self.controller = controller
            self.delegate = delegate  # Sparkle holds a weak reference.
            updater = controller.updater()
            self.automatic = bool(updater.automaticallyChecksForUpdates()
                                  and updater.automaticallyDownloadsUpdates())
            self.busy = busy

        def check(self):
            self.busy.set()

            def on_main():
                updater = self.controller.updater()
                if updater.canCheckForUpdates():
                    self.controller.checkForUpdates_(None)
                else:
                    self.busy.clear()

            Foundation.NSOperationQueue.mainQueue().addOperationWithBlock_(on_main)

        def set_automatic(self, enabled):
            def on_main():
                updater = self.controller.updater()
                if enabled:
                    updater.setAutomaticallyDownloadsUpdates_(True)
                    updater.setAutomaticallyChecksForUpdates_(True)
                else:
                    updater.setAutomaticallyChecksForUpdates_(False)
                    updater.setAutomaticallyDownloadsUpdates_(False)
                self.automatic = bool(updater.automaticallyChecksForUpdates()
                                      and updater.automaticallyDownloadsUpdates())
                if self.automatic and updater.canCheckForUpdates():
                    updater.checkForUpdatesInBackground()

            Foundation.NSOperationQueue.mainQueue().addOperationWithBlock_(on_main)

    return Installer()
