# Brief: overnight 2026-11-24/25 - the track and the engines

KC is away until the morning ("continue as far as you can without me ... write a report").
Branch `overnight-track`, off `e289f14` (the step 2 WIP KC last saw). Not merged, not pushed.
Publishing: KC's standing instruction is a WIP after each step (2026-11-24), so a step that is
finished and verified in jsbeeb is published to push-beeb-wip.ssd; the report lists each.

Report: `docs/report-overnight-2026-11-25.md`. Decisions not settled by Push or KC: taken, in
`docs/decisions.md` with Status TAKEN.

## Steps

1. **The track** (`tools/track.py`): from the A5000 recording (work/rec) per 25 Hz frame - the
   ball (x, y, r), the push collider (x, y, r), the rotation/expansion as a global angle and scale,
   the palette, the layers (grid / free / text / greets), shape events (new origins), the free
   particles' spawns. Packed for the co-processor. Check: tools/model.py driven by the track, not
   the recording, scores as before.
2. **The co-processor plays the track** for the grid scenes: ball, collider, angle/scale, shape
   events (polar origins from the track); the host draws the ball and sets the palette. Check:
   jsbeeb against the model (positions) and the reference frames (look).
3. **Free particles** (Push's particle_dave + emitter: spawns from the track).
4. **Text and greets** (pre-rendered from the reference captures).
5. **Music** (the Push SN VGI on the host).

Resume point: **step 3** (steps 1, 2, 5 done and in jsbeeb: the track plays, grid scenes match the reference to 66 s, the music runs at 25 fps; free particles built, not yet checked): run tools/shots.mjs + compare_ref.py over the whole demo (work/compare_[ab].png), fix the free-particle scenes, then step 4 (text, greets).
