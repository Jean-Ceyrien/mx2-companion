"""Configure and embed the pinned Sparkle framework in the packaged Mac app."""
import base64
import binascii
import hashlib
import plistlib
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
from urllib.parse import urlsplit


SPARKLE_SHA256 = '1a856d2a9edb8e628de88121d7be04cf0e2167f8641650b78fca00b14244cf27'
PRODUCTION_FEED = 'https://jean-ceyrien.github.io/mx2-companion/appcast.xml'
PREVIEW_FEED = 'https://raw.githubusercontent.com/Jean-Ceyrien/mx2-companion/preview-updates/appcast.xml'
TEST_ID = 'community.mx2fordjay.bridge.update-test'
APP_ID = 'community.mx2fordjay.bridge'


def register(parser):
    parser.add_argument('--version', help='Display version, optionally ending in -preview')
    parser.add_argument('--build-number', type=int, help='Increasing Sparkle build number')
    parser.add_argument('--sparkle-archive', type=Path, help='Official Sparkle 2.10.1 tar.xz')
    parser.add_argument('--sparkle-public-key', help='Base64 public EdDSA key')
    parser.add_argument('--sparkle-feed', help='Use the preview feed or a loopback appcast for a preview build')


def configuration(args, version, platform):
    has_options = any((args.sparkle_archive, args.sparkle_public_key, args.sparkle_feed, args.build_number))
    if not has_options:
        return None
    if (platform != 'darwin' or not args.sparkle_archive or not args.sparkle_public_key
            or args.build_number is None or args.build_number < 1):
        raise ValueError('Sparkle requires macOS, the official archive, a public key and a positive build number.')
    if re.fullmatch(r'\d+\.\d+\.\d+(?:-preview)?', version) is None:
        raise ValueError('Invalid Companion version.')
    try:
        if len(base64.b64decode(args.sparkle_public_key, validate=True)) != 32:
            raise ValueError
    except (ValueError, binascii.Error):
        raise ValueError('Invalid EdDSA public key.') from None
    with args.sparkle_archive.open('rb') as archive:
        if hashlib.file_digest(archive, 'sha256').hexdigest() != SPARKLE_SHA256:
            raise ValueError('The Sparkle archive does not match the pinned SHA-256.')
    preview = version.endswith('-preview')
    feed = args.sparkle_feed or PRODUCTION_FEED
    if preview:
        url = urlsplit(feed)
        loopback = (url.scheme == 'http' and url.hostname == '127.0.0.1'
                    and url.port and not url.username and not url.password)
        if feed != PREVIEW_FEED and not loopback:
            raise ValueError('A preview build requires the official preview feed or an explicit loopback appcast.')
    elif feed != PRODUCTION_FEED:
        raise ValueError('The production build uses the official HTTPS appcast.')
    return {
        'CFBundleVersion': str(args.build_number),
        'CFBundleShortVersionString': version.removesuffix('-preview'),
        'MX2CompanionVersion': version,
        'SUFeedURL': feed,
        'SUPublicEDKey': args.sparkle_public_key,
        'SUVerifyUpdateBeforeExtraction': True,
        'SURequireSignedFeed': True,
        'SUSignedFeedFailureExpirationInterval': 0,
        'SUEnableAutomaticChecks': False,
        'SUAllowsAutomaticUpdates': True,
        'SUAutomaticallyUpdate': False,
    }


def embed(app, archive, settings):
    contents = app / 'Contents'
    with tempfile.TemporaryDirectory(prefix='mx2-sparkle-') as temporary:
        with tarfile.open(archive, 'r:xz') as distribution:
            distribution.extractall(temporary, filter='data')
        root = Path(temporary)
        shutil.copytree(root / 'Sparkle.framework', contents / 'Frameworks/Sparkle.framework',
                        symlinks=True)
        shutil.copy2(root / 'LICENSE', contents / 'Resources/distribution/licenses/Sparkle-LICENSE.txt')

    info_path = contents / 'Info.plist'
    info = plistlib.loads(info_path.read_bytes())
    info.update(settings)
    info_path.write_bytes(plistlib.dumps(info))
