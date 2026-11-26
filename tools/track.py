"""track.py - the baked choreography: Push's recording (work/rec) as a per-25 Hz-frame track for the
co-processor (PLAN.md step 3).

    python tools/track.py [work/rec] [--out=build/track.bin]    # writes it, prints its size

Frame k is Push's field first + 2k (Push has ticked twice). Per frame, from Push's own variables:
  ball      x, y (s10.6), r (1/8 px)          the_ball_block
  collider  x, y (s10.6), r (1/4 px)          particle_grid_collider_pos/radius (linked to the
                                              ball in most scenes, hovering in the greets)
  minsky    rotation and expansion shifts      (signed; 0 off) -> the global angle and scale
  palette   id (PALETTES: the named one, or for Push's lerped palette the named one nearest its
            contents - no fades, so a lerp snaps about half way; TAKEN, docs/decisions.md)
  mode      bit 0 grid, 1 free particles, 2 text, 3 greets 1, 4 greets 2 (the layers)
  text      id (5 code, 6 music, 7 revision), y (px)
  emitter   config (3 on the ball, 4 greets rain, 6 wind tunnel; 0 none) and the constant force
            (the 6502 runs the emitters itself: TAKEN)
  total     grid particles
Shape events (grid): at a grid scene's first frame, and where most origins jump (Push's morphs:
add_verts, make_* with flag 1): the origins as polar (r px, theta - the frame's global angle,
16-bit) for the particles, and how they start: 0 kept where they are (a morph: d = p - o_new),
1 reset (at the origins), 2 all at a point (x, y). Push's grid has 500 in the fire spiral; the
recording and the track hold 490 (TAKEN: 10 fewer).

Encoding (build/track.bin): a header, the shape table, then a frame stream: a flags byte per frame,
each set bit followed by its field (FLAG_*): ball/collider positions as signed-byte deltas in
1/16 px when they fit, else absolute s10.6. decode() reads it back; tools/model.py --track runs from
it, which is the check.
"""
import math
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rec as R     # noqa: E402

FP = 65536.0
PALETTES = ['seq_palette_all_black', 'seq_palette_green_white_ramp', 'seq_palette_red_magenta_ramp',
            'seq_palette_red_additive', 'seq_palette_blue_cyan_ramp', 'seq_palette_red_yellow']
PAL_RGB = {   # sequence-data.asm, 0x00BBGGRR, entries 1-14
    'seq_palette_all_black': [0] * 14,
    'seq_palette_green_white_ramp': [0x8000, 0x108010, 0x208020, 0x308030, 0x408040, 0x509050, 0x60a060, 0x70b070, 0x80c080, 0x90d090, 0xa0e0a0, 0xb0e0b0, 0xc0e0c0, 0xd0e0d0],
    'seq_palette_red_magenta_ramp': [0x80, 0x100080, 0x200080, 0x300080, 0x400080, 0x500080, 0x600080, 0x700080, 0x800080, 0x900090, 0x8040a0, 0x7050b0, 0x6060c0, 0x5070d0],
    'seq_palette_red_additive': [0x20, 0x40, 0x60, 0x80, 0xa0, 0xc0, 0x20e0, 0x40e0, 0x60e0, 0x80e0, 0xa0e0, 0xc0e0, 0xd0e0, 0xc0e0e0],
    'seq_palette_blue_cyan_ramp': [0xa03000, 0xa04000, 0xa05000, 0xa06000, 0xb07000, 0xb08000, 0xc09000, 0xc0a000, 0xd0b020, 0xd0c040, 0xe0d060, 0xe0e080, 0xf0f0a0, 0xf0f0c0],
    'seq_palette_red_yellow': [0x1080, 0x2080, 0x3080, 0x4080, 0x5080, 0x6080, 0x7080, 0x80a0, 0x90b0, 0xa0c0, 0xb0d0, 0xc0e0, 0xd0f0, 0xe0f0],
}
F_BALL, F_BALLABS, F_COLL, F_COLLABS, F_RADII, F_MINSKY, F_STATE, F_SHAPE = (1 << i for i in range(8))
MODE_GRID, MODE_FREE, MODE_TEXT, MODE_G1, MODE_G2 = (1 << i for i in range(5))


