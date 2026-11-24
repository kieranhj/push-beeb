"""mock_mode1.py - what Push's frames look like in MODE 1 with the BBC's colours (PLAN.md step 2).

    python tools/mock_mode1.py [--fields=462,1262,...] [--out=work/mock_mode1.png]

From the Arculator reference (work/ref, tools/arc_capture.py: 640 x 512 RGB of MODE 9's 320 x 256),
each frame's palette is found by fit (Push's six scene palettes, src/data/sequence-data.asm), each
pixel's ramp index (1-14) becomes one of 5 levels and the ball's white (15) stays white; the levels
are drawn as PLAN.md's MODE 1 particle: c1/black, c1, c1/c2, c2, c2/c3, c3, the mixes a checker. Text and
images that are not ramp colours are matched to the nearest of the four. Original left, MODE 1 right.
COLOURS (the proposal) is per palette: three of the BBC's eight, the third white for the ball.
"""
import sys

import numpy as np
from PIL import Image

BBC = {'black': (0, 0, 0), 'red': (255, 0, 0), 'green': (0, 255, 0), 'yellow': (255, 255, 0),
       'blue': (0, 0, 255), 'magenta': (255, 0, 255), 'cyan': (0, 255, 255), 'white': (255, 255, 255)}
PAL = {   # Push's palettes, 0x00BBGGRR (sequence-data.asm)
    'red_additive': [0x0, 0x20, 0x40, 0x60, 0x80, 0xa0, 0xc0, 0x20e0, 0x40e0, 0x60e0, 0x80e0, 0xa0e0, 0xc0e0, 0xd0e0, 0xc0e0e0, 0xf0f0f0],
    'red_yellow': [0x0, 0x1080, 0x2080, 0x3080, 0x4080, 0x5080, 0x6080, 0x7080, 0x80a0, 0x90b0, 0xa0c0, 0xb0d0, 0xc0e0, 0xd0f0, 0xe0f0, 0xf0f0f0],
    'green_white': [0x0, 0x8000, 0x108010, 0x208020, 0x308030, 0x408040, 0x509050, 0x60a060, 0x70b070, 0x80c080, 0x90d090, 0xa0e0a0, 0xb0e0b0, 0xc0e0c0, 0xd0e0d0, 0xf0f0f0],
    'red_magenta': [0x0, 0x80, 0x100080, 0x200080, 0x300080, 0x400080, 0x500080, 0x600080, 0x700080, 0x800080, 0x900090, 0x8040a0, 0x7050b0, 0x6060c0, 0x5070d0, 0xf0f0f0],
    'blue_cyan': [0x0, 0xa03000, 0xa04000, 0xa05000, 0xa06000, 0xb07000, 0xb08000, 0xc09000, 0xc0a000, 0xd0b020, 0xd0c040, 0xe0d060, 0xe0e080, 0xf0f0a0, 0xf0f0c0, 0xf0f0f0],
}
COLOURS = {'red_additive': ('red', 'yellow', 'white'), 'red_yellow': ('red', 'yellow', 'white'),
           'green_white': ('green', 'cyan', 'white'), 'red_magenta': ('red', 'magenta', 'white'),
           'blue_cyan': ('blue', 'cyan', 'white')}
LEVELS = [(-1, 0), (0, 0), (0, 1), (1, 1), (1, 2), (2, 2)]   # (even, odd) of c1..c3 per level; -1 black:
# the dimmest is half the particle's pixels lit (Push's resting particles are dark)


def rgb(v):
    return np.array([v & 255, (v >> 8) & 255, (v >> 16) & 255], float)


def mock(path):
    a = np.asarray(Image.open(path).convert('RGB'))[::2, ::2].astype(float)    # 320 x 256
    lit = a.sum(2) > 0
    best = None
    for name, pal in PAL.items():
        cols = np.array([rgb(v) for v in pal])
        d = ((a[lit][:, None, :] - cols[None, 1:, :]) ** 2).sum(2)
        err = d.min(1).mean() if lit.any() else 0
        if best is None or err < best[0]:
            best = (err, name, cols)
    _, name, cols = best
    d = ((a[:, :, None, :] - cols[None, None, 1:, :]) ** 2).sum(3)
    idx = d.argmin(2) + 1
    c = [np.array(BBC[n], float) for n in COLOURS[name]]
    out = np.zeros_like(a)
    ys, xs = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    odd = ((xs + ys) & 1).astype(bool)
    for i in range(1, 16):
        m = lit & (idx == i)
        if i == 15:
            out[m] = c[2]; continue
        lv = LEVELS[min(len(LEVELS) - 1, (i - 1) * len(LEVELS) // 14)]
        for sel, k in ((m & ~odd, lv[0]), (m & odd, lv[1])):
            if k >= 0:
                out[sel] = c[k]
    return a.astype(np.uint8), out.astype(np.uint8), name, best[0]


def main():
    opts = {k[2:].split('=')[0]: k.split('=', 1)[1] for k in sys.argv[1:] if k.startswith('--') and '=' in k}
    fields = [int(f) for f in opts.get('fields', '1262,3262,4462,5862,7062,7662,8662,9462,9862,10862,11262,11662').split(',')]
    rows = []
    for f in fields:
        o, m, name, err = mock(f'work/ref/f{f:06d}.png')
        print(f'f{f:06d}: {name} (fit {err:.0f})')
        rows.append(np.concatenate([o, np.full((256, 4, 3), 80, np.uint8), m], 1))
        rows.append(np.full((4, rows[-1].shape[1], 3), 80, np.uint8))
    sheet = np.concatenate(rows, 0)
    Image.fromarray(sheet).save(opts.get('out', 'work/mock_mode1.png'))


if __name__ == '__main__':
    main()
