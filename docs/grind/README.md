# The grind (beeb-micro-grind): prep, 2026-11-25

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

## Not yet done

See the prep report in the conversation (2026-11-25): the co-processor's annotation, the dry
gate and the negative control.
