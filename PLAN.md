# Push on the BBC: the plan

Bitshifters' *Push* (Archimedes, Revision 2024, 64 KB; source `D:\bitshifters\push`, ours to use)
on a **BBC Master Turbo**: the 4 MHz 65C102 co-processor does the particle physics, the 2 MHz host
draws and plays the music. Decisions are KC's (dated); this file records them and the work left.

## Decisions (KC, 2026-11-24)

- **Target: Master Turbo** (Master 128 + internal 65C102 at 4 MHz) in the first instance.
- **25 Hz** (every other 50 Hz field). 50 Hz would mean ~190 particles (Push has 490).
- **MODE 1, stock palette, no VideoNuLA**: 320x256, 3 colours + black, no palette fades
  (palettes snap between scenes).
- **The original choreography**, kept exactly (baked from Push's sequence script, below).
- **This repo**: `D:\beeb\mine\push-beeb`. Not on GitHub yet (KC to create it if wanted).
- Rhino (the musician, and Push's designer) isn't told: a surprise.
- **Colours** (2026-11-24, from the mock-ups): per Push palette 3 of the BBC's 8 with white third
  for the ball - green-white: green, cyan, white; fire (red additive) and greets (red-yellow):
  red, yellow, white; red-magenta: red, magenta, white; blue-cyan: blue, cyan, white.
- **Resting particles at full brightness** (5 levels: c1, c1/c2, c2, c2/c3, c3), not half-lit
  (2 of 4 pixels, which read closer to Push's dark field in the mock-up).

## What Push is (from its source)

Push's sequence (`src/data/sequence-data.asm`) uses only these:

| Piece | Push | Where |
|---|---|---|
| Particle grid, "the Dave equation": each particle lerps back to its origin (factor 0.99), the ball pushes it away inside 3x its radius; origins rotate and expand by Minsky steps (shift 11-13); colour = distance from origin, a 14-step ramp | 490 particles, 50 Hz; 6 of 8 parts | `src/fx/particle-grid.asm` |
| Free particles: the same push + velocity, constant force, drag; emitter of `v = a + b*f(c + d*i)` functions (sin, cos, rand), 80-120 a second | up to 500 | `particle-dave.asm`, `math-emitter.asm` |
| The ball: position, velocity, constant force, plane collisions; drawn as a filled circle, radius 16 | 1 | `the-ball.asm`, `lib/circles.asm` |
| Shapes for the grid: grid 24x20, circle, circles, spiral, point; images as vertex sets (PUSH logo, the two names, the Revision owl), 490 verts | | `particle-grid.asm`, `bits.asm` |
| Text (credits: code, music, Revision) from RISC OS outline fonts at run time; greets: two 320x256 1 bpp screens behind the rain | | `bits.asm`, `data/gfx` |
| Palettes: a 14-colour ramp + white ball per scene, lerped between scenes | | sequence-data.asm |
| Music: Push.mod (Rhino), 42 patterns of 5.33 s = 224 s | | `data/music` |

Each particle is a 2x2 block at any pixel of 320x256 (MODE 9); the screen is cleared every frame.
The ball and the script never read the particles, so the whole choreography can be computed offline.

## The design

- **Split.** Co-processor: the sequence (as a baked track), the ball, both particle engines; per
  particle it sends x (9 bits), y, colour - 3 bytes over the Tube. Host: Tube reads, plotting,
  erasing, the music (VGI on the 50 Hz interrupt), the ball's circle, text and images.
- **Screen.** Double-buffered in main and shadow RAM (&3000-&7FFF each); no clear (20 KB would
  cost 80-100K host cycles): each buffer keeps a list of what it drew and erases it next time.
  The greets restore their bitmap instead of zero.
- **Numbers: no 16.16.** Positions 16-bit with 7 fraction bits (±256 px, 1/128 px); velocities
  16-bit with ~9 (gravity is 0.01 px/frame^2); 8-bit everywhere else. Square roots and divides
  become tables on |dx|,|dy| (colour: 32x32; push distance: 64x64) and a 1/radius table rebuilt when
  the radius changes; multiplies 8x8 by quarter squares (~40 cycles). The ball: 32-bit (one object).
- **Origins in polar form**, one global angle and scale per frame, instead of Push's Minsky
  steps: with 16-bit origins x>>12 is 0 within ~16 px of the centre (the middle wouldn't turn).
  Exact, no drift. (Fallback: 24-bit origins with Push's own steps, ~50 cycles a particle more.)
- **At 25 Hz** every per-frame rate doubles (Minsky shift one less, velocities and forces per
  frame x2 / x4 as integrated, the lerp factor squared: 0.99^2 = 0.98).
- **Colour.** A particle covers 2 pixels x 2 lines, so dithering inside it gives 5 steps from 3
  colours (c1, c1/c2, c2, c2/c3, c3) for Push's 14; the sets per palette are decided (above).
- **The choreography baked** - from the original itself: tools/arc_record.py reads Push's own
  variables every field in headless Arculator (ball, collider, Minsky shifts, both particle
  arrays, emitter, palette, text, layers), so no Python re-implementation of its script is
  needed for the track. It is a per-frame control track: ball x, y, radius; push centre and radius;
  rotation/expansion; emitter spawns (its rand() too); scene events (make shape n, palette, text).
  ~12-15 KB packed. The same Python model, in the 6502's own fixed point, checks the 6502 frame by
  frame (as tools/sn's probes did for the music).
- **Text and images** pre-rendered: grabbed from the original running in Arculator where possible
  (exactly Push's fonts), vertex sets made offline the way `bits_logo_select_random` makes them.
- **Music**: the SN conversion of Push.mod (space-trip-beeb `tools/sn/push.py`, 50 Hz VGI v3,
  ~16 KB; KC liked it 2026-11-24), on the host's interrupt. The bass mode as chosen there.

## Step 1, the spike: measured (jsbeeb, Master + 65C102 4 MHz, 2026-11-24)

Push's 24 x 20 grid (480) around a ball on an ellipse, both engines' real work, MODE 1 double-buffered:

| version | frames a second | note |
|---|---|---|
| every particle full path, host redraws and erases all | 9.1 | co-processor ~715 cycles a particle (by hand ~680), host ~316 |
| cached output at home, a quarter of origins refreshed a frame | 14.6 | host now the limit (~220 a particle: 106K > 80K) |
| **delta stream**: only changed particles, masked erase | 17.9 | co-processor the limit; host idle ~60% |
| decay on alternate frames (x2), p cached, address only on a new pixel | 21.9 | full path 197 of 480 a frame |
| refresh pre-pass (an eighth a frame), home shortcut, dirty counts | **24.4** (2.05 fields) | free-running flips |
| the same, flips locked to 25 Hz | 22.3 | ~12% of frames take a third field |
| ball at Push's fastest (6.2 px a 25 Hz frame) | 18.2 | full path 237 |

Design changes it forced (in the code, src/para.6502's PASS):
- **Delta drawing.** The co-processor keeps what it last sent each buffer (B0x/B1x) and sends only
  changes: erase old (pattern bit 7, the particle's own pixel mask so neighbours survive) + draw
  new; stream items are address hi (bit 7: line 2 in the next character row), lo, pattern; &FF
  ends a frame. The host keeps no lists.
- **Paths**: origin refresh (an eighth of particles a frame) or ball close -> full; at home (d = 0)
  -> cached; moving -> full on alternate frames, decaying 2 frames' worth (d -= d/32), unchanged
  between; the address is recomputed only for a new pixel or colour.
- **Decay** x 0.984 a 25 Hz frame (= 0.992 at 50 Hz; Push 0.99): slightly slower home. Snap home
  under 1 px.
- Starting the co-processor: the Tube host's action 4 (`&0406`) never returns (it drops into its
  idle loop), so host.6502 does the same steps itself and keeps control (MOS 3.20 addresses).
- R1 (parasite to host, 24-byte FIFO, no host interrupt) is the stream.

Go: the grid is ~25 Hz at full count with a gentle ball; the fast-ball scenes need more (below).

Next tuning (when the engines are real): a RAM queue on the co-processor so it runs on while the
host waits for the flip (it stalls once R1 is full); the push without multiplies (a table of
offsets); the host has ~45% idle - move work there (e.g. the address); fewer particles in the
fastest scenes if still short.

## Estimates (before step 1; superseded above)

65C02 cycles, by hand, ±30%. Host 2 MHz: 80,000 a 25 Hz frame; co-processor 4 MHz: 160,000.

Co-processor, a grid particle (most are outside the ball's reach): ball distance + box reject
50, offset from origin 30, colour table 45, origin (polar: angle, scale, r cos / r sin) 130, lerp
(d - d/128) 60, screen coords + clip + pack 40, Tube writes + loop 45 = **~400**; inside the
push radius (~10%) +180.

Host, a particle: 3 Tube reads with status 30, address from tables 30, pattern (1 in 4 straddle
two bytes) 20, ORA onto two lines 33, keep + erase 40, loop 8 = **~160**.

| | co-processor limit | host limit | particles |
|---|---|---|---|
| 25 Hz | ~370 | ~430 | ~370-430 (Push: 490); ~490 where origins don't turn |
| 50 Hz (not chosen) | ~180 | ~200 | ~180-200 |

Fixed costs in those: music ~1.5K a field, the ball's circle ~3K drawn + erased, interrupts.
Work can move between the two (e.g. the screen address on either side).

Memory. Host: two screens; code &0E00-&2FFF, ANDY, HAZEL (no disc after loading); sideways RAM
for the music, the greets (1 bpp, 10 KB each), text. Co-processor (64 KB): code ~8 KB, tables
~8 KB, particles ~6 KB, shapes ~12 KB, the track ~15 KB: ~50 KB.

## Steps

1. **Spike (go/no-go)**: the co-processor's grid loop (polar origins, colour, lerp), the Tube
   stream, the host's plotter + erase in MODE 1, double-buffered; 490 particles, a fixed ball.
   Measure in jsbeeb (Master + Tube65C102 at 4 MHz, `tubeCpuMultiplier` 1): cycles a particle
   each side, the Tube's cost, the frame rate. Settles the particle count. Then KC's Turbo.
2. **Reference - done (2026-11-24).**
   - `tools/arc_capture.py`: Push in headless Arculator (D:\archie\third-party\arculator-sarah),
     every second field -> work/ref. **A5000 (ARM3)**: Push holds 50 Hz there; on the A3000 it
     drops frames (856-1003 per 1000 fields) and, its motion ticking per frame while its script
     waits in fields, runs 5-15% slow - the A5000 run is the designed choreography. Demo from field
     124 (A5000) for 223.4 s.
   - `tools/arc_record.py`: **Push's own state every field** (work/rec, 66 MB): ball, collider,
     Minsky shifts, both particle arrays, emitter, palette, text, layers, and the logo/owl vertex
     sets after precalc. `tools/rec.py` loads it and prints the demo as segments (17, matching
     sequence-data.asm). This is the oracle, and the source of the track (step 3).
   - `tools/model.py`: the 6502 grid design at 25 Hz in its own numbers (polar origins, s10.6,
     the push table, snap) driven by the recorded ball and collider, scored against Push's
     particles. Origins: median 0.45 px, 95% 1.1 px off Push's Minsky ones. Particles, per scene,
     median 0.6-3.2 px (the morphs worst); the same algorithm in doubles 0.02-3.4 px, so the 25 Hz
     step, not the arithmetic, is most of it. It found the spike's decay too weak (d/32 every
     other frame = 0.969 for Push's 0.961): now d/32 + d/128 (0.9609); with that, alternate-frame
     decay scores as well as every-frame. A morph keeps positions and moves origins (Push's
     add_verts), so a shape event sets d = p - o_new.
   - `tools/mock_mode1.py`: the colours (decided, above).
3. **The track - done (overnight 2026-11-24/25; branch overnight-track, KC to review).**
   `tools/track.py`: Push's recorded state as a 25 Hz frame stream (flags + deltas, 4.75 bytes a
   frame) and 10 shape events, ZX02 in 256-frame chunks (22 KB). model.py --track scores 0.6-4.2
   px median a scene against Push.
4. **Engines - done in jsbeeb (overnight; report docs/report-overnight-2026-11-25.md).** The
   co-processor plays the track (ball, collider, angle/scale, shapes and morphs, palette, the
   grid; free particles with Push's emitters 3, 4, 6), the host draws the ball (EOR), the greets
   (Push's own art, particles EOR over it) and the credits text (cut from the reference); the
   time lock keeps the track on the music's time. Every scene matches the reference by eye
   (work/compare_*.png) where the frame rate allows. **Speed is the open item**: 3.1 fields a
   frame over the demo (16 fps), 21-50 frames per 100 fields by scene (the report's table).
5. **Music - done in jsbeeb**: the Push SN VGI (space-trip-beeb) on the host's VSync interrupt,
   from bank 4 + HAZEL. **Still to do**: the speed (KC's call on the particle count / frame
   rate), KC's Turbo, the release.

## Open

- **Goal (KC 2026-11-25): 25 Hz solid (or thereabouts) with the SOFT bass throughout.** The
  speed audit (docs/audit-speed-2026-11-25.md) orders the levers: A the fast solid ball on top,
  E the shorter lerp tail, D the free-particle fast path, C the shapes to host bank 7 then B the
  co-processor's output queue, F/G per-scene particle counts and ball radius, then the grind.
  Done: A, E, D, C, the decay as one multiply (decision 13); B measured and reverted (+0.3%);
  H, the screen address on the host (+1.3%; the host's idle now 7-26% in the slow scenes);
  H undone 2026-11-26 once the host was the limit (host work -15.7%, co-processor +2.9%).
  The interrupt all the host's own (KC 2026-11-26): IRQ1V, every source but VSync and the bass
  off at its chip, the palette straight to the ULA: the host's interrupt time 7,868 -> 4,619 a frame.
  F (decision 14): per-scene counts fitted for 25 Hz; G (decision 15): the ball x 0.8. The demo
  2.031 fields a frame, every scene 48-50 frames per 100 fields bar one-off pauses.
  Next: KC's eye on the counts; the pauses (the greets' page loads, 13 fields; the credits'
  switch, 7-8); then the grind could give particles back.
- Decision 5 (KC): the SOFT-bass music (96 Hz at a stretch); its timer interrupt to be measured.
- Real hardware: the boot (OSWORD &42 into banks 4-7, the tune's tail in HAZEL and at &0900);
  bank 7 (the shapes) free on KC's Master; BALL at &0A00-&0B96; R2 as the shapes' channel.
