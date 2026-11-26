"""
grind_config.py - what tools/grind.py (the kit's beeb-micro-grind skill) needs to know about
push-beeb: which code it must not touch, which sources are generated, how to build it, how to
prove a change and how to measure one. Forked from the kit's template (its worked example, with
Stryker's Run's values, is in the kit); every entry says why.

TWO CPUS. The co-processor (para.6502, a 65C102 at 4 MHz) and the host (host.6502, a Master's
65C12 at 2 MHz) are ground separately: GRIND_CPU=para|host picks which one's annotations, debug
file and windows (tools/analyse.py and tools/dataflow_config.py read it too), each into its own
build/<cpu>/ and build/grind/<cpu>/ (set GRIND_DIR to that). The gate is the same for both: every
batch is proved on both CPUs' output and measured on both CPUs.

Prep 2026-11-25 (docs/grind/README.md says what was measured).
"""
import os
import sys

CPU = os.environ.get('GRIND_CPU', 'para')
assert CPU in ('para', 'host'), 'GRIND_CPU is para or host'

# ---------------------------------------------------------------- where things are
# tools/analyse.py annotate (GRIND_CPU set, --listing build/bench/<cpu>.lst --symbols
# build/bench/<cpu>.json --disc build/bench/<cpu>.ssd) writes these, per CPU.
# The co-processor's whole-program range analysis does not finish (21 GB at the default budget, NOT
# sound at a tenth: docs/grind/README.md), so its windows are plain (tools/grind_lines.py --plain:
# the source and the measured cycles, no dataflow facts). The host's annotate is sound.
ANNOTATED = f'build/{CPU}/annotated' if CPU == 'host' else f'build/{CPU}/plain'
DBG = f'build/{CPU}/dataflow-in/game.dbg'
# Which line wrote each instruction, macro bodies included (tools/grind_lines.py): read in place of
# DBG, which credits a macro's expansion to its call.
LINEMAP = f'build/{CPU}/linemap.json'
SOURCES = ('src/',)
LEDGER_DIR = 'docs/grind'

# ---------------------------------------------------------------- what is not ground
# Written by a generator or forked from the kit, and run once at boot: src/boot.6502 is the
# packed disc's loaders (assembled in tools/build.py's pass 2, never in the listings the analyses
# read); lib/boot_stamp.6502 its stub's macros. The music (src/music.asm) is beebasm source
# outside both listings: vgm-player-bbc's player and the SOFT bass, timed by the User VIA.
# lib/zx02depack.6502 is the kit's depacker, ground in the kit, not here (the co-processor
# unpacks one 256-frame track chunk with it every ~10 s).
GENERATED = ('src/boot.6502', 'src/lib/boot_stamp.6502', 'src/lib/zx02depack.6502')

# Lines that must not change, by label (`.frm` to the first line after it holding `to`).
PROTECT = (
    # the boot's handshake: the order of the Tube register reads and writes is the protocol (the
    # co-processor must not write R4 before the host's hello - CLAUDE.md "Traps"); runs once
    dict(file='src/host.6502', frm='host_entry', to='lda &fee7 : cmp #&a5',
         why='the Tube handshake at boot: its register order is the protocol (CLAUDE.md Traps)'),
    # the host's 25 Hz lock: the flip waits for the second field after the last; the fields it
    # counts go to the co-processor as the time lock's input. Timed from vsync
    dict(file='src/host.6502', frm='flip', to='lda vcount : sta lastflip',
         why='the 25 Hz lock: timed from vsync; its field count is the time lock\'s input'),
    # the interrupt (ours since 2026-11-26): VSync's field count, T2's restart and the music's 50 Hz
    # tick (paging bank 4 and HAZEL); the bass's half of it is in src/music.asm
    dict(file='src/host.6502', frm='irq', to='rti',
         why='the interrupt: the field count and T2 restart at VSync, the music tick paging bank 4 and HAZEL'),
)
# The Tube polling loops (RD, send, EMITA, EMITX: `bit` of a status register and its branch, and
# the stall counters the measurement tools read) are not protected: tools/twocpu.mjs counts them
# as "wait", which MEASURE leaves out, so a change there can gain nothing the gate will keep.

