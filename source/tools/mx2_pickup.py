"""Soft takeover of absolute CCs: the bundled djay mappings, plus pickupMode rows of custom ones."""

from collections import deque
from pathlib import Path
import plistlib
import sys
import time

# MIDI addresses after routing. Defaults are the 7-bit positions in djay.
DEFAULTS = {(deck, number): 127 for deck in (0, 1) for number in range(48, 52)}
DEFAULTS.update({(deck, number): 64 for deck in (0, 1) for number in range(56, 60)})
DEFAULTS.update({(strip, number): value for strip in (4, 5) for number, value in
                 ((32, 64), (33, 64), (34, 64), (35, 64), (36, 64), (37, 127), (38, 127), (39, 127),
                  (40, 127), (49, 64), (50, 64), (51, 64), (52, 64), (53, 64), (54, 64))})
CROSSFADER = (15, 40)
DEFAULTS.update({(15, 32): 127, CROSSFADER: 64})  # MAIN volume, crossfader (only with its own option).
FEEDBACK_CHANNELS = {0: 10, 1: 11, 4: 12, 5: 13, 15: 14}
FEEDBACK_ADDRESSES = {(FEEDBACK_CHANNELS[channel], number): (channel, number)
                      for channel, number in DEFAULTS}
AMOUNT_ADDRESSES = frozenset((strip, number) for strip in (4, 5)
                             for number in (36, 37, 38, 39, 49, 50, 51))
STEM_ADDRESSES = frozenset(address for address in DEFAULTS if address[0] < 2)




def mapping_folders():
    folders = [Path.home() / 'Music/djay/MIDI Mappings']
    if sys.platform == 'darwin':
        folders.append(Path.home() / 'Library/Containers/com.algoriddim.djay-iphone-free/Data/Music/djay/MIDI Mappings')
    return folders


def custom_controls(folders=None):
    """{address: (start target, feedback address or None)} for absolute CCs with pickupMode
    in any installed mapping of the MX2 for djay endpoint."""
    # ponytail: unions every installed MX2 mapping (djay's active choice isn't readable);
    # an empty `output` is taken as feedback on the input address, unverified in djay.
    found = {}
    for folder in folders or mapping_folders():
        try:  # macOS can refuse the folder (privacy): then it simply has no mappings for us.
            files = sorted(folder.glob('*.djayMidiMapping'))
        except OSError:
            continue
        for file in files:
            try:
                data = plistlib.loads(file.read_bytes())
            except (OSError, ValueError, plistlib.InvalidFileException):
                continue
            if data.get('endpointName') != 'MX2 for djay':
                continue
            for row in data.get('controls', []):
                if (not row.get('pickupMode') or row.get('midiMessageType') != 3
                        or 'rotary' in row.get('controlType', '')):
                    continue
                address = (row.get('midiChannel'), row.get('midiData'))
                path = row.get('keyPath', '')
                # djay's starting positions: line volumes full, gains/EQs/filters/FX centered.
                target = 127 if 'Volume' in path and 'EQ' not in path else 64
                output = row.get('output')
                feedback = None if output is None else (output.get('midiChannel', address[0]),
                                                        output.get('midiData', address[1]))
                found.setdefault(address, (target, feedback))
    return found


class Pickup:
    def __init__(self):
        self.enabled = False
        self.skip = {CROSSFADER}
        self.log = None  # Optional callback(dict) for takeover events.
        self.targets = dict(DEFAULTS)
        self.sources = dict(FEEDBACK_ADDRESSES)
        self.positions = {}
        self.engaged = set()
        self.echoes = {address: deque(maxlen=16) for address in DEFAULTS}

    def add(self, controls):
        """Also take over custom controls; the bundled mapping's addresses keep their targets."""
        for address, (target, feedback) in controls.items():
            if address not in self.targets:
                self.targets[address] = target
                self.echoes[address] = deque(maxlen=16)
            if feedback is not None:
                self.sources.setdefault(feedback, address)

    def set_enabled(self, enabled):
        if enabled and not self.enabled:
            self.add(custom_controls())
        if enabled != self.enabled:
            self.relock(list(self.targets))
        self.enabled = enabled

    def set_crossfader(self, on):
        if on == (CROSSFADER in self.skip):
            self.relock((CROSSFADER,))
        self.skip = set() if on else {CROSSFADER}

    def relock(self, addresses):
        for address in addresses:
            self.engaged.discard(address)
            self.positions.pop(address, None)

    def feedback(self, channel, number, value):
        address = self.sources.get((channel, number))
        if address is None:
            return
        # A djay reply to an immediately preceding move can arrive after newer CCs.
        now = time.monotonic()
        if any(value == sent and now < expires for sent, expires in self.echoes[address]):
            return
        if abs(value - self.targets[address]) >= 6:
            self.relock((address,))
            if self.log:
                self.log({'event': 'pickup_target', 'address': address, 'value': value})
        self.targets[address] = value

    def accept(self, address, value):
        if address not in self.targets or address in self.skip:
            return True
        if self.enabled and address not in self.engaged:
            target = self.targets[address]
            previous = self.positions.get(address, value)
            self.positions[address] = value
            if abs(value - target) > 3 and not min(previous, value) <= target <= max(previous, value):
                return False
            self.engaged.add(address)
            if self.log:
                self.log({'event': 'pickup_engaged', 'address': address, 'target': target,
                          'previous': previous, 'value': value})
        self.targets[address] = value
        self.echoes[address].append((value, time.monotonic() + 0.25))
        return True
