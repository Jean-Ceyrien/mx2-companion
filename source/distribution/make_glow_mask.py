"""Glow mask for the light show preview: per button, the printed glyph, ring or pad rim of mx2.png as alpha.

Run from distribution/ui after changing PHOTO in light-show.js:
    python ../make_glow_mask.py mx2.png light-show.js mx2-glow.png
Contrast is stretched inside each LED box, so dim unlit labels on the photo light as strongly as bright ones.
"""
import json, re, sys
from PIL import Image
photo, script, dst = sys.argv[1:4]
boxes = json.loads(re.search(r'const PHOTO = (\[\[.*?\]\]);', open(script).read(), re.S).group(1))
im = Image.open(photo).convert('RGB')
scale = im.width / 1280
out = Image.new('L', im.size, 0)
pi, po = im.load(), out.load()
weak = []
for led, (x, y, w, h, *_) in enumerate(boxes):
    m = 3 if _ else 1  # Rings and pad rims glow a little past their edge; backlit labels stay inside their button.
    x0, y0 = int((x - w / 2 - m) * scale), int((y - h / 2 - m) * scale)
    x1, y1 = int((x + w / 2 + m) * scale) + 1, int((y + h / 2 + m) * scale) + 1
    values = sorted(max(pi[i, j]) for j in range(y0, y1) for i in range(x0, x1))
    body, top = values[len(values) // 2], values[int(len(values) * 0.995)]
    if top - body < 20:
        weak.append(led)
        continue
    for j in range(y0, y1):
        for i in range(x0, x1):
            a = (max(pi[i, j]) - body - 0.35 * (top - body)) / (0.5 * (top - body))
            po[i, j] = max(po[i, j], int(255 * max(0, min(1, a))))
Image.merge('LA', (Image.new('L', im.size, 255), out)).save(dst, optimize=True)  # White, mask as alpha.
print('no glyph found for LEDs', weak)