def rgb(v):
    return np.array([v & 255, (v >> 8) & 255, (v >> 16) & 255], float)


# the end's fade to black (Push lerps red-magenta down to black): steps of the stock palette, the
# brightest colours going first (host.6502 PALC 6-9), chosen by how far the lerp has gone
# (decisions.md 18: the end only - decision 1's snap stays for Push's two other fades to black, at
# k 1566 and 4260; FADE_FROM = 0 steps those too)
FADE = {'seq_palette_red_magenta_ramp': [(0.85, 6), (0.65, 7), (0.45, 8), (0.25, 9)]}
FADE_FROM = 5500


def palette_id(name, lerped, fade=True):
    if name != 'seq_palette_lerped':
        return PALETTES.index(name)
    got = np.array([rgb(int(v)) for v in lerped[1:15]])
    for p, steps in FADE.items() if fade else ():   # a fade: got = t x the palette (t < 1)
        src = np.array([rgb(v) for v in PAL_RGB[p]], float)
        t = (got * src).sum() / (src * src).sum()
        if t < 0.95 and ((got - t * src) ** 2).sum() < 0.02 * (src * src).sum():
            return next((i for lim, i in steps if t >= lim), 0)
    errs = [((got - np.array([rgb(v) for v in PAL_RGB[p]])) ** 2).sum() for p in PALETTES]
    return int(np.argmin(errs))


def q(v):
    """px -> s10.6, clamped to its range (+-512 px: far off screen either way)"""
    return max(-32764, min(32764, int(round(v * 64)))) & ~3


