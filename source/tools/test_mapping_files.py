"""The committed mappings are exactly what the builders produce: an edited builder must be rerun."""
from pathlib import Path
import plistlib
import unittest

import build_djay_hotcue_mapping
import build_djay_mapping
import build_djay_native_mapping
import build_djay_pads_mapping
import build_djay_windows_mapping

MAPPINGS = Path(__file__).resolve().parent.parent / 'mappings'


def copy(mapping):
    return plistlib.loads(plistlib.dumps(mapping, sort_keys=False))  # The builders change their base in place.


class MappingFilesTests(unittest.TestCase):
    def test_committed_mappings_match_builders(self):
        native = build_djay_native_mapping.build()
        native_hotcue = build_djay_hotcue_mapping.build(copy(native))
        windows = build_djay_windows_mapping.build()
        windows_hotcue = build_djay_windows_mapping.build_hotcue(copy(windows))
        expected = {
            'Traktor MX2 - Visual Complete': build_djay_mapping.build(),
            'Traktor MX2 - Native RGB': native,
            'Traktor MX2 - Native RGB Hot Cue Sync': native_hotcue,
            'Traktor MX2 - Windows RGB': windows,
            'Traktor MX2 - Windows RGB Hot Cue Sync': windows_hotcue,
            'Traktor MX2 - Native RGB djay Pads': build_djay_pads_mapping.build(copy(native_hotcue)),
            'Traktor MX2 - Windows RGB djay Pads': build_djay_pads_mapping.build_windows(copy(windows_hotcue)),
        }
        self.assertEqual(sorted(expected), sorted(p.stem for p in MAPPINGS.glob('*.djayMidiMapping')))
        for name, mapping in expected.items():
            with self.subTest(name):
                committed = (MAPPINGS / (name + '.djayMidiMapping')).read_bytes()
                self.assertEqual(plistlib.dumps(mapping, sort_keys=False), committed,
                                 f'Rerun the builder: {name} is out of date.')


if __name__ == '__main__':
    unittest.main()
