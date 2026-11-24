"""rec.py - load and summarise a recording of the original Push (tools/arc_record.py).

    python tools/rec.py [work/rec] [--every=1]     # the demo as segments: layers, Minsky, palette, ball

load(dir) -> dict of arrays, one row per field (from launch): vsync, frame (u32); tick_fns,
draw_fns (4 x u32: names via the link map); ball (8 x i32, 16.16: next, x, y, vx, vy, ix, iy, r);
coll (3 x i32: x, y, radius); gtotal; gloop (factor, maxpush); minsky (decoded: rotation, expansion
as signed shifts, 0 = off); grid (490 x 6 x i32: x, y, colour, -, xorig, yorig); dfirst; dave
(500 x 8 x i32); force (2 x i32); emit_p; emit (10 x i32); pal_p; lerped (16 x u32); text (3 x i32);
static; rnd. Plus 'first' (the demo's first field: frame counter > 0) and 'verts' (the logo sets).
"""
import glob
import os
import re
import sys

import numpy as np

MAP = r'D:\bitshifters\push\build\linker.txt'


def symbols():
    out = {}
    for line in open(MAP, encoding='latin1'):
        m = re.match(r'\s+0x([0-9a-f]+) (\w+): local (abs|reloc)', line)
        if m:
            out.setdefault(int(m.group(1), 16), m.group(2))
    return out


def decode_minsky(words):
    """the two pairs of ARM instructions poked into particle_grid_tick_all_dave_*_code -> shifts"""
    def one(w, pos, neg):
        w = int(w)
        op = (w >> 21) & 15
        if op == 13:                      # MOV: off
            return 0
        sh = (w >> 7) & 31
        return sh if op == pos else -sh
    r = one(words[0], 2, 4)               # SUB r8, r8, r9 asr k: rotate left (+); ADD: right (-)
    e = one(words[2], 4, 2)               # ADD r8, r8, r8 asr k: expand (+); SUB: contract (-)
    return r, e


def load(d='work/rec'):
    parts = [np.load(p) for p in sorted(glob.glob(os.path.join(d, 'chunk_*.npz')))]
    keys = [k for k in parts[0].files if k != 'first']
    raw = {k: np.concatenate([p[k] for p in parts]) for k in keys}
    out = {}
    u32 = lambda a: a.view('<u4'); i32 = lambda a: a.view('<i4')
    out['vsync'] = u32(raw['vsync']).ravel(); out['frame'] = u32(raw['frame']).ravel()
    out['tick_fns'] = u32(raw['tick_fns']); out['draw_fns'] = u32(raw['draw_fns'])
    out['ball'] = i32(raw['ball']); out['coll'] = i32(raw['coll']); out['gtotal'] = u32(raw['gtotal']).ravel()
    out['gloop'] = i32(raw['gloop'])
    mw = u32(raw['minsky'])
    out['minsky'] = np.array([decode_minsky(w) for w in mw])
    out['grid'] = i32(raw['grid']).reshape(len(mw), 490, 6)
    out['dfirst'] = u32(raw['dfirst']).ravel(); out['dave'] = i32(raw['dave']).reshape(len(mw), 500, 8)
    out['force'] = i32(raw['force']); out['emit_p'] = u32(raw['emit_p']).ravel(); out['emit'] = i32(raw['emit'])
    out['pal_p'] = u32(raw['pal_p']).ravel(); out['lerped'] = u32(raw['lerped'])
    out['text'] = i32(raw['text']); out['static'] = u32(raw['static']).ravel(); out['rnd'] = u32(raw['rnd']).ravel()
    out['first'] = int(np.argmax(out['frame'] > 0))
    v = os.path.join(d, 'verts.npz')
    if os.path.exists(v):
        out['verts'] = dict(np.load(v))
    return out


def main():
    d = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'work/rec'
    r = load(d)
    sym = symbols()
    name = lambda a: sym.get(int(a), f'&{int(a):X}') if a else '-'
    f0 = r['first']
    print(f'{len(r["vsync"])} fields; the demo from field {f0} (frame 1); last frame {r["frame"][-1]}')
    prev = None
    for f in range(f0, len(r['vsync'])):
        key = (tuple(r['tick_fns'][f]), tuple(r['draw_fns'][f]), tuple(r['minsky'][f]), int(r['pal_p'][f]),
               int(r['text'][f][0]), int(r['static'][f]), int(r['emit_p'][f]))
        if key != prev:
            t = (f - f0) / 50
            b = r['ball'][f] / 65536
            layers = ' | '.join(f'{name(a)}/{name(b_)}' for a, b_ in zip(r['tick_fns'][f], r['draw_fns'][f]) if a or b_)
            print(f'{t:7.2f} s f{f:5d}: rot {r["minsky"][f][0]:3d} exp {r["minsky"][f][1]:3d} pal {name(r["pal_p"][f])} '
                  f'text {r["text"][f][0]} static {name(r["static"][f])} emit {name(r["emit_p"][f])} '
                  f'ball ({b[1]:.0f},{b[2]:.0f}) r {b[7]:.1f} grid {r["gtotal"][f]}')
            print(f'           {layers}')
            prev = key


if __name__ == '__main__':
    main()
