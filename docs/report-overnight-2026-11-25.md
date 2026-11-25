# Overnight report, 2026-11-24/25: the whole demo plays

**Where it ended.** Push plays start to finish on the Master Turbo in jsbeeb. Every scene is
driven by Push's own recorded choreography: the grid scenes, morphs and logos, the wind tunnel,
the orb emitter, the greets rain with both greets screens, and the credits text. The ball and
palettes are in, and the SN version of the music plays throughout. Every scene matches the
Archimedes reference by eye where the frame rate allows. **The open item is speed:** the demo
averages 3.1 fields a frame (16 fps), and the busy scenes run at 10-20 fps. The time lock keeps
the choreography on the music's beat by skipping frames, so it stays in step but looks choppy.
How to get to 25 Hz is your call (below). Nothing has been merged, and the branch has no remote.

**Try it:** the WIP published after step 3 (before the greets and text), on your phone:

https://bbc.xania.org/?disc=https://bitshifters.github.io/content/wip/push-beeb-wip.ssd%3Fv%3D2bb43a2&autoboot&model=Master&coProcessor=true

A newer WIP with the greets and text is linked at the end if it was published. The local disc is
`build/push.ssd` (branch `overnight-track`; build with `python tools/build.py`). It boots in
about 13 s; before tonight's change the load was 43 s.

## What was built, and what proves it

| Step | What | Check |
|---|---|---|
| 1 | `tools/track.py`: Push's recorded state (A5000) as a 25 Hz stream, 4.75 bytes a frame, plus 10 shape events; ZX02, 22 KB | `model.py --track`: 0.6-4.2 px median a scene against Push (0.6-3.2 straight from the recording) |
| 2 | The co-processor plays the track: ball, collider, angle and scale, shapes and morphs (keep/reset/point), palette. The host draws the ball (EOR) and sets the palette | `tools/shots.mjs` + `compare_ref.py`, whole demo: the grid scenes match (`work/compare_a.png`, `_b`, `_f`) |
| 3 | Free particles: Push's `particle_dave` tick and emitters 3 (orbs), 4 (greets rain), 6 (wind tunnel); pool 400 | Wind tunnel and orbs match the reference; Push's recorded particles are spread the same way (`work/dave_all.png`) |
| 4 | Greets: Push's own `greetz_1/2_alt.png` art, loaded into each buffer at its cut, with particles drawn by EOR over it. Credits text ("code", "music", "presented at revision 2024"), cut from the reference and sliding in on Push's y | Greets match almost pixel for pixel (`work/compare_c.png`); texts 5-7 slide and sit as Push's do (`work/compare_e.png`) |
| 5 | Music: the Push SN VGI (vgm-player-bbc, beebasm) on the host's VSync event; the tune is in bank 4 with its tail in HAZEL | 2,500 SN writes per 5 s, at a steady 25.0 fps at the start |
| - | Time lock: the host reports the fields each frame took over R1, and the co-processor reads but does not draw track frames to catch up | The track frame is within 2-3 of the music's position at every shot across the demo |
| - | Boot: sideways files via *LOAD to the host plus OSWORD &42, instead of *SRLOAD; the co-processor's zeroed arrays are no longer on the disc | Boot 43 s → 13 s |

### Speed, measured (jsbeeb, frames per 100 fields; 50 = 25 Hz)

| Scene (track frame k) | Frames per 100 fields | Co-processor waiting on the FIFO | Host waiting on data |
|---|---|---|---|
| Opening grid (start) | 50 | - | - |
| Grid, ball through (k 1800) | 46-50 | 6-12% | ~60% |
| Wind tunnel, free (k 2600) | **21** | 16% | ~28% |
| Orbs, free (k 3400) | 27 | 10% | ~35% |
| Grid logo (k 3800) | 27 | 3% | ~15% |
| Greets rain, free (k 4600) | 26 | 1% | ~32% |
| Credits, grid (k 5100) | 26 | 4% | ~11% |

Whole demo: 3,422 frames in 10,659 fields (3.11 fields a frame). Co-processor profile
(`tools/prof_para.mjs --at=K --by=label`): in the free scenes, FPASS's integration and pixel
sections take about 48% and waiting on the FIFO 16%.

My estimate from the code: about 650 co-processor cycles per free particle and about 160 host
cycles (erase, draw and six R1 reads). That puts 400 always-moving particles at 25 Hz near the
limit of both CPUs. Tightening FPASS would gain 10-15%, not the 2x the free scenes need. So the
real lever is a design choice, and it's yours:

- **(a)** fewer free particles: about 200-250 would roughly fit 25 Hz;
- **(b)** accept 12.5 Hz in the free scenes (a steady 4 fields a frame, rather than the skipping
  time lock);
- **(c)** move part of each particle's work around (for example, half the particles' physics on
  alternate frames).

The grid scenes run at 13-25 fps, depending on how much moves.

### Effects of the low frame rate (they go away at 25 Hz)

- **Greets rain:** in skipped frames the emitter and physics stand still, so the rising stream is
  laid down at the BBC's frame rate. Its shape differs from Push's (decision 6).
- **Logo zooms:** origins are refreshed for 1/8 of the particles per drawn frame, so a fast zoom
  shows the logo smaller until it settles (compare_e rows 1-2).

## Decisions TAKEN: please review (docs/decisions.md)

| Row | Decision |
|---|---|
| 1 | Palette lerps snap to the nearest named palette, about half way through |
| 2 | Emitters run on the 6502 with its own random numbers (spawns are not baked) |
| 3 | The fire spiral has 490 particles (Push: 500) |
| 4 | Free-particle pool of 400 (Push: 500) |
| 5 | The music is the 50 Hz VGI with periodic-noise bass (not the 96 Hz or SOFT-bass versions) |
| 6 | The time lock (skip track frames to keep the music's time) |
| 7 | **Fire: resting particles at Full**, so the whole spiral shows. In Push its resting colour is near black, and only the particles the ball displaces glow. Does your "Full" choice cover this scene? |
| 8 | Particles are drawn by EOR over the greets, so they show in the complement colour on a letter |
| 9 | The greets picture loads whole at each cut (~0.2 s of host time, three times in the demo) |
| 10 | The text is redrawn 4 rows a frame, so a hole an erase leaves lasts up to ~6 frames |

None of these is behind a switch yet. Each is a small change once you decide.

## Gates waiting on hardware (your Turbo)

- The boot: *LOAD to host &3000 then OSWORD &42 into banks 4, 5 and 6. The tune's tail goes to
  &0900 and then into HAZEL (&C000), which is the DFS's workspace; we use it only after the last
  disc access.
- Everything Tube-timed: the R1 FIFO behaviour and the frame rates above are jsbeeb's.
- Whether the Master's four sideways banks are all free on your machine (the demo uses 4, 5, 6).

## What is open (resume point)

Speed (your call above), then the TAKEN rows, then real hardware.
`docs/brief-overnight.md`'s resume point is step 4 done → the speed work.

## Branch ledger

| Branch | Head | Merged | Pushed | Published |
|---|---|---|---|---|
| `overnight-track` (push-beeb) | see `git log -1` (steps 1-5 + this report) | no (master is `e289f14`) | no (no remote) | WIP from `2bb43a2` (step 3), per your "publish WIPs after each step" |
| bitshifters.github.io `master` | `20f7fcb` "Push BBC WIP: the whole demo plays..." | - | yes | push-beeb-wip.ssd, served hash checked |

Its unrelated modified START_HERE.md was left alone.
