# Speed audit, 2026-11-25: where the cycles go, and what to attack first

KC's goal: **25 Hz solid (or thereabouts) with the SOFT bass throughout.** This audit comes
before the cycle grind: algorithmic and structural levers first. All figures are jsbeeb main (a
Master with the 65C102 at 4 MHz) on branch `overnight-track` at the stuck-particle fix. Shares are
from `tools/prof_para.mjs --by=label` (20,000 samples; `--cpu=host` for the host), and scene
figures are from `work/sw/scenes.mjs` (the whole demo, 100 track frames a row). Cycle costs per
particle are derived from these; I didn't cycle-count them, so treat them as ±20%.

## The budget

A 25 Hz frame is 2 fields: **80,000 host cycles and 160,000 co-processor cycles.** The host
already spends about 7% of that on the MOS interrupt (4%) and the music player (3%). The SOFT
bass needs a timer interrupt, so it will take more host time; that cost is not measured yet.

## Where the demo is now

| Scene (track frame k) | Frames per 100 fields (50 = 25 Hz) | Speed-up needed | Particles on | Full-path a frame | Co-proc waiting | Host waiting |
|---|---|---|---|---|---|---|
| Opening grid (0-900) | 39-49 | 1.0-1.3x | 370-450 | 60-180 | 8-47% | 20-42% |
| Grid, ball (1000-1500) | 23-30 | 1.7-2.2x | 490 | 220-270 | 17% | 38% |
| Grid, ball in (1600-2300) | 27-50 | 1.0-1.9x | 475 | 90-230 | 7-35% | 31-46% |
| Wind tunnel (2500-2800) | 20-23 | 2.2-2.5x | 300-320 free | all | 21% | 45% |
| Orbs (2900-3400) | 26-50 | 1.0-1.9x | 100-360 free | all | 16% | 53% |
| Logos (3500-4200) | 21-27 | 1.9-2.4x | 480-490 | 250-290 | 14% | 26% |
| Greets rain (4400-4700) | 22-25 | 2.0-2.3x | 280-330 free | all | 4% | 60% |
| Credits (4900-5300) | 25-30 | 1.7-2.0x | 490 | 250-260 | 13% | 27% |

"Full path" is a grid particle whose position was recomputed this frame, because it is moving,
near the ball, or its origin was just refreshed. The others cost almost nothing.

### What the profiles say

**1. The two CPUs wait for each other.** In every scene with the ball, the co-processor waits
14-21% of its time on a full FIFO, while the host waits 26-53% on an empty one. The Tube's FIFO
holds 24 bytes (4 particles). So whenever one CPU is busy with work that doesn't touch the FIFO,
the other stalls:
- the host's ball, flip and text block the co-processor;
- the co-processor's track, refresh, emitter and home-particle checks block the host.

In the greets rain (no ball), the co-processor waits only 4%. It is the whole limit there.

**2. The ball is the host's biggest single cost.** It takes 15-18% of all host time in the ball
scenes. The ball is a filled circle, not a sprite. Each row's span is worked out from a
half-width table, with 16-bit clipping per row, and plotted by EOR. Each frame it is drawn twice
into the buffer: the old disc erased, the new one drawn. At the usual 16 px radius that is about
**17,000 cycles a disc, ~35,000 a frame**: 44% of a 25 Hz host frame. The co-processor sits
stalled behind it for most of that time.

**3. A free particle costs ~950 co-processor cycles**, all-in, measured over the greets rain and
the wind tunnel. Of that:
- 34-37% is the physics (velocity, drag, position, the push box);
- 13-15% is the colour and pixel;
- the rest is the delta against the buffer, plus 6 bytes to the host.

At 330 particles that is 310,000 cycles, against a budget of 160,000.

**4. A moving grid particle costs ~1,000 co-processor cycles** on its full path. The logos and
credits do 250-290 of them a frame: 260,000-290,000 cycles, against 160,000. On the host, each
particle that moves costs ~190 cycles to erase and redraw, so the host could take ~360 of them a
frame if it had nothing else to do.

**5. The origin refresh is never wasted work.** The angle turns in every scene, and the scale
changes in most. The refresh updates 1/8 of the origins a frame: about 61 origins
(~15,000 cycles), plus their forced full paths. That 1/8 is also why a fast zoom lags: an origin
can be up to 8 frames old.

## The options, best first