PROTECT_BYTES = ()
# The host's code runs from main RAM only (Host &0E00, Host2 &2C00, Ball &0A00); the co-processor
# has no banks. Both CPUs' addresses are plain.
SEGMENT_BANK = {}

# tools/twocpu.mjs's phases: "wait" (Tube polling, the host's 25 Hz lock) and, on the host, "irq"
# (the MOS, the music, the bass: per field, so fewer a frame in a faster build) are not work.
EXCLUDE_PHASES = ('wait', 'irq')
THREE_SKEPTICS_FROM = 50 if CPU == 'para' else 25    # cycles a frame (4 MHz on para, 2 MHz host)

# ---------------------------------------------------------------- building
# tools/build.py, with its generated inputs (the track from work/rec, the greets and text from
# work/ref: neither committed) copied from this copy's build/ ({root}), so the control builds in
# a git worktree. bench: BENCH=1 (the time lock on a fixed schedule: every proof and measurement
# runs on it); ship: the disc as published (it must assemble, and boot: the 'ship smoke' check).
_PY = sys.executable
BUILDS = {
    'bench': dict(cmd=[_PY, 'tools/build.py', '--bench', '--inputs-from={root}'], image='build/bench/push.ssd'),
    'ship': dict(cmd=[_PY, 'tools/build.py', '--inputs-from={root}'], image='build/push.ssd'),
}
BENCH = 'bench'


def build_env(root):
    """The assembler for every build, the worktree's included (it finds ../linear-roto from the
    project's own place only)."""
    sys.path.insert(0, str(root / 'tools'))
    import build as _b
    env = {'BARON': _b.baron()}
    if os.environ.get('JSBEEB_SRC'):
        env['JSBEEB_SRC'] = os.environ['JSBEEB_SRC']
    return env


# Baron's words for a candidate that clashed with one kept before it, and for a region's ASSERT
# (every region ends in one: host.6502 end <= &2000, host2_end <= &3000, ball_end <= &0C00;
# para.6502 ARRAYS_END and end <= &F800; boot.6502's PARA stream above its unpacked image).
STALE = r'Duplicate symbol|Undefined symbol'
NO_ROOM = r'Assertion failed'

# ---------------------------------------------------------------- proving
# twocpu compare: the bench build against the control's, frame by frame through the whole demo
# and its loop (5,100 co-processor frames: every scene, the greets' EOR path, the text, the ball's
# clipping, the fade, the end's clearing and the restart; the skip path one frame in eight) - the
# co-processor's particle state at each frame's start and the host's drawn buffer and palette at
# each flip. ship smoke: the published build boots and plays 400 frames (its time lock is the
# real one, which the bench replaces).
_TC = ['node', 'tools/twocpu.mjs']
CHECKS = (
    ('twocpu compare', _TC + ['compare', '{ctl_bench}', '{bench}']),
    ('ship smoke', _TC + ['record', '{ship}', '--frames', '400']),
)
QUICK = ('twocpu compare',)
PARALLEL = 2

# ---------------------------------------------------------------- measuring
# Each CPU's run cycles a frame (waits and interrupts left out) over six heavy stretches of the
# bench build (the opening grid, the fire, the chain, the wind tunnel, the greets, the credits;
# 600 frames). Deterministic: the same image measures the same, to the cycle.
MEASURE = (
    ('para', _TC + ['profile', '{img}', '--cpu', 'para'], 'perPass.work'),
    ('host', _TC + ['profile', '{img}', '--cpu', 'host'], 'perPass.work'),
)
NOISE = 1.0
UNIT = 'cycles a frame'
