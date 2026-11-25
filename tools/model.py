"""model.py - the 6502 grid engine's design (PLAN.md), at 25 Hz in its own numbers, scored against the
original Push's recorded particles (tools/arc_record.py, work/rec). PLAN.md step 2.

    python tools/model.py [work/rec] [--variant=fixed|float] [--decay=alt|every|tail|steps] [--snap=PX] [--track]
    (--track: origins, ball, collider and shapes from tools/track.py's encoding alone - its check)

Per 25 Hz frame k (Push's fields first + 2k, where Push has ticked twice):
  origins   polar (r, theta0) and a global angle A and scale s: A and s advance by Push's Minsky
            shifts for its two ticks (rotation 2^-k rad a tick, left +; expansion x (1 + 2^-k));
            a particle's (r, theta0) is (re)taken from Push's recorded origin when the model's is
            more than 1.5 px off it - at a shape change, or drift (the report counts both).
  push      at the recorded collider (Push's ball, linked) and radius: p = o + d, e = c - p; inside R
            d -= e * maxpush (1 - |e| / R) (Push's Dave equation, once a 25 Hz frame)
  decay     d *= 0.99^2 a frame ('every'); or d -= d/32 + d/128 (0.9609 = 0.99^4) on the
            particle's alternate frames ('alt'); 'fixed' snaps |d| < 1 px home
  numbers   'fixed': positions s10.6 (1/64 px), r s whole px, theta 16 bits, sin x 127 (1024 a turn),
            the push factor x 64 from the 64 x 64 table - as src/para.6502; 'float': the same
            algorithm in doubles (separates the 25 Hz approximation from the arithmetic)
Report per scene: particles' distance from Push's (px): median, 95th, max; and the resyncs.
"""
import math
import sys

import numpy as np

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import rec as R     # noqa: E402

FP = 65536.0
SNAP = 1.0      # px: |d| below it snaps home (--snap)
DF = {n: round(256 * (1 - 1 / 32 - 1 / 128) ** n) for n in (1, 2, 4, 8)}   # n decays as one multiply


def decay_step(d, k, n, decay, fixed):
    """one 25 Hz frame's decay: 'every' frame; 'alt' (the 6502's: d -= d/32 + d/128 on the
    particle's alternate frames); 'tail' as alt, but below 4 px on both axes only on every 4th
    frame, with two of those decays (the lerp's tail at a quarter of the work)"""
    if decay == 'every':
        return d * 0.99 ** 2
    def dec(x):
        return x - ((np.floor(x * 64 / 32) + np.floor(x * 64 / 128)) / 64 if fixed else x * (1 - 0.99 ** 4))
    i = np.arange(n)
    on = ((i ^ k) & 1) == 0
    if decay == 'tail':
        small = (np.abs(d) < 4).all(1)
        on4 = ((i ^ k) & 3) == 0
        twice = dec(dec(d))
        return np.where((small & on4)[:, None], twice, np.where((~small & on)[:, None], dec(d), d))
    if decay == 'stepmul':
        # as steps, but n decays at once: |d| x DF[n] / 256 (the 6502's tables: tools/spike_tables.py)
        def decn(x, nn):
            if not fixed:
                return x * (1 - (1 - 0.99 ** 4)) ** nn
            f = DF[nn]; a = np.abs(np.round(x * 64)).astype(np.int64); h = a >> 8; l = a & 255
            r = ((h * f) >> 8) * 256 + ((h * f) & 255) + ((l * f) >> 8)
            return np.sign(x) * r / 64
        m = np.abs(d).max(1)
        on4 = ((i ^ k) & 3) == 0; on8 = ((i ^ k) & 7) == 0
        return np.where(((m < 4) & on8)[:, None], decn(d, 4),
               np.where(((m >= 4) & (m < 16) & on4)[:, None], decn(d, 2),
               np.where(((m >= 16) & on)[:, None], decn(d, 1), d)))
    if decay == 'steps':
        # larger steps by distance: < 4 px every 8th frame (4 decays), < 16 px every 4th (2), else 2nd
        m = np.abs(d).max(1)
        on4 = ((i ^ k) & 3) == 0; on8 = ((i ^ k) & 7) == 0
        d2 = dec(dec(d)); d4 = dec(dec(d2))
        return np.where(((m < 4) & on8)[:, None], d4,
               np.where(((m >= 4) & (m < 16) & on4)[:, None], d2,
               np.where(((m >= 16) & on)[:, None], dec(d), d)))
    return np.where(on[:, None], dec(d), d)


