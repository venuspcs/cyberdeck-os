#!/usr/bin/env python3
"""Build hicolor PNGs from aime-icon-source.jpg (dark rounded square, transparent corners).
16/24/32 use a brain-only tile (text unreadable that small); 48+ use the full icon."""
import os
from collections import deque
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); APP = 'io.github.venuspcs.AIME'
src = Image.open(os.path.join(HERE, 'aime-icon-source.jpg')).convert('RGB'); W, H = src.size
# 1. mask of the rounded square: flood the near-black outside from the corners
px = src.load(); out = bytearray(W * H); dark = lambda x, y: max(px[x, y]) < 9
q = deque([(0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)])
for x, y in q: out[y * W + x] = 1
while q:
    x, y = q.popleft()
    for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
        if 0 <= nx < W and 0 <= ny < H and not out[ny * W + nx] and dark(nx, ny): out[ny * W + nx] = 1; q.append((nx, ny))
mask = Image.frombytes('L', (W, H), bytes(0 if v else 255 for v in out)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
box = mask.point(lambda v: 255 if v > 128 else 0).getbbox()
full = src.copy(); full.putalpha(mask); full = full.crop(box)
s = max(full.size); sq = Image.new('RGBA', (s, s), (0, 0, 0, 0)); sq.paste(full, ((s - full.width) // 2, (s - full.height) // 2)); full = sq
# 2. brain-only tile: same dark rounded square, brain centred and enlarged
bg = (21, 26, 30, 255); T = 1024; tile = Image.new('RGBA', (T, T), (0, 0, 0, 0))
m = Image.new('L', (T * 2, T * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, T * 2 - 1, T * 2 - 1), radius=int(T * 2 * 0.19), fill=255)
tile.paste(Image.new('RGBA', (T, T), bg), mask=m.resize((T, T), Image.LANCZOS))
brain = src.crop((170, 110, 855, 660)); bw, bh = brain.size; k = 0.80 * T / bw; brain = brain.resize((int(bw * k), int(bh * k)), Image.LANCZOS)
tile.alpha_composite(brain.convert('RGBA'), ((T - brain.width) // 2, (T - brain.height) // 2))
for size in (16, 24, 32, 48, 64, 128, 256, 512):
    im = (tile if size <= 32 else full).resize((size, size), Image.LANCZOS)
    d = os.path.join(HERE, 'icons', 'hicolor', f'{size}x{size}', 'apps'); os.makedirs(d, exist_ok=True); im.save(os.path.join(d, APP + '.png'), optimize=True)
full.resize((512, 512), Image.LANCZOS).save(os.path.join(HERE, APP + '.png'), optimize=True)
print('ok', box)
