"""build.py - the spike's disc: build/push.ssd (!BOOT = the host program, PARA = the co-processor's).

    python tools/build.py [--counts=push]       # (Push's particle counts: decisions.md 14)

Baron 0.6.0 from $BARON, bin/ or ../linear-roto/bin (as space-trip-beeb).
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TUNE = 'D:/beeb/mine/space-trip-beeb/work/push/push.vgi'    # tools/sn/push.py there (50 Hz)


def baron():
    for c in (os.environ.get('BARON'), os.path.join(ROOT, 'bin', 'baron.exe'),
              os.path.join(ROOT, '..', 'linear-roto', 'bin', 'baron.exe'), shutil.which('baron')):
        if c and os.path.exists(c):
            return c
    sys.exit('baron not found: set BARON or put baron.exe in bin/')


def main():
    os.chdir(ROOT)
    os.makedirs('build', exist_ok=True)
    subprocess.run([sys.executable, 'tools/spike_tables.py', 'build/tables_para.6502', 'build/tables_host.6502'], check=True)
    if not os.path.exists('build/assets_host.6502'):
        subprocess.run([sys.executable, 'tools/assets.py'], check=True)    # (needs work/ref)
    # the track, every build (2 s): --counts=push builds Push's particle counts (decisions.md 14)
    subprocess.run([sys.executable, 'tools/track.py'] + [a for a in sys.argv[1:] if a.startswith('--counts=')],
                   check=True, stdout=subprocess.DEVNULL)
    # the music: the player (beebasm) and the tune split at 16 KB (bank 4, then HAZEL: src/music.asm)
    beebasm = shutil.which('beebasm') or 'D:/beeb/bin/beebasm.exe'
    subprocess.run([beebasm, '-i', 'src/music.asm', '-D', 'VGI_UNROLL=1', '-D', 'VGI_V3=1'], check=True,
                   capture_output=True)
    tune = open(TUNE, 'rb').read()
    open('build/TUNEA', 'wb').write(tune[:16384]); open('build/TUNEB', 'wb').write(tune[16384:])
    with open('build/sizes.6502', 'w') as f:      # the sideways files' sizes, for the boot (para)
        for n in ('GREETS1', 'GREETS2', 'TEXTS', 'TUNEA', 'SHAPES'):
            f.write(f'SIZE_{n} = {os.path.getsize("build/" + n)}' + chr(10))
    assert len(tune) - 16384 <= 256, 'the tune overruns its tail (one page: &0900, then HAZEL)'
    r = subprocess.run([baron(), '--warn', '2', '-o', 'build/push.ssd', '--title', 'PUSH', '--opt', '2',
                        '--symbols', 'build/push.json', 'src/host.6502', 'src/para.6502'],
                       capture_output=True, text=True)
    sys.stdout.write(r.stdout); sys.stderr.write(r.stderr)
    if r.returncode:
        sys.exit(f'baron failed ({r.returncode})')
    with open('build/push.lst', 'w') as f:        # the listing, for tools/prof_para.mjs
        subprocess.run([baron(), '-v', 'src/host.6502', 'src/para.6502'], stdout=f, stderr=subprocess.STDOUT)
    print('Built build/push.ssd')


if __name__ == '__main__':
    main()
