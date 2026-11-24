# push-beeb: start here

Push on the BBC: Bitshifters' Archimedes demo *Push* (Revision 2024) ported to a BBC Master Turbo
(65C102 co-processor for the particles, the host for MODE 1 drawing and the SN music), 25 Hz.
Demo, started 2026-11-24; planning stage.

| | |
|---|---|
| GitHub | none yet |
| Upstream | Push's source: D:\bitshifters\push; the music conversion: D:\beeb\mine\space-trip-beeb\tools\sn\push.py |
| Local path | D:\beeb\mine\push-beeb |
| Branch | master |

## What's in here
- `PLAN.md` (decisions, design, estimates, steps), `CLAUDE.md`
- `src/`, `tools/`, `data/`, `docs/` (empty so far); `work/` (gitignored)

## Status and next steps
- Plan agreed (KC, 2026-11-24): 25 Hz, MODE 1 stock palette, Push's choreography kept.
- Next: step 1 of PLAN.md, the spike - grid loop on the co-processor, Tube stream, host plotter;
  measure in jsbeeb.