def run_track(r, fixed, decay):
    """the model from the track alone (tools/track.py), scored against the recording"""
    import track as T
    frs = T.frames(r); sh, body = T.encode(frs); tr = T.decode(sh, body, len(frs))
    sin_t = np.array([max(-127, min(127, round(128 * math.sin(2 * math.pi * i / 1024)))) for i in range(1024)])
    n = 490; rr = np.zeros(n); th = np.zeros(n); d = np.zeros((n, 2)); live = False
    A = 0.0; s = 1.0; scenes = {}
    def origins():
        if fixed:
            ang = ((th + A / (2 * math.pi) * 65536) % 65536).astype(int) >> 6
            rs = np.round(rr * s)
            return np.floor(np.stack([rs * sin_t[(ang + 256) % 1024], rs * sin_t[ang]], 1) / 128.0 * 64) / 64
        return np.stack([rr * s * np.cos(th / 65536 * 2 * math.pi + A), rr * s * np.sin(th / 65536 * 2 * math.pi + A)], 1)
    for k, fr in enumerate(tr):
        for _ in range(2):
            if fr['rot']:
                A += math.copysign(2.0 ** -abs(fr['rot']), fr['rot'])
            if fr['exp']:
                s *= 1 + math.copysign(2.0 ** -abs(fr['exp']), fr['exp'])
        if not fr['mode'] & T.MODE_GRID:
            live = False; continue
        tot = fr['total'] if fr['total'] <= n else n
        if fr['shape'] is not None:
            o_old = origins() + d if live else None
            srr, sth = fr['shape']; m = len(srr)
            rr[:] = 0; th[:] = 0; rr[:m] = srr; th[:m] = sth
            o = origins(); kind, px, py = fr['start']
            if kind == 1 or o_old is None and kind == 0:
                d[:] = 0
            elif kind == 2:
                d = np.array([px, py]) / 64 - o
            else:
                d = o_old - o
            live = True
        if not live:
            continue
        o = origins()
        cx, cy = fr['coll'][0] / 64, fr['coll'][1] / 64; cr = fr['collr'] / 4; maxpush = 1.21
        p = o + d; e = np.array([cx, cy]) - p
        if fixed:
            ax = np.minimum(63, np.abs(np.trunc(e[:, 0]))); ay = np.minimum(63, np.abs(np.trunc(e[:, 1])))
            dt = np.hypot(ax, ay)
            c8 = np.where(dt < cr, np.round(maxpush * (1 - dt / cr) * 64), 0)
            inside = (np.abs(e[:, 0]) < cr) & (np.abs(e[:, 1]) < cr)
            push = np.where(inside[:, None], np.stack([np.sign(e[:, 0]) * ax * c8, np.sign(e[:, 1]) * ay * c8], 1) / 64, 0)
        else:
            dist = np.hypot(e[:, 0], e[:, 1]); c = np.where(dist < cr, maxpush * (1 - dist / cr), 0)
            push = e * c[:, None]
        d = d - push
        d = decay_step(d, k, n, decay, fixed)
        if fixed:
            d = np.floor(d * 64) / 64; d[np.hypot(d[:, 0], d[:, 1]) < SNAP] = 0
        pos = r['grid'][fr['field'] if 'field' in fr else frs[k]['field'], :tot, 0:2] / FP
        err = np.hypot(*((o + d)[:tot] - pos).T)
        scenes.setdefault(frs[k]['field'] // 1000, []).append(err)
    print(f'from the track ({len(sh)} + {len(body)} bytes), variant {"fixed" if fixed else "float"}, decay {decay}:')
    for key, errs in sorted(scenes.items()):
        e = np.concatenate(errs)
        print(f'  from {max(0, (key * 1000 - r["first"]) / 50):6.1f} s: {len(errs):4d} frames, error px median {np.median(e):5.2f}, '
              f'95% {np.percentile(e, 95):5.2f}, max {e.max():6.1f}')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opts = {k[2:].split('=')[0]: k.split('=', 1)[1] for k in sys.argv[1:] if k.startswith('--') and '=' in k}
    variant = opts.get('variant', 'fixed'); decay = opts.get('decay', 'alt')
    global SNAP
    SNAP = float(opts.get('snap', 1))
    r = R.load(args[0] if args else 'work/rec')
    if '--track' in sys.argv:
        return run_track(r, variant == 'fixed', decay)
    sym = R.symbols()
    f0 = r['first']
    n = 490
    grid_tick = [a for a, nm in sym.items() if nm == 'particle_grid_tick_all_dave_equation'][0]
    fixed = variant == 'fixed'
    sin_t = np.array([max(-127, min(127, round(128 * math.sin(2 * math.pi * i / 1024)))) for i in range(1024)])

    A = 0.0; s = 1.0
    rr = np.zeros(n); th = np.zeros(n); d = np.zeros((n, 2)); have = np.zeros(n, bool)
    scenes = []; cur = None; resync = 0; oerr = []
    nfr = (len(r['vsync']) - f0) // 2
    for k in range(nfr):
        f = f0 + 2 * k
        active = grid_tick in r['tick_fns'][f]
        tot = int(r['gtotal'][f])
        if not active or tot == 0:
            have[:] = False; cur = None; continue
        rot, exp_ = r['minsky'][f]
        for _ in range(2):                    # Push's two ticks
            if rot:
                A += math.copysign(2.0 ** -abs(rot), rot)
            if exp_:
                s *= (1 + math.copysign(2.0 ** -abs(exp_), exp_))
        g = r['grid'][f, :n]
        orig = g[:, 4:6] / FP; pos = g[:, 0:2] / FP
        # the model's origins
        if fixed:
            ang = ((th + A / (2 * math.pi) * 65536) % 65536).astype(int) >> 6
            rs = np.round(rr * s)                  # (the 6502: a table of r -> r s, rebuilt as s changes)
            o = np.floor(np.stack([rs * sin_t[(ang + 256) % 1024], rs * sin_t[ang]], 1) / 128.0 * 64) / 64
        else:
            o = np.stack([rr * s * np.cos(th / 65536 * 2 * math.pi + A), rr * s * np.sin(th / 65536 * 2 * math.pi + A)], 1)
        oe = np.hypot(*(o - orig).T)
        if have[:tot].any():
            oerr.append(oe[:tot][have[:tot]])
        off = oe > 1.5
        off[tot:] = False
        if (off & have).any():
            resync += int((off & have).sum())
        new = off | ~have
        new[tot:] = False
        if new.any():
            rad = np.hypot(orig[new, 0], orig[new, 1])
            rr[new] = rad / s
            th[new] = (np.arctan2(orig[new, 1], orig[new, 0]) - A) / (2 * math.pi) * 65536 % 65536
            if fixed:
                th[new] = np.round(th[new])
            have[new] = True
            # a new shape keeps the particles where they are (Push's morph), or puts them home
            d[new] = pos[new] - orig[new]
            if fixed:
                ang = ((th + A / (2 * math.pi) * 65536) % 65536).astype(int) >> 6
                rs = np.round(rr * s)
                o = np.floor(np.stack([rs * sin_t[(ang + 256) % 1024], rs * sin_t[ang]], 1) / 128.0 * 64) / 64
            else:
                o = np.stack([rr * s * np.cos(th / 65536 * 2 * math.pi + A), rr * s * np.sin(th / 65536 * 2 * math.pi + A)], 1)
        # the push (at Push's collider for this field)
        cx, cy, cr = r['coll'][f] / FP
        maxpush = r['gloop'][f][1] / FP
        p = o + d
        e = np.array([cx, cy]) - p
        dist = np.hypot(e[:, 0], e[:, 1])
        if fixed:
            ax = np.minimum(63, np.abs(np.trunc(e[:, 0]))); ay = np.minimum(63, np.abs(np.trunc(e[:, 1])))
            dt = np.hypot(ax, ay)
            c8 = np.where(dt < cr, np.round(maxpush * (1 - dt / cr) * 64), 0)
            inside = (np.abs(e[:, 0]) < cr) & (np.abs(e[:, 1]) < cr)
            push = np.where(inside[:, None], np.stack([np.sign(e[:, 0]) * ax * c8, np.sign(e[:, 1]) * ay * c8], 1) / 64, 0)
        else:
            c = np.where(dist < cr, maxpush * (1 - dist / cr), 0)
            push = e * c[:, None]
        d = d - push
        d = decay_step(d, k, n, decay, fixed)
        if fixed:
            d = np.floor(d * 64) / 64
            d[np.hypot(d[:, 0], d[:, 1]) < SNAP] = 0
        model_pos = o + d
        err = np.hypot(*(model_pos[:tot] - pos[:tot]).T)
        sc = int(r['frame'][f] // 1500)
        if cur is None or cur[0] != f // 1000:
            cur = [f // 1000, []]; scenes.append(cur)
        cur[1].append(err)
    oe = np.concatenate(oerr)
    print(f'variant {variant}, decay {decay}: {resync} resyncs outside shape changes; origin error px '
          f'median {np.median(oe):.2f}, 95% {np.percentile(oe, 95):.2f}')
    for key, errs in scenes:
        e = np.concatenate(errs)
        t0 = (key * 1000 - f0) / 50
        print(f'  from {max(0, t0):6.1f} s: {len(errs):4d} frames, error px median {np.median(e):5.2f}, '
              f'95% {np.percentile(e, 95):5.2f}, max {e.max():6.1f}')


if __name__ == '__main__':
    main()
