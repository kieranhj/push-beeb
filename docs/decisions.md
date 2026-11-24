# Decisions

KC's decisions are in PLAN.md ("Decisions"). This file holds the ones taken without KC (Status
**TAKEN**: provisional, for review) and their fate.

| # | Decision | Options | Why this one | Status |
|---|---|---|---|---|
| 1 | Palette lerps snap: each frame takes the named palette nearest the lerped contents, so a lerp switches about half way (a fade to black goes black half way) | snap at the start / middle / end; a dithered fade | MODE 1 stock has no fades (KC); the middle keeps each scene's colours longest on both sides | TAKEN 2026-11-24 (overnight) |
| 2 | The free particles' emitters run on the 6502 from their config (3 on the ball, 4 greets rain, 6 wind tunnel) and its own random numbers, not baked spawns | bake every spawn (~60 KB); run the emitter | the spawns are random in Push too; baking them costs far more than the co-processor has | TAKEN 2026-11-24 (overnight) |
| 3 | The fire spiral has 490 particles, not Push's 500 | 500 (another 10 slots, recorded separately) | the recording reads 490 slots; 10 of a 500-dot spiral are not missed | TAKEN 2026-11-24 (overnight) |
