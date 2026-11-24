"""compare_ref.py - the BBC's frames (tools/shots.mjs, work/bbc) beside Push's (work/ref), one row each.

    python tools/compare_ref.py --frames=25,250,1000 [--first=124] [--out=work/compare.png]

Track frame k is Push's field first + 2k (the A5000 recording's first frame: field 124). The BBC
screenshot is cropped to its 320 x 256 display (jsbeeb draws borders) and both are shown at 320 x 256.
"""
import sys

import numpy as np
from PIL import Image


def bbc_display(path):
    a = np.asarray(Image.open(path).convert('RGB'))
    lit = a.sum(2) > 0
    # jsbeeb's frame: the display is the screen's middle; take the mode's area by its proportions
    h, w = a.shape[:2]
    # MODE 1 at 1024 x 625: 640 x 512 active, centred (measured from the screenshots' borders)
    top, left = (h - 512) // 2, (w - 640) // 2
    return Image.fromarray(a[top:top + 512, left:left + 640]).resize((320, 256), Image.NEAREST)


def main():
    opts = {k[2:].split('=')[0]: k.split('=', 1)[1] for k in sys.argv[1:] if k.startswith('--') and '=' in k}
    frames = [int(f) for f in opts.get('frames', '25').split(',')]
    first = int(opts.get('first', 124))
    rows = []
    for k in frames:
        ref = Image.open(f'work/ref/f{first + 2 * k:06d}.png').convert('RGB').resize((320, 256), Image.NEAREST)
        bbc = bbc_display(f'work/bbc/k{k:05d}.png')
        row = np.concatenate([np.asarray(ref), np.full((256, 4, 3), 90, np.uint8), np.asarray(bbc)], 1)
        rows += [row, np.full((4, row.shape[1], 3), 90, np.uint8)]
    Image.fromarray(np.concatenate(rows)).save(opts.get('out', 'work/compare.png'))


if __name__ == '__main__':
    main()
