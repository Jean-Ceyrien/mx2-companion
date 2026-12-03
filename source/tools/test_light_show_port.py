"""The Options preview (distribution/ui/light-show.js) must match the real LED engine (mx2_light_show.py)."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

import mx2_light_show

ROOT = Path(__file__).resolve().parent.parent
TIMES = (0.3, 3.7, 12.9, 41.2, 77.7)


@unittest.skipUnless(shutil.which('node'), 'node is needed to run the browser port')
class LightShowPortTests(unittest.TestCase):
    def test_preview_matches_python_engine(self):
        script = ("const L=require(process.argv[1]);const out={modes:L.MODES,blurbs:L.BLURBS.length,spots:L.SPOTS,frames:{}};"
                  f"for(let m=0;m<={len(mx2_light_show.MODES)};m++)for(const t of {list(TIMES)})out.frames[m+'@'+t]=L.frame(m,t);"
                  "console.log(JSON.stringify(out))")
        js = json.loads(subprocess.run(['node', '-e', script, str(ROOT / 'distribution/ui/light-show.js')],
                                       capture_output=True, text=True, check=True).stdout)
        native = json.loads((ROOT / 'evidence/native-protocol-map.json').read_text())
        buttons = [(item['ledId'], 0, 0, item['name']) for item in native['buttons'].values() if 'ledId' in item]
        spots = mx2_light_show.layout(buttons)
        self.assertEqual(js['modes'], list(mx2_light_show.MODES))
        self.assertEqual(js['blurbs'], len(mx2_light_show.MODES) + 1)
        self.assertEqual({int(k): tuple(v) for k, v in js['spots'].items()}, spots)
        differ = total = 0
        for mode in range(len(mx2_light_show.MODES) + 1):
            for t in TIMES:
                python = mx2_light_show.frame(mode, t, spots)
                port = js['frames'][f'{mode}@{t}']
                for led, value in python.items():
                    total += 1
                    differ += (list(value) if value else None) != port[str(led)]
        self.assertLess(differ, total * 0.01, f'{differ} of {total} LEDs differ')  # Allow last-bit float drift.


if __name__ == '__main__':
    unittest.main()
