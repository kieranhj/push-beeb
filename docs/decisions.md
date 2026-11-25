# Decisions

KC's decisions are in PLAN.md ("Decisions"). This file holds the ones taken without KC (Status
**TAKEN**: provisional, for review) and their fate.

| # | Decision | Options | Why this one | Status |
|---|---|---|---|---|
| 1 | Palette lerps snap: each frame takes the named palette nearest the lerped contents, so a lerp switches about half way (a fade to black goes black half way) | snap at the start / middle / end; a dithered fade | MODE 1 stock has no fades (KC); the middle keeps each scene's colours longest on both sides | TAKEN 2026-11-24 (overnight) |
| 2 | The free particles' emitters run on the 6502 from their config (3 on the ball, 4 greets rain, 6 wind tunnel) and its own random numbers, not baked spawns | bake every spawn (~60 KB); run the emitter | the spawns are random in Push too; baking them costs far more than the co-processor has | TAKEN 2026-11-24 (overnight) |
| 3 | The fire spiral has 490 particles, not Push's 500 | 500 (another 10 slots, recorded separately) | the recording reads 490 slots; 10 of a 500-dot spiral are not missed | TAKEN 2026-11-24 (overnight) |
| 4 | The free particles' pool is 400 (Push: 500) | 500 (the co-processor's per-particle cost then needs ~1.3 frames in the full scenes) | 400 of 490 slots fit memory and time better; to measure (step 3) | TAKEN 2026-11-24 (overnight) |
| 5 | The demo's music is the 50 Hz Push SN VGI (space-trip-beeb tools/sn/push.py, KC liked it 2026-11-24), periodic-noise bass, no B key | the 96 Hz version (needs a timer IRQ); the SOFT bass (a timer IRQ) | the plain VGI on the 50 Hz VSync event costs nothing else; the bass options can come later | TAKEN 2026-11-24 (overnight) |
| 6 | Time lock: when a frame takes more than 2 fields, the co-processor reads (does not draw) track frames to catch up, so the choreography stays on the music's time; particle physics simply steps less often then | let the demo slow down (Push on an A3000 does: 5-15%) | the music is fixed-rate; scenes must change on its beats. Measured cost: while frames are skipped the free particles' emitters and physics stand still, so the greets rain's stream (k 4300-4800) is laid down at the BBC's frame rate and its shape differs from Push's | TAKEN 2026-11-24 (overnight) |
| 7 | Fire (and any palette whose resting colour is near black in Push): resting particles are drawn at Full like every other scene, per KC's colour decision - so the fire spiral shows whole, where Push shows only the particles the ball displaces | draw resting particles of the fire scene in colour 0 (invisible, as Push) | KC chose Full for resting particles; whether that covers fire is for KC | TAKEN 2026-11-25 (overnight), please check |