def frames(r):
    """per 25 Hz frame: a dict of the track's values (the truth decode() must give back)"""
    sym = R.symbols(); byname = {v: k for k, v in sym.items()}
    a = lambda n: byname[n]
    f0 = r['first']
    A = 0.0; s = 1.0
    out = []
    prev_o = None
    for k in range((len(r['vsync']) - f0) // 2):
        f = f0 + 2 * k
        tick, draw = list(r['tick_fns'][f]), list(r['draw_fns'][f])
        mode = 0
        if a('particle_grid_tick_all_dave_equation') in tick: mode |= MODE_GRID
        if a('particle_dave_tick_all') in tick: mode |= MODE_FREE
        if a('bits_draw_text') in draw: mode |= MODE_TEXT
        if a('static_copy_screen') in draw:
            mode |= MODE_G1 if int(r['static'][f]) == a('greetz1_mode9_no_adr') else MODE_G2
        rot, exp_ = (int(v) for v in r['minsky'][f])
        b = r['ball'][f] / FP; c = r['coll'][f] / FP
        emit_p = int(r['emit_p'][f])
        emitter = 0
        for n in (3, 4, 6):
            if emit_p == a(f'math_emitter_config_{n}'):
                emitter = n
        fr = dict(k=k, field=f, mode=mode, rot=rot, exp=exp_,
                  ball=(q(b[1]), q(b[2])), ballr=int(round(b[7] * 8)),
                  coll=(q(c[0]), q(c[1])), collr=int(round(c[2] * 4)),
                  pal=palette_id(sym.get(int(r['pal_p'][f]), '?'), r['lerped'][f], k >= FADE_FROM),
                  text=int(r['text'][f][0]) if mode & MODE_TEXT else 0,
                  texty=int(round(r['text'][f][2] / FP)) if mode & MODE_TEXT else 0,
                  emitter=emitter if mode & MODE_FREE else 0,
                  force=(int(round(r['force'][f][0] / FP * 4096)), int(round(r['force'][f][1] / FP * 4096))),
                  total=int(r['gtotal'][f]) if mode & MODE_GRID else 0, shape=None)
        # the global angle and scale: Push's two ticks to this frame
        for _ in range(2):
            if rot:
                A += math.copysign(2.0 ** -abs(rot), rot)
            if exp_:
                s *= 1 + math.copysign(2.0 ** -abs(exp_), exp_)
        fr['A'] = A; fr['s'] = s
        if mode & MODE_GRID:
            o = r['grid'][f, :fr['total'], 4:6] / FP
            jump = prev_o is None or len(prev_o) != len(o) or (np.hypot(*(prev_o - o).T) > 2).sum() > 100
            if jump:
                rad = np.hypot(o[:, 0], o[:, 1]) / s
                th = (np.arctan2(o[:, 1], o[:, 0]) - A) / (2 * math.pi) * 65536 % 65536
                fr['shape'] = (np.round(rad).astype(int), np.round(th).astype(int) & 0xFFFF)
                p = r['grid'][f, :fr['total'], 0:2] / FP
                # how its particles start: at their origins, all at one point, or where they are
                if np.median(np.hypot(*(p - o).T)) < 3:
                    fr['start'] = (1, 0, 0)
                elif np.hypot(*(p - p.mean(0)).T).max() < 8:
                    fr['start'] = (2, q(p.mean(0)[0]), q(p.mean(0)[1]))
                else:
                    fr['start'] = (0, 0, 0)
            prev_o = o
        else:
            prev_o = None
        out.append(fr)
    # a lerp's snap can land on a third palette for a frame where two ends nearly tie (the
    # opening's black to green went red-magenta at k 66 - KC 2026-11-25: "sometimes the first
    # frame is red"): a palette held under 3 frames takes the one after it
    i = 0
    while i < len(out):
        j = i
        while j + 1 < len(out) and out[j + 1]['pal'] == out[i]['pal']:
            j += 1
        if 0 < i and j + 1 < len(out) and j - i + 1 < 3 and out[i]['pal'] < len(PALETTES):
            for f in out[i:j + 1]:
                f['pal'] = out[j + 1]['pal']
        i = j + 1
    return out


# ---- per-scene particle counts (docs/decisions.md 14, TAKEN; KC 2026-11-25: "the more realistic
# particle counts for the heaviest scenes first"; "the opening grid needs to read like a grid ...
# the spiral has irregular gaps in it? just space them more apart").
# The shapes Push makes with a routine (particle_grid.asm: make_circle, make_spiral, make_circles,
# make; sequence-data.asm's calls) are made again by the same routine with coarser parameters at
# the same size (COARSE), paired index to index as Push's morphs are. Each is placed with the
# similarity that takes Push's own call onto the recorded shape (checked: within 0.6 px median 0.3).
# The vertex shapes (the PUSH logo, the credits) keep an even subset: farthest-point sampling,
# over all a chain's shapes at once where they morph into each other (THIN, by the chain's first
# shape event), or per shape where a made shape morphs into one (the logo, paired by rank).
# --counts=push builds Push's counts.
TAU = 2 * math.pi


# Greets 2 is wiped off (XORed out, decision 20) before the credits, not over them (KC 2026-11-26,
# decision 22): Push cuts it at k4823, where the credits begin; the track drops it GLEAD frames
# earlier, the wipe's length measured in jsbeeb (tools/shots.mjs).
GLEAD = 24


def greets_lead(frs):
    g2 = [bool(f['mode'] & MODE_G2) for f in frs]
    for i, f in enumerate(frs):
        if g2[i] and not all(g2[i + 1:i + 1 + GLEAD]):       # it ends within GLEAD frames
            f['mode'] &= ~MODE_G2
    return frs


def make_circle(R, S):           # rows top down, x_offset = circledat's (floor sqrt((R + 0.5)^2 - y^2))
    pts = []
    for j in range(2 * R + 1):
        y = R - j; xo = int(math.sqrt((R + 0.5) ** 2 - y * y))
        pts += [(-xo * S + i * S, y * S) for i in range(2 * xo + 1)]
    return np.array(pts, float)


def make_spiral(n, da, r0, dr):  # x = r sin a, y = r cos a; a in brads (256 a turn)
    i = np.arange(n); a = i * da / 256 * TAU; r = r0 + i * dr
    return np.c_[r * np.sin(a), r * np.cos(a)]


def make_circles(n, per, r0, dr):
    i = np.arange(n); a = (i % per) / per * TAU; r = r0 + (i // per) * dr
    return np.c_[r * np.sin(a), r * np.cos(a)]


def make_grid(W, H, x0, y0, sx, sy):
    return np.array([(x0 + i * sx, y0 + j * sy) for j in range(H) for i in range(W)], float)


# shape event: (Push's call, the coarse call)
COARSE = {
    0: (make_circle(12, 12), make_circle(8, 18)),                                 # the opening: 225
    2: (make_spiral(500, 4, 1, 0.3), make_spiral(290, 4 * 500 / 290, 1, 0.3 * 500 / 290)),
    3: (make_circle(12, 12), make_circle(7, 144 / 7)),                            # the chain: 177, then 176, 168
    # the star: its rays read as lines while a ray's points are closer than the rays (Push: 6 px
    # against 14 at r 60), so fewer rays (16) with their rings closer (10.8 px), out to Push's 112
    4: (make_circles(490, 26, 4, 6), make_circles(176, 16, 4, 10.8)),
    # a spiral reads while its points are closer along the arm than the arms are apart: Push's
    # radius (147.7) in 5.8 turns (Push: 7.7), ~15 px along against ~25 between (the first spiral,
    # 290 points, keeps Push's turns)
    5: (make_spiral(490, 4, 1, 0.3), make_spiral(176, 5.8 * 256 / 176, 1, 146.7 / 175)),
    6: (make_grid(24, 20, -137.5, -104.5, 11, 11), make_grid(14, 12, -137.5, -104.5, 253 / 13, 209 / 11)),
}
LOGO = {1: 225}                      # the PUSH logo (vertices) after the coarse opening: n
THIN = {7: 0.35, 8: 0.5}
EMIT = {3: 0.45, 4: 0.5, 6: 0.38}     # the emitters (configs): the fraction of Push's spawns kept
BALL = 0.8                           # the drawn ball's radius x this (decisions.md 15)
COLL = 0.8                           # the collider's (its push) radius x this (decisions.md 16)
# shape events drawn smaller than Push's (decisions.md 17; KC: "make the first grid smaller, same
# number of particles just a bit tighter spacing ... wherever that same grid is reused"; "the final
# scale on kieran, rhino and the revision logo a bit smaller so the particles are closer together")
SCALE = {0: 0.85, 3: 0.85,           # the opening grid (make_circle) and its return
         7: 0.85, 8: 0.85, 9: 0.85}  # the credits: Kieran, Rhino, the Revision logo


def shape_xy(f):
    rad, th = f['shape']; a = th / 65536 * TAU
    return np.c_[rad * np.cos(a), rad * np.sin(a)][:f['total']]


def joint_subset(Ps, n):
    def spacing(P):
        dd = np.hypot(*(P[:, None] - P[None]).transpose(2, 0, 1)); np.fill_diagonal(dd, 1e9)
        return np.median(dd.min(1))
    sc = [spacing(P) for P in Ps]
    dist = lambda i: np.min([np.hypot(*(P - P[i]).T) / s for P, s in zip(Ps, sc)], 0)
    keep = [0]; d = dist(0)
    while len(keep) < n:
        i = int(np.argmax(d)); keep.append(i); d = np.minimum(d, dist(i))
    return np.array(sorted(keep))


def thin(frs, table):
    ev = [f for f in frs if f['shape'] is not None]
    for e, (full, coarse) in COARSE.items():
        f = ev[e]; rad, th = f['shape']
        N = min(f['total'], len(full), len(rad))
        z = (rad * np.exp(1j * th / 65536 * TAU))[:N]; g = full[:N, 0] + 1j * full[:N, 1]
        c = (z * np.conj(g)).sum() / (abs(g) ** 2).sum()
        assert np.percentile(abs(z - c * g), 99) < 1.5, f'shape event {e} is not the call COARSE names'
        zc = c * SCALE.get(e, 1) * (coarse[:, 0] + 1j * coarse[:, 1])
        f['shape'] = (np.round(abs(zc)).astype(int), np.round(np.angle(zc) / TAU * 65536).astype(int) & 0xFFFF)
        f['total_n'] = len(coarse)
    for e, n in LOGO.items():
        f = ev[e]; rad, th = f['shape']
        keep = joint_subset([shape_xy(f)], n)
        f['shape'] = (rad[keep], th[keep]); f['total_n'] = n
    for e, k in SCALE.items():
        if e not in COARSE:
            f = ev[e]; rad, th = f['shape']
            f['shape'] = (np.round(rad * k).astype(int), th)
    chain, chains = None, {}
    for e, f in enumerate(ev):
        if f['start'][0] != 0 or chain is None:
            chain = e
        chains.setdefault(chain, []).append(e)
    for c, es in chains.items():
        if c not in table:
            continue
        N = min(ev[e]['total'] for e in es)
        keep = joint_subset([shape_xy(ev[e])[:N] for e in es], int(round(table[c] * N)))
        for e in es:
            f = ev[e]; rad, th = f['shape']
            f['shape'] = (rad[keep], th[keep])
            f['total_n'] = len(keep)
    n = None                          # the chain's n on its frames' total
    for f in frs:
        f['ballr'] = int(round(f['ballr'] * BALL)); f['collr'] = int(round(f['collr'] * COLL))
        if f['shape'] is not None:
            n = f.get('total_n')
        if f['total'] and n is not None:
            f['total'] = n
    return frs


def encode(frs, chunk=0):
    """chunk: restart the deltas every `chunk` frames (each chunk decodes on its own); returns
    (shapes, body) or, with chunk, (shapes, [chunk bodies])"""
    shapes = []; body = bytearray(); chunks = []
    prev = dict(ball=None, coll=None, ballr=None, collr=None, rot=None, exp=None, state=None)
    for fr in frs:
        if chunk and fr['k'] % chunk == 0:
            if fr['k']:
                chunks.append(bytes(body)); body = bytearray()
            prev = dict(ball=None, coll=None, ballr=None, collr=None, rot=None, exp=None, state=None)
        flags = 0; fields = bytearray()
        for key, fd, fa in (('ball', F_BALL, F_BALLABS), ('coll', F_COLL, F_COLLABS)):
            v = fr[key]; p = prev[key]
            if p != v:
                dx, dy = ((v[0] - p[0]) / 4, (v[1] - p[1]) / 4) if p else (999, 999)
                if p and dx == int(dx) and dy == int(dy) and -128 <= dx < 128 and -128 <= dy < 128:
                    flags |= fd; fields += struct.pack('<bb', int(dx), int(dy))
                    v = (p[0] + int(dx) * 4, p[1] + int(dy) * 4)
                else:
                    flags |= fa; fields += struct.pack('<hh', *v)
                prev[key] = v
        if (fr['ballr'], fr['collr']) != (prev['ballr'], prev['collr']):
            flags |= F_RADII; fields += struct.pack('<BB', min(255, fr['ballr']), min(255, fr['collr']))
            prev['ballr'], prev['collr'] = fr['ballr'], fr['collr']
        if (fr['rot'], fr['exp']) != (prev['rot'], prev['exp']):
            flags |= F_MINSKY; fields += struct.pack('<bb', fr['rot'], fr['exp'])
            prev['rot'], prev['exp'] = fr['rot'], fr['exp']
        st = (fr['mode'], fr['pal'], fr['text'], fr['texty'], fr['emitter'], fr['force'], fr['total'])
        if st != prev['state']:
            flags |= F_STATE
            # the text's y as -y (unsigned): Push's text is only ever at y -110 to -139 (its slide in)
            fields += struct.pack('<BBBBBhhH', fr['mode'], fr['pal'], fr['text'], max(0, min(255, -fr['texty'])),
                                  fr['emitter'], fr['force'][0], fr['force'][1], fr['total'])
            prev['state'] = st
        if fr['shape'] is not None:
            flags |= F_SHAPE; fields += struct.pack('<BBhh', len(shapes), *fr['start']); shapes.append(fr['shape'])
        body += bytes([flags]) + fields
    if chunk:
        chunks.append(bytes(body))
        return shapes, chunks
    sh = bytearray(struct.pack('<B', len(shapes)))
    for rr, th in shapes:
        sh += struct.pack('<H', len(rr)) + bytes(np.clip(rr, 0, 255).astype(np.uint8)) \
            + bytes((th & 255).astype(np.uint8)) + bytes((th >> 8).astype(np.uint8))
    return bytes(sh), bytes(body)


def zx02(data, name):
    """ZX02-pack (the kit's depacker reads its default format)"""
    import subprocess
    exe = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..', 'linear-roto', 'bin', 'zx02.exe')
    src = os.path.join('build', 'zx', name + '.bin'); dst = src[:-4] + '.zx02'
    os.makedirs(os.path.dirname(src), exist_ok=True)
    open(src, 'wb').write(data)
    subprocess.run([exe, '-f', src, dst], check=True, capture_output=True)
    return open(dst, 'rb').read()


CHUNK = 256


def pack6502(frs, out):
    """build/track_para.6502: the frame chunks and shapes, ZX02, with their index"""
    shapes, chunks = encode(frs, CHUNK)
    lines = ['\\ generated by tools/track.py - do not edit', f'TRACK_FRAMES = {len(frs)}', f'TRACK_CHUNK = {CHUNK}',
             f'TRACK_NCHUNKS = {len(chunks)}', f'TRACK_NSHAPES = {len(shapes)}']
    maxc = max(len(c) for c in chunks)
    lines.append(f'TRACK_CHUNK_MAX = {maxc}')
    packed = 0
    for i, c in enumerate(chunks):
        z = zx02(c, f'chunk{i:02d}'); packed += len(z)
        lines.append(f'.track_chunk{i}'); lines += [f'    EQUB {", ".join(str(b) for b in z[j:j + 24])}' for j in range(0, len(z), 24)]
    # the shapes, unpacked, 1536 bytes each (r, th lo, th hi: 512 each), for host bank 7
    # (build/SHAPES; the host sends one over R2 at its event: docs/audit-speed lever C)
    assert len(shapes) * 1536 <= 16384, 'the shapes overrun bank 7'
    sb = bytearray()
    for rr, th in shapes:
        a = np.zeros(1536, np.uint8); n = len(rr)
        a[:n] = np.clip(rr, 0, 255); a[512:512 + n] = th & 255; a[1024:1024 + n] = th >> 8
        sb += bytes(a)
    open(os.path.join(os.path.dirname(out), 'SHAPES'), 'wb').write(sb)
    lines.append('.track_chunks'); lines += [f'    EQUW track_chunk{i}' for i in range(len(chunks))]
    open(out, 'w').write('\n'.join(lines) + '\n')
    return packed, maxc


def decode(sh, body, nframes):
    i = 0; n = sh[0]; i = 1; shapes = []
    for _ in range(n):
        cnt, = struct.unpack_from('<H', sh, i); i += 2
        rr = np.frombuffer(sh, np.uint8, cnt, i).astype(int); i += cnt
        th = np.frombuffer(sh, np.uint8, cnt, i).astype(int) | (np.frombuffer(sh, np.uint8, cnt, i + cnt).astype(int) << 8)
        i += 2 * cnt; shapes.append((rr, th))
    out = []; j = 0
    cur = dict(ball=(0, 0), coll=(0, 0), ballr=0, collr=0, rot=0, exp=0, mode=0, pal=0, text=0, texty=0,
               emitter=0, force=(0, 0), total=0)
    for k in range(nframes):
        flags = body[j]; j += 1
        cur['shape'] = None
        if flags & F_BALL:
            dx, dy = struct.unpack_from('<bb', body, j); j += 2; cur['ball'] = (cur['ball'][0] + dx * 4, cur['ball'][1] + dy * 4)
        if flags & F_BALLABS:
            cur['ball'] = struct.unpack_from('<hh', body, j); j += 4
        if flags & F_COLL:
            dx, dy = struct.unpack_from('<bb', body, j); j += 2; cur['coll'] = (cur['coll'][0] + dx * 4, cur['coll'][1] + dy * 4)
        if flags & F_COLLABS:
            cur['coll'] = struct.unpack_from('<hh', body, j); j += 4
        if flags & F_RADII:
            cur['ballr'], cur['collr'] = struct.unpack_from('<BB', body, j); j += 2
        if flags & F_MINSKY:
            cur['rot'], cur['exp'] = struct.unpack_from('<bb', body, j); j += 2
        if flags & F_STATE:
            (cur['mode'], cur['pal'], cur['text'], cur['texty'], cur['emitter'], fx, fy, cur['total']) = \
                struct.unpack_from('<BBBBBhhH', body, j); j += 11; cur['force'] = (fx, fy)
            cur['texty'] = -cur['texty']
        if flags & F_SHAPE:
            n, kind, px, py = struct.unpack_from('<BBhh', body, j); j += 6
            cur['shape'] = shapes[n]; cur['start'] = (kind, px, py)
        out.append(dict(cur))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opts = {k[2:].split('=')[0]: k.split('=', 1)[1] for k in sys.argv[1:] if k.startswith('--') and '=' in k}
    r = R.load(args[0] if args else 'work/rec')
    frs = greets_lead(frames(r))
    push = opts.get('counts') == 'push'
    if not push:
        frs = thin(frs, THIN)
    # the emitters (configs 3, 4, 6 are one scene each): the spawn interval (8.8 ticks) and the
    # pattern's phase step, both / the fraction kept
    em = {} if push else EMIT
    lines = [f'EINT3 = {round(640 / em.get(3, 1))}', f'EINT4 = {round(107 / em.get(4, 1))}',
             f'EINT6 = {round(107 / em.get(6, 1))}', f'ESTEP3 = {round(2086 / em.get(3, 1))}',
             f'ESTEP4 = {round(130 / em.get(4, 1))}']
    open('build/counts.6502', 'w').write(chr(10).join(lines) + chr(10))
    sh, body = encode(frs)
    back = decode(sh, body, len(frs))
    bad = 0
    for a, b in zip(frs, back):
        for key in ('ball', 'coll', 'ballr', 'collr', 'rot', 'exp', 'mode', 'pal', 'text', 'emitter', 'total'):
            va, vb = a[key], b[key]
            if key in ('ball', 'coll'):
                if max(abs(va[0] - vb[0]), abs(va[1] - vb[1])) > 2:
                    bad += 1
            elif key == 'ballr' or key == 'collr':
                if min(255, va) != vb:
                    bad += 1
            elif va != vb:
                bad += 1
    packed, maxc = pack6502(frs, 'build/track_para.6502')
    print(f'for the co-processor: {packed} bytes ZX02 ({CHUNK}-frame chunks, the largest {maxc} unpacked)')
    out = opts.get('out', 'build/track.bin')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(struct.pack('<HH', len(frs), len(sh)) + sh + body)
    print(f'{len(frs)} frames; shapes {sh[0]} ({len(sh)} bytes), stream {len(body)} bytes '
          f'({len(body) / len(frs):.2f} a frame); round trip: {bad} fields off')
    import collections
    print('palettes:', collections.Counter((PALETTES[f['pal']] if f['pal'] < len(PALETTES) else f'fade{f["pal"]}').replace('seq_palette_', '') for f in frs))


if __name__ == '__main__':
    main()
