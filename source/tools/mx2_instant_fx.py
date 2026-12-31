"""Names of the effects on djay's eight Instant FX pads, read from djay's own preferences (macOS).

djay saves each slot as a class name (DJInstantFXType1-8) the moment it changes, and one set serves both decks.
Read only: nothing here writes to djay. Names and beat lengths were read in djay Pro 6.0.3.
"""
import plistlib
from pathlib import Path
import re
import sys
import threading
import time

DOMAIN = 'com.algoriddim.djay-iphone-free'  # djay Pro on the Mac, whatever its name suggests.


def places():
    """Where djay's preferences can be, without .plist: its container (djay is sandboxed), then the usual folder."""
    return (Path.home() / 'Library/Containers' / DOMAIN / 'Data/Library/Preferences' / DOMAIN,
            Path.home() / 'Library/Preferences' / DOMAIN)


SLOTS = range(1, 9)
# What djay uses for a slot the user never changed (its registered defaults).
DEFAULTS = ('LandingStop', 'EchoOutLong', 'ReverbOut', 'GateQuarter', 'Flanger', 'Alarm', 'HydrantLight', 'RocketShort')
DRUMS, VOCALS, INSTRUMENTAL, NEURAL = 'Drums', 'Vocals', 'Instrumental', 'Neural Mix'
# djay class (without InstantFX) -> name, beats, and the part of the track it plays on.
NAMES = {
    'Alarm': ('Alarm',), 'AutoFilter': ('Auto Filter', '1/2'), 'Backbeat': ('Backbeat',), 'Beatmasher': ('Beatmasher',),
    'BitCrusher': ('Bit Crusher',), 'Censor': ('Censor',), 'Chopper': ('Chop',), 'Clapifyer': ('Clapifyer',),
    'Clearance': ('Clearance',), 'Cooldown': ('Cooldown', '1/2'), 'CooldownStop': ('Cooldown', '1/2'),
    'Distance': ('Distance+',), 'DistanceLong': ('Distance',), 'DistanceStop': ('Distance',),
    'DrumsChop': ('Chop', '', DRUMS), 'DrumsClapifyer': ('Clapifyer', '', DRUMS),
    'DrumsEchoOutFull': ('Echo Out', '1', DRUMS), 'DrumsEchoOutLong': ('Echo Out', '3/4', DRUMS),
    'DrumsEchoOutShort': ('Echo Out', '1/2', DRUMS), 'DrumsFill': ('Fill', '', DRUMS),
    'DrumsLoop025': ('Loop', '1/2', DRUMS), 'DubEcho': ('Dub Echo', '3/4'), 'EchoBomb': ('Echo Bomb', '1/4'),
    'EchoCensor': ('Twist',), 'EchoExtreme': ('Punch',), 'EchoOut': ('Echo Out', '1/2'),
    'EchoOutDottedEighth': ('Echo Out', '3/4'), 'EchoOutLong': ('Echo Out+', '1'), 'EchoOutOneBeat': ('Echo Out', '1'),
    'EchoV2': ('Echo', '1/2'), 'Flanger': ('Flanger', '4'), 'Gate': ('Gate',), 'GateEighth': ('Gate', '1/8'),
    'GateFull': ('Gate', '1'), 'GateHalf': ('Gate', '1/2'), 'GateQuarter': ('Gate', '1/4'),
    'Handsup': ('Hands Up+',), 'HandsupLong': ('Hands Up',), 'HighPassEcho': ('Drift',), 'Hydrant': ('Jet Stream',),
    'HydrantLight': ('Hydrant',), 'InstrumentalEchoOutFull': ('Echo Out', '1', INSTRUMENTAL),
    'InstrumentalVinylStop': ('Vinyl Stop', '1', INSTRUMENTAL), 'Landing': ('Landing', '1/2'),
    'LandingDoubletimeStop': ('Landing', '1/2'), 'LandingStop': ('Landing', '1'), 'Lifter': ('Lifter',),
    'LoopEighth': ('Loop', '1/8'), 'LoopFull': ('Loop', '1'), 'LoopHalf': ('Loop', '1/2'), 'LoopQuarter': ('Loop', '1/4'),
    'LowPassEcho': ('Absorb',), 'NeuralMixChiptune': ('Chiptune', '', NEURAL), 'NeuralMixDistance': ('Distance', '', NEURAL),
    'NeuralMixDrumBlur': ('Blur', '', DRUMS), 'NeuralMixDrumRemoverImpact': ('Noise Break', '', NEURAL),
    'NeuralMixEchoOutFull': ('Echo Out', '1', NEURAL), 'NeuralMixLoFi': ('LoFi', '', NEURAL),
    'NeuralMixRhythmicizer': ('Rhythmicizer', '', NEURAL), 'NeuralMixRythmRemover': ('Rythm Killer i', '', NEURAL),
    'NeuralMixRythmRemoverWashy': ('Rythm Killer ii', '', NEURAL), 'NeuralMixSidechain': ('Sidechain', '', NEURAL),
    'NoiseBurst': ('Noise Burst',), 'NoiseGateEighth': ('Noise Gate', '1/8'), 'NoiseGateFull': ('Noise Gate', '1'),
    'NoiseGateHalf': ('Noise Gate', '1/2'), 'NoiseGateQuarter': ('Noise Gate', '1/4'), 'NoisePump': ('Noise Pump',),
    'Phaser': ('Phaser', '4'), 'PingPongDelay': ('Ping-Pong Delay', '1/4'), 'Reverb': ('Reverb',),
    'ReverbBomb': ('Reverb Bomb',), 'ReverbOut': ('Reverb Out',), 'ReverbOutLong': ('Reverb Out+',),
    'Rising': ('Rising', '3/4'), 'Rocket': ('Rocket',), 'RocketShort': ('Rocket',), 'Sidechain': ('Sidechain',),
    'StutterDown': ('Stutter', '1/4'), 'StutterDownLong': ('Stutter', '1/4'), 'StutterDownStop': ('Stutter', '1/4'),
    'Underwater': ('Underwater',), 'VinylStop': ('Vinyl Stop', '1'), 'VinylStopExtraLong': ('Vinyl Stop', '8'),
    'VinylStopLong': ('Vinyl Stop', '4'), 'VinylStopQuick': ('Vinyl Stop', '1/2'), 'VocalChop': ('Chop', '', VOCALS),
    'VocalEchoOutFull': ('Echo Out', '1', VOCALS), 'VocalEchoOutLong': ('Echo Out', '3/4', VOCALS),
    'VocalEchoOutShort': ('Echo Out', '1/2', VOCALS), 'VocalJuggler': ('Juggler', '', VOCALS),
    'VocalLoop025': ('Loop', '1/2', VOCALS), 'VocalUnderwater': ('Underwater', '', VOCALS),
}


