"""Update button tests with a simulated Sparkle. No framework is loaded and nothing is downloaded."""
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import mx2_sparkle


class FakeNSObject:
    def __init_subclass__(cls, protocols=()):
        pass

    @classmethod
    def alloc(cls):
        return cls()

    def init(self):
        return self


class SparkleButtonTests(unittest.TestCase):
    def setUp(self):
        self.queue = []
        self.updater = Mock()
        self.controller = Mock()
        self.controller.updater.return_value = self.updater
        controller_class = Mock()
        controller_class.alloc().initWithStartingUpdater_updaterDelegate_userDriverDelegate_.return_value = self.controller
        main = SimpleNamespace(addOperationWithBlock_=self.queue.append)
        foundation = SimpleNamespace(NSObject=FakeNSObject, NSOperationQueue=SimpleNamespace(mainQueue=lambda: main))
        for item in (patch.dict(sys.modules, Foundation=foundation, objc=SimpleNamespace(protocolNamed=Mock())),
                     patch('mx2_sparkle.load_controller_class', return_value=controller_class)):
            item.start()
            self.addCleanup(item.stop)
        self.installer = mx2_sparkle.make_installer(True)
        self.run_main()

    def run_main(self):
        while self.queue:
            self.queue.pop(0)()

    def session(self, can_check, in_progress):
        self.updater.canCheckForUpdates.return_value = can_check
        self.updater.sessionInProgress.return_value = in_progress

    def finish_cycle(self):
        self.installer.delegate.updater_didFinishUpdateCycleForUpdateCheck_error_(self.updater, 1, None)
        self.run_main()

    def test_downloaded_update_does_not_hold_the_session(self):
        # Answering YES to willInstallUpdateOnQuit keeps the session open until quit: the button then does nothing.
        name = 'updater_willInstallUpdateOnQuit_immediateInstallationBlock_'
        method = getattr(self.installer.delegate, name)
        self.assertFalse(method(self.updater, None, None))
        self.assertEqual(self.installer.phase, 'ready')
        self.finish_cycle()
        self.assertEqual(self.installer.phase, 'ready')

    def test_phase_follows_the_download(self):
        delegate = self.installer.delegate
        self.assertIsNone(self.installer.phase)
        delegate.updater_willDownloadUpdate_withRequest_(self.updater, None, None)
        self.assertEqual(self.installer.phase, 'downloading')
        delegate.updater_failedToDownloadUpdate_error_(self.updater, None, None)
        self.finish_cycle()
        self.assertEqual(self.installer.phase, 'failed')
        delegate.updater_willDownloadUpdate_withRequest_(self.updater, None, None)
        self.finish_cycle()  # Cancelled by the user.
        self.assertIsNone(self.installer.phase)

    def test_click_opens_the_update_window(self):
        self.session(True, False)
        self.installer.check()
        self.run_main()
        self.controller.checkForUpdates_.assert_called_once_with(None)
        self.assertTrue(self.installer.busy.is_set())
        self.finish_cycle()
        self.assertFalse(self.installer.busy.is_set())
        self.controller.checkForUpdates_.assert_called_once_with(None)

    def test_click_during_the_background_download_is_kept(self):
        self.session(False, True)
        self.installer.check()
        self.run_main()
        self.controller.checkForUpdates_.assert_not_called()
        self.assertTrue(self.installer.busy.is_set())
        self.session(True, False)
        self.finish_cycle()
        self.controller.checkForUpdates_.assert_called_once_with(None)
        self.finish_cycle()
        self.assertFalse(self.installer.busy.is_set())
        self.controller.checkForUpdates_.assert_called_once_with(None)

    def test_click_never_leaves_the_app_busy_when_sparkle_cannot_start(self):
        self.session(False, False)
        self.installer.check()
        self.run_main()
        self.assertFalse(self.installer.busy.is_set())


if __name__ == '__main__':
    unittest.main()
