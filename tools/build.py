"""build.py - the disc: build/push.ssd, ZX02-packed (decisions.md 19).

    python tools/build.py [--counts=push]       # (Push's particle counts: decisions.md 14)
    python tools/build.py --release[=v1.0]       # RELEASE=1: the stamp says VERSION (no "DEV build")
    python tools/build.py --bench [--inputs-from=DIR]
                     the grind's bench build (BENCH=1: the time lock on a fixed schedule, para.6502)
                     into build/bench/: push.ssd, its push.symbols.json and push.lst, and each CPU
                     assembled alone (host.* and para.*: byte-identical, for the analyses). With
                     --inputs-from, the generated inputs (track, assets) are copied from DIR/build
                     instead of made: the grind's control builds in a git worktree, without work/

Pass 1 assembles host.6502 and para.6502 to build/unpacked.ssd (and the symbols, push.json, and
the listing, which tools/ read: the unpacked code is the code that runs). The host's files and
PARA are then packed with the kit's zx02 (round-tripped through its zx02.py), and pass 2 assembles
boot.6502's two loaders round them; the disc is laid out by the kit's dfs.py in boot order.

Baron 0.6.0 from $BARON, bin/ or ../linear-roto/bin (as space-trip-beeb).
"""
import os
import shutil
import subprocess
import sys

KIT = 'D:/beeb/mine/beeb-port-kit'
sys.path.insert(0, KIT + '/py')
from beeb_port_kit import dfs                     # noqa: E402
ZX02 = KIT + '/template/bin/zx02.exe'
# PUSH's streams, in the order it unpacks them (and lays them out): the sideways ones, then the
# main RAM ones last, above everything unpacked in main RAM. name, where, bank (None: main RAM).
# TUNEB and BALL are staged in bank 6 for HOST to copy in (host.6502)
PACKED = [('SR1', 0x8000, 5), ('SR2', 0x8000, 6), ('SR3', 0xA800, 5), ('SR4', 0x8000, 4),
          ('SR5', 0x8000, 7), ('TUNEB', 0xB800, 6), ('BALL', 0xB900, 6),
          ('HOST2', 0x2C00, None), ('MUSIC', 0x2000, None), ('HOST', 0x0E00, None)]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TUNE = 'D:/beeb/mine/space-trip-beeb/work/push/push.vgi'    # tools/sn/push.py there (50 Hz)


def baron():
    for c in (os.environ.get('BARON'), os.path.join(ROOT, 'bin', 'baron.exe'),
              os.path.join(ROOT, '..', 'linear-roto', 'bin', 'baron.exe'), shutil.which('baron')):
        if c and os.path.exists(c):
            return c
    sys.exit('baron not found: set BARON or put baron.exe in bin/')


# the generated inputs that need work/ (the recording, the reference frames) to make
FROM_WORK = ('track_para.6502', 'counts.6502', 'SHAPES', 'assets_host.6502', 'GREETS1', 'GREETS2', 'TEXTS')
BENCH = '--bench' in sys.argv[1:]
OUT = 'build/bench' if BENCH else 'build'


def main():
    os.chdir(ROOT)
    os.makedirs(OUT, exist_ok=True)
    subprocess.run([sys.executable, 'tools/spike_tables.py', 'build/tables_para.6502', 'build/tables_host.6502'], check=True)
    src = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--inputs-from=')), None)
    if src and os.path.abspath(src) != os.path.abspath(ROOT):
        for n in FROM_WORK:
            shutil.copy(os.path.join(src, 'build', n), os.path.join('build', n))
    elif not src:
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
    assert len(tune) - 16384 <= 256, 'the tune overruns its tail (one page: &0900, then HAZEL)'
    D = ['-D', f'BENCH={int(BENCH)}']
    r = subprocess.run([baron(), '--warn', '2', '-o', f'{OUT}/unpacked.ssd', '--title', 'PUSH', '--opt', '2',
                        '--symbols', f'{OUT}/push.json'] + D + ['src/host.6502', 'src/para.6502'],
                       capture_output=True, text=True)
    sys.stdout.write(r.stdout); sys.stderr.write(r.stderr)
    if r.returncode:
        sys.exit(f'baron failed ({r.returncode})')
    with open(f'{OUT}/push.lst', 'w') as f:       # the listing, for tools/prof_para.mjs
        subprocess.run([baron(), '-v'] + D + ['src/host.6502', 'src/para.6502'], stdout=f, stderr=subprocess.STDOUT)
    shutil.copy(f'{OUT}/push.json', f'{OUT}/push.symbols.json')    # (the name grind.py stashes with the image)
    if BENCH:                                     # the grind's: each CPU alone, for the analyses
        for cpu in ('host', 'para'):
            r = subprocess.run([baron(), '--warn', '2', '-o', f'{OUT}/{cpu}.ssd', '--symbols', f'{OUT}/{cpu}.json']
                               + D + [f'src/{cpu}.6502'], capture_output=True, text=True)
            if r.returncode:
                sys.exit(f'baron ({cpu} alone) failed: {r.stderr[-500:]}')
            with open(f'{OUT}/{cpu}.lst', 'w') as f:
                subprocess.run([baron(), '-v'] + D + [f'src/{cpu}.6502'], stdout=f, stderr=subprocess.STDOUT)
    pack()
    print(f'Built {OUT}/push.ssd')