def describe(class_name):
    """One slot: its name as djay shows it. An effect added by a newer djay gets its class name, in words."""
    short = class_name.removeprefix('InstantFX')
    if short in NAMES:
        name, beats, part = (*NAMES[short], '', '')[:3]
        return {'name': name, 'beats': beats, 'part': part}
    return {'name': re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', short) or class_name, 'beats': '', 'part': ''}


def slots(preferences):
    """The eight effects and whether they stay on after a press, or None when djay's preferences are unreadable."""
    if not preferences:
        return None
    stored = [preferences.get(f'DJInstantFXType{n}') for n in SLOTS]
    return {'names': [describe(value if isinstance(value, str) and value else fallback)
                      for value, fallback in zip(stored, DEFAULTS)],
            'latch': preferences.get('DJInstantFXToggleMode') in (1, True)}


def read_live():
    """djay's preferences. cfprefsd first: it has a change at once, the file 2 to 8 seconds later. It must be asked
    by full path: by name, it does not find the preferences another app keeps in its container."""
    try:
        import CoreFoundation as CF
        for place in map(str, places()):
            CF.CFPreferencesAppSynchronize(place)
            values = CF.CFPreferencesCopyMultiple(None, place, CF.kCFPreferencesCurrentUser, CF.kCFPreferencesAnyHost)
            if values and any(key.startswith('DJ') for key in values):
                return dict(values)
    except Exception:  # Best effort: the file answers, later.
        pass
    return None


def read_file():
    for place in places():
        try:
            return plistlib.loads(place.with_name(DOMAIN + '.plist').read_bytes())
        except (OSError, ValueError, plistlib.InvalidFileException):
            continue
    return None


def read_preferences():
    return (read_live() or read_file()) if sys.platform == 'darwin' else None


def refused():
    """Whether macOS keeps djay's preferences from this app. Without djay there is no file, so nothing is refused."""
    for place in places():
        try:
            with place.with_name(DOMAIN + '.plist').open('rb'):
                return False
        except PermissionError:
            return True
        except OSError:
            continue
    return False


class Watcher:
    """The last effects read. macOS can hold a read until the user answers its permission prompt, so reads
    happen on their own thread, one at a time, and nobody waits longer than WAIT for them."""
    RETRY = 2.0  # Seconds between two tries while macOS refuses.
    WAIT = 0.1  # Seconds. A normal read takes about a millisecond, so its answer is already the new one.

    def __init__(self, log=None):
        self.log = log  # Told once per change which route saw it: only a real djay can prove the fast one.
        self.value = None
        self.blocked = False  # macOS refuses: the user has to allow it in System Settings.
        self.read_at = -self.RETRY
        self.busy = threading.Lock()

    def latest(self):
        if not (self.blocked and time.monotonic() - self.read_at < self.RETRY) and self.busy.acquire(blocking=False):
            reader = threading.Thread(target=self._read, name='djay Instant FX', daemon=True)
            reader.start()
            reader.join(self.WAIT)
        return self.value

    def _read(self):
        try:
            self.read_at = time.monotonic()
            before, self.value = self.value, slots(read_preferences())
            self.blocked = self.value is None and refused()
            if self.log and before and self.value and before != self.value:
                self.log(self._route())
        finally:
            self.busy.release()

    def _route(self):
        if slots(read_live()) != self.value:
            return 'Instant FX change seen in the file only.'
        behind = slots(read_file()) != self.value
        return 'Instant FX change seen live' + (', before the file.' if behind else '; the file had it too.')