| # | Lever | Where it helps | Estimated gain | Cost / risk |
|---|---|---|---|---|
| A | **A fast, solid ball** (your Q3/Q4). Per-radius span tables (a "sprite" in spans), solid fills (&FF / 0), no per-row clipping arithmetic. It also puts the ball **on top of the particles**. | Every ball scene, both CPUs | Host: ~35,000 → ~8,000 cycles a frame at r 16. The co-processor loses most of its stall. | Small: ~2-4 KB of span tables (host bank 7 or HAZEL) |
| B | **An output queue on the co-processor.** A byte goes to R1 if R1 has room, else into a RAM ring, which is drained a byte at a time inside the particle loop. The 24-byte FIFO then behaves like a frame-sized one, and the two CPUs overlap fully. | All scenes with the ball; track/refresh moments | Removes most of the 14-21% co-processor wait and much of the host's | Needs ~2 KB of co-processor RAM, which is full (below), so it comes after C |
| C | **Free co-processor RAM: move the shapes (10 KB) to host bank 7**, sent over the Tube at each shape event (10 in the demo, at cuts). | Makes room for B (and for D's code) | Enabler | Medium: a host-to-co-processor transfer at the cut, during the clearing frames |
| D | **A free-particle fast path** (your Q6), within Push's motion. See the breakdown below. | Wind tunnel, orbs, greets rain | ~950 → ~550-600 cycles a particle | Small to medium. Velocity at 1/4 rate needs a check against Push (model.py) |
| E | **A shorter lerp tail** (your Q2). Below ~4 px, decay every 4th frame with 4 frames' worth, and snap home at 2 px instead of 1. At sub-pixel steps most updates don't move the pixel, but they still cost a full path. | Every grid scene (the lerp's tail is most of the moving particles) | Perhaps 30-40% fewer full paths in steady scenes; less after a big push | Small. Scored against Push with model.py for drift |
| F | **Per-scene particle counts** (your Q1): coarser grids for the squares and circles, larger steps for the spirals, made in track.py from Push's own shapes. | Whichever scene is still short after A-E | Linear: 490 → 330 is ~1.5x on both CPUs | A choreography change per scene: you pick by eye, and each one goes in decisions.md |
| G | **A smaller ball in the slow scenes** (your Q3) | Ball scenes | After A, ~8% of the host's frame at r 16 shrinks with r² | Choreography; a reserve if A isn't enough |

Then comes **the grind** (beeb-micro-grind) on what's left: PASS, FPASS and the host's loop.

### D, in detail: the extra maths

Push's precision is kept everywhere; what can go is work whose result doesn't change.

- **Most free particles have d = 0.** Only the ball has pushed them. Even so, every frame does
  `p = o + d`, the decay and snap test, and the colour from |d|. With d = 0, p is just o and the
  colour is the resting colour: about −100 cycles.
- **The velocity is updated every frame** (force plus drag), but a particle's velocity changes
  slowly under Push's force and its 1/512-per-tick drag. Updating 1/4 of the particles each
  frame, each with 4 frames' worth (staggered like the grid's alternate frames), would leave the
  position updating every frame, so the motion stays smooth: about −80 cycles. It is checked
  against Push's recorded particles before keeping it.
- **A free particle moves almost every frame**, yet the delta first compares the new pixel with
  its cached column, line and pattern, only to find they changed. Skipping the compare and
  emitting directly saves about −40 cycles.
- **The position is stored as s10.6 about the centre**, then converted to the screen's column,
  sub-pixel and line every frame (adding CX, flipping y). Storing it in screen orientation would
  save a few of those steps: about −30 cycles.

### RAM (your Q5)

**The co-processor is full.** In use, &0800-&F700 of &F800:
- code, 8 KB (the unrolled PASS/FPASS);
- tables, 12 KB (quarter squares, sines, PUSH 4 KB);
- the track's chunks, 12 KB;
- the shapes, 10 KB;
- the particle arrays, 18 KB.

About 300 bytes are free. So the trade of RAM for cycles starts by moving data to the host (C).

**The host has room in sideways RAM:**
- bank 7: 16 KB, untouched;
- ~6 KB free in each of banks 5 and 6, after the greets and texts;
- HAZEL (8 KB), once the last disc access is done; the tune's tail uses 252 bytes of it.

Its main RAM is full: the code, the music at &2000, HOST2 and NIBH, and the two screens.

Once C is done, the freed co-processor RAM buys:
- the output queue (B);
- specialised copies of the passes (free particles with d = 0, grid particles at home);
- if wanted, the track's chunks in host bank 7 as well (another 12 KB).

### Your questions, answered

1. **Fewer particles per scene:** yes, it is F. It's linear on both CPUs, so it's the reliable
   last step. I'd do it after A-E, so we cut only as much as we must.
2. **The lerp:** see E. There are two "catch-ups". The return home is Push's own decay, and its
   tail can end sooner. The origins lag in a fast zoom because of the 1/8 refresh; a faster
   refresh is affordable only after B/D/E free time.
3. **Smaller ball:** a reserve (G). Done first, A gets most of the ball's cost back without
   changing the choreography.
4. **Sprite or circle:** a filled circle, span by span, with per-row clipping, by EOR, drawn
   twice a frame. A should replace it with table-driven solid spans.
5. **RAM:** the co-processor is full; the host's sideways RAM has ~28 KB (above). The trade is
   C, then B and D.
6. **Extra maths:** in the free particles (D). The grid's full path is already lean per particle;
   its waste is particles recomputed for sub-pixel steps (E).

**Ball on top of the particles:** yes. Today it's drawn by EOR, so a particle under it shows as a
hole. A solid fill (OR to colour 3) drawn last, then erased next frame by clearing to colour 0,
puts it on top at the same cost. Clearing could leave a gap where a particle sat under the old
disc. But the collider is about 3x the ball's radius, so anything under the ball has been pushed
and is moving; it is redrawn on its next update. Over the greets we keep EOR (your decision 8), or
put the letters back from the map.

## Suggested order

1. **A**: the fast solid ball on top. Measure.
2. **E**: the shorter lerp tail. Measure, and check it against Push.
3. **D**: the free-particle fast path. Same checks.
4. **C, then B**: the shapes to host bank 7, then the output queue. Measure.
5. **F/G**: per scene, wherever a scene is still under 25 Hz. You choose the counts.
6. The SOFT bass in (decision 5's goal), and its timer interrupt measured. Then the grind.

**Rough outcome** (estimates): A + B bring the ball scenes up by 1.3-1.5x. D brings the
free-particle scenes up by ~1.6x. E brings the steady grid scenes up by 1.2-1.4x. Together they
leave the logos and credits (needing 1.7-2.4x) and the wind tunnel (2.2-2.5x) close to 25 Hz but
probably short. That is where F (a few scenes at ~350 particles) and the grind come in.

## Results

- **A, done (2026-11-25).** The ball is solid, drawn on top of the particles, and table-driven
  (`disc`, BALL at &0A00, 407 bytes). It stays EOR over the greets. Measured at k 1300:
  - the ball's share of host time fell from ~18% to 7%;
  - the co-processor's wait fell from 16.8% to 8.7%.

  The whole demo went from 3.09 to 2.99 fields a frame. The opening grid with the ball (k 100-900)
  is now at 25 Hz, or within 1-6 frames per 100 fields of it (it was 39-49). The co-processor now
  waits only 2-10% in the ball scenes, so it is the limit almost everywhere. E and D are next.
  Stuck-pixel check (bytes steady in one buffer only) matches the baseline: 0-3 bytes.

- **E, done (2026-11-25).** The lerp takes larger steps by distance (decisions.md 11). The time
  lock's skipped frames are made up in the decay: before, the morphs ran at the BBC's frame rate,
  about half Push's speed, and that is what kept the logos and credits slow ("takes time to catch
  up"). Results:
  - the whole demo went from 2.99 to 2.79 fields a frame;
  - the logos and credits, once settled, run at 31-49 frames per 100 fields (were 26-27);
  - the morphs now keep Push's timing (PUSH formed at k 1300, "rhino" readable at k 5100);
  - at the start of a morph, those scenes are slower: 16-19 (were 21-22). There every particle
    is far from home, and the made-up decays add work. That is the remaining target for D-F.

  The first try (the slow steps only below 4 px) gained almost nothing (2.99 to 2.98): in those
  scenes nearly every particle is 16-64+ px from home. Leftover check: 0-1 bytes.

- **D, done (2026-11-25).** The free-particle fast path:
  - velocity every 4th frame (decisions.md 12);
  - d = 0 away from the ball: p = o, the resting colour, no displacement arithmetic;
  - v read straight from its arrays.

  Results:
  - the free scenes run 10-25% faster: wind tunnel 21-25 -> 23-30 frames per 100 fields, orbs
    26-28 -> 28, greets rain 22-25 -> 25-29;
  - the whole demo went from 2.79 to 2.73 fields a frame.

  That is less than the estimate. Over the greets, many particles have been pushed by the ball
  (d not 0), and the pixel and address work remain (profile at k 4600: the position update 15%,
  the pixel 12%, the address 8%).

  To fit it, two things moved, both free in cycles: the track buffer into the unaligned gap after
  the track, and the boot's strings onto the buffer's start (the first chunk unpacks over them).
  The co-processor is full again: its arrays end at &F800.

- **C, done (2026-11-25).** The 10 shapes are now in host bank 7, unpacked (1,536 bytes each,
  15,360 in all; file SR5). At a shape event the co-processor sends `&05 n` and reads the shape's
  1,536 bytes from R2 straight into GRID_R/THL/THH. The host copies them from bank 7 (about
  26,000 host cycles, once per event, like the ZX02 unpack it replaces).
  - The co-processor's arrays now end at &D000: **10 KB free** (&D000-&F800), for B and the
    specialised passes.
  - Checked: the co-processor held each of the 10 shapes byte for byte, in order, at its event
    (and shape 0 again when the demo loops); the per-100-frame table matches D's; stuck-pixel
    check 0 bytes at four points; the boot takes 14.4 s (was ~13: one more 15 KB file).
  - For hardware: bank 7 must be free on the real Master.

- **B deferred; the decay as one multiply instead (2026-11-25).** After A-D the slow scenes'
  co-processor waited only 1-11% on the FIFO (the host idles 30-48%), so the queue had little to
  win. A profile at a morph's start (k 3700, 16 frames per 100 fields) showed **40% in `dloop`**:
  E's made-up decays, repeated up to 8 times. They are now one multiply by 0.9609^n
  (decisions.md 13; tables DFHi/DFLi, 2 KB of the RAM C freed).
  - The whole demo went from 2.74 to 2.59 fields a frame.
  - The morph starts run at 23-26 frames per 100 fields (were 16-19); the logos once settled at
    36-37 (31-33); the credits at 30 (23); the grid with the ball at k 1000-1100 at 32 (26-27).
  - At k 3700 the decay is now ~4-7%, and the co-processor waits 13.5% on the FIFO: B is worth
    doing again, next.
  - Checked: model.py stepmul against Push (as close or closer); the morphs' pictures match the
    build before (work/compareCM.png); stuck-pixel check 0 bytes at four points.

- **B, measured and reverted (2026-11-25).** The output queue (a 4 KB ring; commit 91f007a,
  reverted in 2a4dba2) took the co-processor's FIFO wait to 0, but the whole demo moved only from
  2.592 to 2.585 fields a frame. In the slow scenes the co-processor is the bottleneck; its wait
  was mostly the flip's rounding to whole fields, and the queue's own cost (about 20 cycles a
  queued byte, plus its drains) takes the rest. It also needs a throttle: without one, the
  co-processor ran up to 63 fields ahead, and the picture would trail the music by over a second.
  - Where the time is now: the host idles 25-45% in the slow scenes, the co-processor ~0-10%.
    The levers left are less co-processor work per particle (F: counts; the grind) or moving
    work to the host, where the queue would then earn its place.


- **H, the screen address on the host (2026-11-25, KC: "do 2 first").** The stream's three bytes
  a pixel are now column + &30 (&30-&7F, so the commands below &30 still tell themselves apart),
  row and pattern; the host makes the address (ROWLO + COLLO, PROWH + COLHI, PROWH being ROWHI
  with bit 7 for a pixel that straddles a character row). The co-processor drops the address
  sum and the LCOL/LY compare (the column and row are now what it keeps and compares); the host
  pays about 20 cycles an output.
  - The whole demo went from 2.592 to 2.558 fields a frame (1.3%); the slow scenes gain 1-5
    frames per 100 fields (the wind tunnel at k 2500-2800 25/24/24/29 -> 26/26/24/32; the
    morph starts 23-26 -> 23-27).
  - The host's idle fell 10-13 points (to 7-26% in the slow scenes); the co-processor's wait rose
    1-2 points, so the host is close to being the limit in places.
  - Host memory: the unused NEXTLO/NEXTHI (512 bytes) went, PROWH (256) came; HOST ends at &1E08.
    Co-processor: PROWL/H and PCOLL/H (672 bytes) and the LCOL/LY arrays (1 KB) are free.
  - Checked: stuck-pixel check 0 bytes at k 1500, 4000, 4600, 9720; pictures at k 2400 and 4100
    right, straddling pixels included.
  - Triple buffering: no third 20 KB screen fits (main and shadow hold the two), and B measured
    what it would buy (the co-processor never waiting on the host's flip): +0.3%.

- **F, per-scene counts (2026-11-25, KC: "the more realistic particle counts for the heaviest
  scenes first"; decisions.md 14).** Half of Push's particles in the scenes under 30 frames per
  100 fields: the morph chain from k 3460, the two credits chains, and the three emitters.
  - The whole demo went from 2.558 to 2.175 fields a frame. Per 100 fields: the wind tunnel
    24-26 -> 38-44, the ball's emitter 28-35 -> 47-50, the morph starts 23-26 -> 42-46 (settled
    37 -> 49-50), the greets rain 26-30 -> 44-50, the credits 25-31 -> 42-50.
  - Per-shape subsets were tried first: even in every shape, but the rank pairing between shapes
    sent particles on new paths and the morphs lost Push's swirls (work/sw/compare_counts.png). One
    subset per chain, even in all its shapes at once, keeps Push's paths exactly; the speed is
    the same (2.177 vs 2.175).
  - Still under 45: the wind tunnel (38-44, ~170 particles: ~1200 co-processor cycles each, worth
    a profile), the morph starts (42-46), and the untouched PUSH logo (32-45) and first spiral
    with the ball (35-42).
  - Checked: stuck-pixel check 0 bytes at fields 4000, 6000, 7000, 9720; the morphs against
    Push's counts side by side (work/sw/compare_counts2.png).

- **The wind tunnel profiled; F deepened, G (2026-11-25, KC: "needs to be faster").**
  - Profile at k 2600: each CPU waited ~27-29% on the other. The host draws the ball (~19% of
    its time), the FIFO fills and the co-processor stalls, then the host waits for it.
  - B again on top of F: the stall went, but the queue cost ~22% of the co-processor (every
    wind-tunnel particle moves every frame: 6 bytes each); the wind tunnel 38-44 -> 41-46, the
    demo 2.175 -> 2.157. With the smaller ball the queue adds nothing (2.144 -> 2.142): not kept.
  - G, the drawn ball x 0.8 (decisions.md 15): 2.175 -> 2.144; the wind tunnel 41-45.
  - F deepened (decisions.md 14): a trial at lower counts gave each scene's cost per particle
    (two points each); the fractions are fitted for 2.0 fields a frame. The demo 2.031 fields a
    frame; every scene 48-50 frames per 100 fields bar one-off pauses:
    - the greets' page loads: 13 fields at k 4293, 4302 and 4558 (the rain itself holds 25 Hz);
    - the credits' shape and engine switch at k 4825-4829: 7-8 fields;
    - the wind tunnel: a 3-field frame in 16.
  - Seen against Push's counts (work/sw/compare_counts3.png): sparser, the shapes and morph
    paths Push's; the opening grid at 0.42 loses its square lattice (the subset must also suit
    the PUSH logo it morphs into).

- **The shapes made coarser by Push's own routines (2026-11-25, KC: the opening grid must read
  like a grid; the spiral's gaps irregular).** Subsets of Push's particles lose a lattice's lines
  and leave gaps along a spiral's arm. Push makes these shapes with routines (make_circle,
  make_spiral, make_circles, make: particle-grid.asm), and each of the six fits its recorded
  shape to rounding (99% within 0.8 px) once placed by a similarity, which gives the track's
  scale and angle; tools/track.py makes them again with coarser parameters (decisions.md 14).
  - A coarser star or spiral needs its own spacing: the star's rays read as lines only while a
    ray's points are closer than the rays (16 rays, rings 10.8 px apart), a spiral only while
    its points along the arm are closer than its arms (5.8 turns at 176 points).
  - A chain's counts never rise from shape to shape (the co-processor does not start a particle
    that becomes live at a morph): 177, 176, 176, 168, as Push's own 489, 490, 490, 480 fall.
  - The demo 2.034 fields a frame (2.031 before); stuck-pixel check 0 bytes at fields 1500,
    4000, 7000, 9720; work/sw/compare_counts6.png and shapes_coarse.png.

- **The collider x 0.8 (2026-11-25, KC's trial; decisions.md 16).** 2.034 -> 2.028 fields a
  frame; the ball scenes +1 frame per 100 fields at most (fewer particles pushed, fewer full
  paths: 93 -> 90 a frame at k 1000). Stuck-pixel check 0 bytes at four points;
  work/sw/compare_coll.png.
