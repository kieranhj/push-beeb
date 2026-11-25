# The grind: prep, 2026-11-25 (the round's record is README.md, generated)

KC 2026-11-25: "Next step is to prep for a full cycle hunting grind pass. Do the prep work first
then we'll go." This is the prep; no optimiser has run. `tools/grind.py report` replaces this
file's candidate tables once a round has run.

## Two CPUs, ground one at a time

| | Co-processor | Host |
|---|---|---|
| source | `src/para.6502` | `src/host.6502` (Host, Host2, Ball) |
| CPU | 65C102, 4 MHz | 65C12 (Master), 2 MHz |
| `GRIND_CPU=` | `para` | `host` |
| annotations | `build/para/annotated/` | `build/host/annotated/` |
| windows | `build/grind/para/` | `build/grind/host/` |

Each CPU is assembled alone for the analyses (`tools/build.py --bench` writes
`build/bench/host.*` and `para.*`; byte-identical to the combined build, checked 2026-11-25). The
gate is the same for both: every batch is proved on both CPUs' output and measured on both.

## The bench build (`tools/build.py --bench`)

`BENCH=1` in para.6502: the time lock runs on a fixed schedule (one track frame skipped in eight,
the host's field counts drained and dropped), so a faster build plays exactly the same frames as
its control and the skip path is still run. Everything else is the shipping code.

## The gate (`tools/grind_config.py`)

- **twocpu compare** (`tools/twocpu.mjs compare CTL TEST`): control and test bench builds, frame
  by frame through the whole demo and its loop (5,100 co-processor frames, 29 s for both at
  once): the co-processor's particle state (ARRAYS..ARRAYS_END) at each frame's start, and the
  host's drawn buffer (&3000-&7FFF, the ball drawn) and palette at each flip. Every scene, the
  greets' EOR path, the text, the ball's clipping, the fade, the end's clearing and the restart,
  and the skip path one frame in eight. Timing is not compared.
- **ship smoke**: the published build (the real time lock) boots and plays 400 frames.
- **MEASURE** (`tools/twocpu.mjs profile`): each CPU's run cycles a frame - the Tube polling
  loops (`bit` of a Tube status register and its branch, found in the listing) and the host's
  25 Hz spin counted as wait, the host's interrupts (MOS, music, bass: per field) left out - over
  six 100-frame stretches of heavy scenes (k 700, 1700, 3000, 3700, 4450, 5150).

Measured on the bench build of 2026-11-25 (jsbeeb main 2.22.1+c97b2c7), per co-processor frame:

| | run | wait | irq |
|---|---|---|---|
| co-processor (4 MHz cycles) | 90,526 | 72,482 | - |
| host (2 MHz cycles) | 30,917 | 42,578 | 8,009 |

Deterministic: the same image twice gives the same numbers to the cycle, and compare passes
against an identical copy over all 5,100 frames.

## Protected (`PROTECT`)

- host.6502 `host_entry` to the ack: the Tube handshake (its register order is the protocol).
- host.6502 `flip` to `sta lastflip`: the 25 Hz lock (timed from vsync; its field count feeds
  the time lock).
- host.6502 `vsync_event`: the music's tick in the interrupt.
- Not ground at all (`GENERATED`): `src/boot.6502` (pass 2's loaders, outside the listings),
  `src/lib/boot_stamp.6502`, `src/lib/zx02depack.6502` (the kit's), and `src/music.asm`
  (beebasm, outside both listings: the player and the SOFT bass).

## Room (from build/bench/push.symbols.json, 2026-11-25)

| Region | Ends | Limit (its ASSERT) | Free |
|---|---|---|---|
| Host, &0E00 | &1E08 | `end <= &2000` (the music player) | 504 bytes |
| Host2, &2C00 | &2E5B | `host2_end <= NIBH` (&2F00) | 165 bytes |
| Ball, &0A00 | &0B97 | `ball_end <= &0C00` | 105 bytes |
| Para, &0800 | &8E09 | boot.6502: its unpacked image below its packed stream (&A900 today); `ARRAYS_END <= &F800` (ARRAYS follows the code, page-aligned: &9500-&D500) | ~6,900 bytes (the stream's address moves with the packed size) |
| Host zero page | | `tmp < &A0` (the player's &A0-&A3, musicon &A8) | (see host.6502's map) |

The co-processor's tables (`tables_para.6502`) and track follow its code, page-aligned: code that
grows moves them by whole pages, which the measurement sees.

## The annotations

- **Host** (`GRIND_CPU=host`): `tools/analyse.py annotate` is sound (1,266 instructions, 0.3 s of
  range analysis) once tools/baron_dbg.py reads Baron's anonymous `.@` labels (the kit's copy
  does not: it lost its place after the first `.@` and placed 31 of 1,454 statements).
- **Co-processor** (`GRIND_CPU=para`): the whole-program range analysis does not finish. At the
  default budget it passed 21 GB in 25 minutes (stopped); at a tenth (`RANGES_BUDGET=300000`)
  it reached 2,717 of 3,968 instructions in 153 s and says NOT sound. Its windows are therefore
  PLAIN (`tools/grind_lines.py --plain`): the source and the measured cycles a line, no dataflow
  facts - the optimisers reason from the source, the skeptics check, the gate proves.
- **Macro bodies**: the debug file credits a macro's whole expansion to its CALL line, and the
  co-processor's hot code is all in macros (PASS, FPASS, SHAPEPASS). `tools/grind_lines.py`
  writes `build/<cpu>/linemap.json` (each instruction to the line that wrote it, a macro's own
  lines summing every expansion; baron_dbg.py keeps that line as `body`), which grind.py reads in
  place of the debug file (`grind_config.LINEMAP`).

## Windows (2026-11-25, bench build)

| CPU | windows | cycles a frame in them | 50% / 90% / 99% of those in the hottest |
|---|---|---|---|
| co-processor | 46 (40 ran) | 90,133 of 90,526 | 4 / 16 / 26 |
| host | 14 (12 ran) | 28,805 of 30,917 | 3 / 6 / 10 |

The co-processor's hottest is PASS's body (lines 234-277, 17,162 cycles a frame); the host's
the particle stream's loop (lines 96-173).

## The gate, proved

- Unchanged tree against HEAD (db71505): both checks pass, saved 0.0 on both CPUs (5.5 min with
  the control's build in a worktree; 3.5 min after, the control cached).
- Negative control, slower (two NOPs in the host's particle loop): both checks pass, the host
  -205.2 cycles a frame, the co-processor 0.0 - `run` would reject it as slower.
- Negative control, wrong (the particle's first line drawn with the second line's pattern):
  twocpu compare fails, "host from frame 109", the co-processor unchanged.

## Running a round (per CPU)

```
git switch -c grind-<date>
python tools/build.py --bench
GRIND_CPU=para python tools/grind_lines.py --plain     # host: tools/analyse.py annotate, then grind_lines.py
node tools/twocpu.mjs profile build/bench/push.ssd --cpu para --out build/grind/para/pc.json
GRIND_CPU=para GRIND_DIR=build/grind/para python tools/grind.py windows --profile build/grind/para/pc.json
Workflow evaluate.workflow.js {round: "1p", windows: <slice>, cpu: "65C102 (BBC Master Turbo's
  co-processor, 4 MHz)", listing: "build/bench/para.lst", windowDir: "build/grind/para/w",
  threeSkepticsFrom: 50, notes: ...}
GRIND_CPU=para GRIND_DIR=build/grind python tools/grind.py add build/grind/r1p
GRIND_CPU=para GRIND_DIR=build/grind python tools/grind.py run       # in the background
```
The control is cached in build/grind/ctl-<commit>/ whichever CPU runs the gate.
