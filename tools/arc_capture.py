"""arc_capture.py - run the original Push in headless Arculator and capture its frames (the reference).

    python tools/arc_capture.py [--every=10] [--start=0] [--seconds=230] [--out=work/ref]

Boots RISC OS 3.11 on the A5000 config (ARM3, 25 MHz: Push at its designed 50 Hz throughout - on the
A3000, --config=a3000-riscos311, it drops frames and its motion, ticked per frame, runs 5-15% slow), puts Push's built !Push
(D:\\bitshifters\\push\\!Push, from its own build) in HostFS, runs it from the command line, then
screenshots every --every 50 Hz fields from --start seconds after the demo starts. Each PNG is named
by its field number since launch (f000123.png), and frames.txt lists them with emulated times.
The emulator runs in lockstep, so a capture is reproducible. Captures stay in work/ (gitignored:
Push's output is not committed - CLAUDE.md).

Needs the headless Arculator (D:\\archie\\third-party\\arculator-sarah: arculator-headless.exe, its
roms/riscos311, C:\\msys64\\ucrt64\\bin for its DLLs).
"""
import os
import shutil
import sys
import time

ARC = r'D:\archie\third-party\arculator-sarah'
PUSH = r'D:\bitshifters\push\!Push'
sys.path.insert(0, os.path.join(ARC, 'mcp'))
from arculator_mcp import client, png, keys   # noqa: E402


def tap(m, sc, shift=False):
    if shift:
        m.command_text(f"key {keys.SCANCODES['lshift']} 1")
    m.command_text(f'key {sc} 1'); m.command_json('run_us 60000')
    m.command_text(f'key {sc} 0')
    if shift:
        m.command_text(f"key {keys.SCANCODES['lshift']} 0")
    m.command_json('run_us 60000')


def typ(m, text):
    for ch in text:
        sc, sh = keys.char_to_keystroke(ch)
        tap(m, sc, sh)
    tap(m, keys.SCANCODES['return'])


def main():
    opts = {k[2:].split('=')[0]: (k.split('=', 1)[1] if '=' in k else True) for k in sys.argv[1:] if k.startswith('--')}
    every = int(opts.get('every', 10)); start = float(opts.get('start', 0)); secs = float(opts.get('seconds', 230))
    out = opts.get('out', os.path.join('work', 'ref'))
    os.makedirs(out, exist_ok=True)
    hostfs = os.path.abspath(os.path.join('work', 'arc_hostfs'))
    if os.path.exists(hostfs):
        shutil.rmtree(hostfs)
    shutil.copytree(PUSH, os.path.join(hostfs, '!Push'))
    os.environ.setdefault('ARCULATOR_DLL_PATH', r'C:\msys64\ucrt64\bin')
    exe = os.path.join(ARC, 'arculator-headless.exe')
    m = client.Machine(exe, ARC, config=opts.get('config', 'a5000-arm3-riscos311'), hostfs=hostfs)
    try:
        m.command_json('run_us 12000000')                 # RISC OS to the desktop
        if opts.get('boot'):
            open(os.path.join(out, 'boot.png'), 'wb').write(png.arfb_to_png(m.command('screenshot')))
        tap(m, keys.resolve_key('f12'))                    # the command line
        typ(m, 'Run HostFS::HostFS.$.!Push')
        t0 = time.time()
        field = 0
        lines = []
        skip = int(start * 50)
        if skip:
            m.command_json(f'run_us {skip * 20000}'); field = skip
        end = int((start + secs) * 50)
        while field < end:
            open(os.path.join(out, f'f{field:06d}.png'), 'wb').write(png.arfb_to_png(m.command('screenshot')))
            lines.append(f'f{field:06d}.png {field / 50:.2f}s')
            m.command_json(f'run_us {every * 20000}'); field += every
            if field % 500 < every:
                print(f'  {field / 50:.0f} s emulated, {time.time() - t0:.0f} s real', flush=True)
        open(os.path.join(out, 'frames.txt'), 'w').write('\n'.join(lines) + '\n')
        print(f'{len(lines)} frames to {out}')
    finally:
        m.close()


if __name__ == '__main__':
    main()