def pack():
    """pass 2: the disc - !BOOT, INFO, PUSH (the host's), PARA (the co-processor's)"""
    img = dfs.read_image(f'{OUT}/unpacked.ssd')
    raw = sum(len(e.data) for e in img.files.values())
    os.makedirs('build/pk', exist_ok=True)
    nl = chr(10)
    streams, table, top = [], [], 0
    for name, dest, bank in PACKED:
        e = img.files[name]
        z = dfs.compress(e.data, ZX02, name)
        open(f'build/pk/{name}.zx02', 'wb').write(z)
        if bank is None:
            top = max(top, dest + len(e.data))
            if not any('.pk_main' in l for l in streams):
                streams.append('.pk_main')
        streams += [f'.pk_{name}', f'    INCBIN "{name}.zx02"']        # (relative to streams.6502)
        table.append(f'    EQUW pk_{name}, &{dest:04X} : EQUB &{0xFF if bank is None else bank:02X}')
    open('build/pk/streams.6502', 'w').write(chr(92) + ' generated by tools/build.py - do not edit' + nl
                                             + nl.join(streams) + nl)
    para = img.files['PARA']
    z = dfs.compress(para.data, ZX02, 'PARA')
    open('build/pk/PARA.zx02', 'wb').write(z)
    load = (0xF800 - len(z) - 0x200) & 0xFF00       # (the stub and depacker: under 0x200)
    counts = int(any(a == '--counts=push' for a in sys.argv[1:]))
    with open('build/pk/info.6502', 'w') as f:
        f.write(chr(92) + ' generated by tools/build.py - do not edit' + nl)
        rel = next((x for x in sys.argv[1:] if x == '--release' or x.startswith('--release=')), None)
        ver = rel.split('=', 1)[1] if rel and '=' in rel else 'v1.0'
        f.write(f'RELEASE = {int(bool(rel))} : DEBUG_ANY = 0 : COUNTS_PUSH = {counts}' + nl)
        if rel:
            f.write(f'VERSION_LINE = "{ver}"' + nl)
        f.write(f'PK_N = {len(PACKED)} : PK_MAIN_TOP = &{top:04X}' + nl)
        f.write(f'PK_PARA_LOAD = &{load:04X} : PK_PARA_DEST = &{para.load & 0xFFFF:04X} : '
                f'PK_PARA_EXEC = &{para.exec & 0xFFFF:04X} : PK_PARA_SIZE = {len(para.data)}' + nl)
        f.write('MACRO PK_TABLE' + nl + nl.join(table) + nl + 'ENDMACRO' + nl)
    subprocess.run([sys.executable, 'tools/build_stamp.py', 'build', 'stamp.cfg', f'COUNTS_PUSH={counts}'],
                   check=True)
    r = subprocess.run([baron(), '--warn', '2', '-o', f'{OUT}/boot.ssd', '--title', 'PUSH', '--opt', '2',
                        'src/boot.6502'], capture_output=True, text=True)
    sys.stdout.write(r.stdout); sys.stderr.write(r.stderr)
    if r.returncode:
        sys.exit(f'baron (boot) failed ({r.returncode})')
    files = dfs.read_image(f'{OUT}/boot.ssd').files
    order = ['!BOOT', 'INFO', 'PUSH', 'PARA']           # the boot's order
    assert sorted(files) == sorted(order), sorted(files)
    out = dfs.build_image(files, order, img.title, img.cycle, img.opt)
    open(f'{OUT}/push.ssd', 'wb').write(out)
    disc = sum(len(f.data) for f in files.values())
    print(f'packed: {raw} bytes in {len(img.files)} files -> {disc} in {len(files)} '
          f'(PUSH {len(files["PUSH"].data)}, PARA {len(files["PARA"].data)})')
    print(open('build/pk/info.6502').read().split(nl)[1])

if __name__ == '__main__':
    main()
