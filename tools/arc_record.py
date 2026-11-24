"""arc_record.py - record the original Push's own state every field, from headless Arculator (the oracle).

    python tools/arc_record.py [--fields=11400] [--out=work/rec]

Runs Push as tools/arc_capture.py does (A5000 by default: a steady 50 Hz; RISC OS 3.11, the build's !Push) and, from launch,
reads after every 50 Hz field the variables PLAN.md step 3 bakes and the model is scored against,
by the addresses in Push's link map (D:\\bitshifters\\push\\build\\linker.txt - the same binary as
!Push's !RunImage):

  vsync_count, frame_counter        &82B0, &8160
  fx_tick/draw_callbacks            &82BC, &82CC (4 words each: the layers' functions)
  the_ball_block                    &9B20 (32: next, x, y, vx, vy, ix, iy, radius; 16.16)
  particle_grid_collider_pos/radius &8CBC (12), total &8CB8, gloop &8CC8, maxpush &8CCC
  particle_grid_tick_all_dave_rotation_code (+expansion): &9178, 16 bytes (the Minsky shifts)
  particle_grid array               &314C0, 490 x 24 (x, y, colour, -, xorig, yorig)
  particle_dave first_active, array &8950, &34580 500 x 32 (next, x, y, vx, vy, xo, yo, dist)
  particles_constant_force          &8940 (8)
  math_emitter_p, context           &8820, &890C (40)
  palette_array_p -> 16 words; seq_palette_lerped &30D5C (64)
  bits_text_curr/xpos/ypos          &994C (12); static_screen_p &AADC
  rnd_seed                          &B788

Chunks of 500 fields: work/rec/chunk_NNN.npz (fields as rows). Once, at field 462 (precalc done):
the logo/owl vertex arrays (490 x 8 each) to work/rec/verts.npz. Not committed (Push's output).
"""
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arc_capture as A     # noqa: E402
from arculator_mcp import client   # noqa: E402

REGIONS = {   # name: (address, bytes)
    'vsync': (0x82B0, 4), 'frame': (0x8160, 4), 'tick_fns': (0x82BC, 16), 'draw_fns': (0x82CC, 16),
    'ball': (0x9B20, 32), 'coll': (0x8CBC, 12), 'gtotal': (0x8CB8, 4), 'gloop': (0x8CC8, 8),
    'minsky': (0x9178, 16), 'grid': (0x314C0, 490 * 24), 'dfirst': (0x8950, 4), 'dave': (0x34580, 500 * 32),
    'force': (0x8940, 8), 'emit_p': (0x8820, 4), 'emit': (0x890C, 40), 'pal_p': (0x82B4, 4),
    'lerped': (0x30D5C, 64), 'text': (0x994C, 12), 'static': (0xAADC, 4), 'rnd': (0xB788, 4),
}
VERTS = {'bits_logo': 0x38400, 'tmt_logo': 0x39440, 'prod_logo': 0x3A480, 'owl': 0x52560}


def main():
    opts = {k[2:].split('=')[0]: (k.split('=', 1)[1] if '=' in k else True) for k in sys.argv[1:] if k.startswith('--')}
    nfields = int(opts.get('fields', 11400)); out = opts.get('out', os.path.join('work', 'rec'))
    os.makedirs(out, exist_ok=True)
    os.environ.setdefault('ARCULATOR_DLL_PATH', r'C:\msys64\ucrt64\bin')
    hostfs = os.path.abspath(os.path.join('work', 'arc_hostfs'))
    if not os.path.exists(os.path.join(hostfs, '!Push')):
        import shutil
        shutil.copytree(A.PUSH, os.path.join(hostfs, '!Push'))
    m = client.Machine(os.path.join(A.ARC, 'arculator-headless.exe'), A.ARC, config=opts.get('config', 'a5000-arm3-riscos311'), hostfs=hostfs)
    rd = lambda a, n: m.command(f'read {a:x} {n:x}')
    try:
        m.command_json('run_us 12000000')
        A.tap(m, A.keys.resolve_key('f12'))
        A.typ(m, 'Run HostFS::HostFS.$.!Push')
        rows = {k: [] for k in REGIONS}
        t0 = time.time(); chunk = 0
        for f in range(nfields):
            m.command_json('run_us 20000')
            if f == 462:
                np.savez_compressed(os.path.join(out, 'verts.npz'),
                                    **{k: np.frombuffer(rd(a, 490 * 8), '<i4').reshape(490, 2) for k, a in VERTS.items()})
            for k, (a, n) in REGIONS.items():
                rows[k].append(np.frombuffer(rd(a, n), np.uint8))
            if len(rows['vsync']) == 500 or f == nfields - 1:
                np.savez_compressed(os.path.join(out, f'chunk_{chunk:03d}.npz'), first=f + 1 - len(rows['vsync']),
                                    **{k: np.stack(v) for k, v in rows.items()})
                rows = {k: [] for k in REGIONS}; chunk += 1
                print(f'  field {f + 1}: {time.time() - t0:.0f} s', flush=True)
    finally:
        m.close()


if __name__ == '__main__':
    main()
