"""Soft takeover of absolute CCs with feedback from the bundled djay mappings."""

from collections import deque
import time

# MIDI addresses after routing. Defaults are the 7-bit positions in djay.
DEFAULTS = {(deck, number): 127 for deck in (0, 1) for number in range(48, 52)}
DEFAULTS.update({(deck, number): 64 for deck in (0, 1) for number in range(56, 60)})
DEFAULTS.update({(strip, number): value for strip in (4, 5) for number, value in
                 ((32, 64), (33, 64), (34, 64), (35, 64), (36, 64), (37, 127), (38, 127), (39, 127),
                  (40, 127), (49, 64), (50, 64), (51, 64))})
FEEDBACK_CHANNELS = {0: 10, 1: 11, 4: 12, 5: 13}
FEEDBACK_ADDRESSES = {(FEEDBACK_CHANNELS[channel], number): (channel, number)
                      for channel, number in DEFAULTS}
AMOUNT_ADDRESSES = frozenset((strip, number) for strip in (4, 5)
                             for number in (36, 37, 38, 39, 49, 50, 51))
STEM_ADDRESSES = frozenset(address for address in DEFAULTS if address[0] < 2)


class Pickup:
    def __init__(self):
        self.enabled = False
        self.targets = dict(DEFAULTS)
        self.positions = {}
        self.engaged = set()
        self.echoes = {address: deque(maxlen=16) for address in DEFAULTS}

    def set_enabled(self, enabled):
        if enabled != self.enabled:
            self.relock(DEFAULTS)
        self.enabled = enabled

    def relock(self, addresses):
        for address in addresses:
            self.engaged.discard(address)
            self.positions.pop(address, None)

    def feedback(self, channel, number, value):
        address = FEEDBACK_ADDRESSES.get((channel, number))
        if address is None:
            return
        # A djay reply to an immediately preceding move can arrive after newer CCs.
        now = time.monotonic()
        if any(value == sent and now < expires for sent, expires in self.echoes[address]):
            return
        if abs(value - self.targets[address]) >= 6:
            self.relock((address,))
        self.targets[address] = value

    def accept(self, address, value):
        if address not in DEFAULTS:
            return True
        if self.enabled and address not in self.engaged:
            target = self.targets[address]
            previous = self.positions.get(address, value)
            self.positions[address] = value
            if abs(value - target) > 3 and not min(previous, value) <= target <= max(previous, value):
                return False
            self.engaged.add(address)
        self.targets[address] = value
        self.echoes[address].append((value, time.monotonic() + 0.25))
        return True
