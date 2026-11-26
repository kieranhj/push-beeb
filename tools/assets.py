"""assets.py - Push's greets screens and credits text for the host (PLAN.md step 4; the brief).

    python tools/assets.py          # -> build/GREETS1, GREETS2, TEXTS, build/assets_host.6502

GREETS1/2 (sideways banks 5 and 6 at &8000): Push's own 1 bpp art (data/gfx/greetz_1_alt.png,
greetz_2_alt.png, white on black - what its greetz1/2 are made from), as runs of the MODE 1 screen
bytes (colour 3): runs [address - 1 hi, lo, n] then n bytes (n <= 32; a gap of up to 2 black bytes
carried inside a run), a 0 the end. 78% of each screen is black: the host XORs a page in or out a slice a frame under the
particles (decision 20), where a nibble map took 13 fields a buffer to expand.

TEXTS (bank 5 at &A800): the credits (Push's text 5 'code', 6 'music', 7 'presented at Revision
2024'), cut from the reference capture (work/ref) where Push holds them still (y -110): a pixel is
text where it is white in 90% of those frames, which drops the particles passing over. Each is a
block of MODE 1 bytes (colour 3), its byte columns and rows, and its top row's offset from the y
Push draws it at (the host: top = 128 - y + offset).
"""
import os

import numpy as np
from PIL import Image

PUSH = r'D:\bitshifters\push\data\gfx'
FIRST = 124                       # the recording's first frame (field)
TEXT_FRAMES = {5: range(4870, 5040, 4), 6: range(5160, 5340, 4), 7: range(5400, 5530, 4)}
TEXT_Y = -110


def mk(k):
    return (1 << (7 - k)) | (1 << (3 - k))


def nibble_map(path):
    a = np.asarray(Image.open(path).convert('L')) > 127          # 256 x 320
    out = bytearray(10240)
    for o in range(20480):
        row, rem = divmod(o, 640)
        col, line = divmod(rem, 8)
        y = row * 8 + line
        n = 0
        for k in range(4):
            if a[y, col * 4 + k]:
                n |= 8 >> k
        out[o >> 1] |= n << 4 if o % 2 == 0 else n
    return bytes(out)


def screen_bytes(path):
    """the MODE 1 screen (20,480 bytes from &3000) of a 1 bpp 320 x 256 picture, white -> colour 3"""
    a = np.asarray(Image.open(path).convert('L')) > 127          # 256 x 320
    out = bytearray(20480)
    for o in range(20480):
        row, rem = divmod(o, 640)
        col, line = divmod(rem, 8)
        y = row * 8 + line
        out[o] = sum(mk(k) for k in range(4) if a[y, col * 4 + k])
    return bytes(out)


RUNMAX = 32                       # bytes a run at most (the host's idle work takes two at a time)


def runs(scr):
    """scr's lit bytes as runs: [hi, lo, n] (the run's screen address less 1: the host's abs,Y base
    for Y = n .. 1) then its n bytes; a gap of up to 2 black bytes carried inside a run; hi 0 ends"""
    out, i, n = bytearray(), 0, len(scr)
    while True:
        while i < n and scr[i] == 0:
            i += 1
        if i >= n:
            break
        k = i
        while k < n and k - i < RUNMAX:
            if scr[k]:
                k += 1
                continue
            g = k                                  # a gap: carried if short and the run goes on
            while g < n and not scr[g] and g - k < 3:
                g += 1
            if g < n and scr[g] and g - k <= 2 and g - i < RUNMAX:
                k = g
                continue
            break
        base = 0x3000 + i - 1
        out += bytes([base >> 8, base & 255, k - i]) + scr[i:k]
        i = k
    return bytes(out + bytes([0]))


def unruns(z):
    """runs() back to the screen (the check)"""
    scr, p = bytearray(20480), 0
    while z[p]:
        d = (z[p] << 8 | z[p + 1]) + 1 - 0x3000
        ln = z[p + 2]
        scr[d:d + ln] = z[p + 3:p + 3 + ln]
        p += 3 + ln
    return bytes(scr)


def text_mask(frames):
    acc = None
    for k in frames:
        a = np.asarray(Image.open(f'work/ref/f{FIRST + 2 * k:06d}.png').convert('RGB'))[::2, ::2]
        w = (a.min(2) > 200).astype(int)
        acc = w if acc is None else acc + w
    m = acc >= 0.9 * len(frames)
    m[:180] = False                                              # (the text is low on the screen)
    ys, xs = np.where(m)
    return m, ys.min(), ys.max(), xs.min(), xs.max()


def main():
    os.makedirs('build', exist_ok=True)
    for i in (1, 2):
        scr = screen_bytes(os.path.join(PUSH, f'greetz_{i}_alt.png'))
        z = runs(scr)
        assert unruns(z) == scr, f'greets {i}: the runs do not give the screen back'
        assert len(z) <= 10240, f'greets {i}: {len(z)} bytes overrun the slot'
        open(f'build/GREETS{i}', 'wb').write(z)
        print(f'greets {i}: {len(z)} bytes of runs, {sum(1 for b in scr if b)} lit screen bytes')
    blob = bytearray(); table = []
    for tid, frames in TEXT_FRAMES.items():
        m, y0, y1, x0, x1 = text_mask(frames)
        c0, c1 = x0 // 4, x1 // 4
        for y in range(y0, y1 + 1):
            for c in range(c0, c1 + 1):
                v = 0
                for k in range(4):
                    if m[y, c * 4 + k]:
                        v |= mk(k)
                blob.append(v)
        top = y0 - (128 - TEXT_Y)
        table.append((tid, len(blob) - (y1 - y0 + 1) * (c1 - c0 + 1), c0, c1 - c0 + 1, y1 - y0 + 1, top))
        print(f'text {tid}: {x1 - x0 + 1} x {y1 - y0 + 1} px at x {x0}, top {top:+d} from y')
    open('build/TEXTS', 'wb').write(bytes(blob))
    lines = ['\\ generated by tools/assets.py - do not edit', '.TEXT_OFS']
    for tid in range(8):
        t = [t for t in table if t[0] == tid]
        lines.append(f'    EQUW &A800 + {t[0][1]}' if t else '    EQUW 0')
    for name, i in (('TEXT_COL', 2), ('TEXT_W', 3), ('TEXT_H', 4), ('TEXT_TOP', 5)):
        lines.append(f'.{name}')
        vals = []
        for tid in range(8):
            t = [t for t in table if t[0] == tid]
            vals.append(str(t[0][i] & 255) if t else '0')
        lines.append('    EQUB ' + ', '.join(vals))
    lines.append('.NIB')
    lines.append('    EQUB ' + ', '.join(str(sum(mk(k) for k in range(4) if n & (8 >> k))) for n in range(16)))
    open('build/assets_host.6502', 'w').write('\n'.join(lines) + '\n')
    print(f'texts {len(blob)} bytes')


if __name__ == '__main__':
    main()
