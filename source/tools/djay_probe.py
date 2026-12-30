"""Phase 0 probe: does djay answer the new djay 6 MIDI targets?

  python3 djay_probe.py mapping BASE.djayMidiMapping OUT.djayMidiMapping
      Copy BASE (same endpoint) and add the PROBES rows on channel PROBE_CHANNEL, deck 1.
  python3 djay_probe.py run TRANSPORT FIFO LOG
      Hold the bridge lock, start the MIDI transport ("MX2 for djay"), then forward each FIFO line
      to djay and log every transport event (djay feedback included) to LOG as JSONL.
      FIFO lines: `note N` (press + release), `cc N VALUE [COUNT]`, `raw S D1 D2`, `quit`.
"""
import json, os, plistlib, subprocess, sys, threading, time, uuid
from pathlib import Path

PROBE_CHANNEL = 12  # MIDI channel 13: no input rows in the Mac mappings (outputs use its CCs 32-54).
# (note, keyPath, feedback?) - deck 1 targets, or global ones.
PROBES = [
    (0, 'turntable1.toggleMagicCuePoints', True),
    (1, 'turntable1.cuePointPageToggle', True),
    (2, 'turntable1.skipForwardLoop', False),
    (3, 'turntable1.skipBackwardLoop', False),
    (4, 'turntable1.skipForwardSegment', False),
    (5, 'turntable1.skipBackwardSegment', False),
    (6, 'turntable1.phraseSync', True),
    (7, 'turntable1.jumpToNextSongSegment', False),
    (8, 'turntable1.jumpToPreviousSongSegment', False),
    (9, 'mixer.filterFXSelectNext', False),
    (10, 'turntable1.filterFXSelectNext', False),
    (11, 'turntable1.toggleFilterEnabled', True),
    (12, 'turntable1.fx1SelectNextFavorite', False),
    (13, 'turntable1.toggleUnmixerEQMode', True),
    (14, 'turntable1.scheduleCuePoint1', False),
    (15, 'turntable1.phraseAlignCuePoint1', False),
    (16, 'turntable1.loopOutOrMoveOutPoint', True),
    (17, 'turntable1.loopInOrMoveInPoint', True),
    (18, 'mixer.toggleUnmixerMuteFxEnabled', True),
    (19, 'turntable1.gotoFirstSection', False),
    (20, 'turntable1.autoLoopOnOffPhraseAligned', True),
    (21, 'turntable1.autoLoop4BeatInterval', True),
    (22, 'turntable1.cuePointPageUp', False),
    (23, 'turntable1.cuePointPageDown', False),
    (24, 'turntable1.cueOrJumpIfAlreadySetCuePoint9', True),
    (25, 'turntable1.clearCuePointCuePoint9', False),  # 'Cue 9 (Secondary)', NOT a delete.
    (26, 'turntable1.deleteCuePointCuePoint9', False),
]
# (cc, keyPath, controlType or None for absolute[, rotarySensitivity])
ROTARIES = [
    (0, 'turntable1.loopOutPointMoveRotary', 'rotary-64'),
    (1, 'turntable1.loopInPointMoveRotary', 'rotary-64'),
    (2, 'mixer.filterResonance', None),
    (3, 'turntable1.jumpToSongSegmentRotary', 'rotary-64'),
    (4, 'turntable1.phraseNudgeRotary', 'rotary-64'),
    (5, 'turntable1.filterFXSelectRotary', 'rotary-64'),
    (6, 'turntable1.loopOutPointMoveRotary', 'rotary-64', 1),
    (7, 'turntable1.loopOutPointMoveRotary', 'rotary-64', 20),
    (8, 'turntable1.loopOutPointMoveRotary', 'rotary-64', 300),
]


def build(base):
    mapping = dict(base)
    rows = list(base['controls'])
    used = {(r['midiChannel'], r['midiMessageType'], r['midiData']) for r in rows}
    for note, key, fb in PROBES:
        assert (PROBE_CHANNEL, 1, note) not in used, note
        row = {'midiChannel': PROBE_CHANNEL, 'keyPath': key, 'midiMessageType': 1, 'midiData': note}
        if fb:
            row['output'] = {'midiMinValue': 0, 'midiMaxValue': 127}
        rows.append(row)
    for cc, key, kind, *sens in ROTARIES:
        assert (PROBE_CHANNEL, 3, cc) not in used, cc
        row = {'midiChannel': PROBE_CHANNEL, 'keyPath': key, 'midiMessageType': 3, 'midiData': cc}
        if kind:
            row['controlType'] = kind
        if sens:
            row['rotarySensitivity'] = sens[0]
        rows.append(row)
    mapping['controls'] = rows
    mapping['uuid'] = str(uuid.uuid5(uuid.NAMESPACE_URL, 'mx2-phase0-probe')).upper()
    return mapping


def run(transport, fifo, log):
    sys.path.insert(0, str(Path(__file__).parent))
    from mx2_runtime_lock import acquire_lock
    lock = (Path.home() / 'Library/Application Support/MX2 for djay/bridge.lock').open('a+')
    acquire_lock(lock)  # Raises if Companion's bridge runs: never two bridges.
    out = open(log, 'a', buffering=1)
    proc = subprocess.Popen([transport, '--virtual-only'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def pump():
        for line in proc.stdout:
            out.write(json.dumps({'t': round(time.time(), 3), **json.loads(line)}) + '\n')
    threading.Thread(target=pump, daemon=True).start()

    def send(*b):
        proc.stdin.write(json.dumps({'to': 'virtual', 'bytes': list(b)}) + '\n'); proc.stdin.flush()

    fd = os.open(fifo, os.O_RDWR)  # RDWR: no EOF when a writer closes.
    with os.fdopen(fd) as commands:
        for line in commands:
            parts = line.split()
            out.write(json.dumps({'t': round(time.time(), 3), 'event': 'command', 'line': line.strip()}) + '\n')
            if not parts:
                continue
            if parts[0] == 'quit':
                break
            if parts[0] == 'note':
                n = int(parts[1]); send(0x90 | PROBE_CHANNEL, n, 127); time.sleep(0.05); send(0x80 | PROBE_CHANNEL, n, 0)
            elif parts[0] == 'cc':
                for _ in range(int(parts[3]) if len(parts) > 3 else 1):
                    send(0xB0 | PROBE_CHANNEL, int(parts[1]), int(parts[2])); time.sleep(0.02)
            elif parts[0] == 'raw':
                send(*(int(x, 0) for x in parts[1:4]))
    proc.stdin.close(); proc.wait(5)


if __name__ == '__main__':
    if sys.argv[1] == 'mapping':
        base = plistlib.loads(Path(sys.argv[2]).read_bytes())
        Path(sys.argv[3]).write_bytes(plistlib.dumps(build(base), sort_keys=False))
    elif sys.argv[1] == 'run':
        run(*sys.argv[2:5])
