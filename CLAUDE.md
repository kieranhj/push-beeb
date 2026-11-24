# CLAUDE.md

Push on the BBC: Bitshifters' Archimedes demo *Push* (Revision 2024; source `D:\bitshifters\push`,
ours to use and release) on a **BBC Master Turbo**: the 65C102 co-processor (4 MHz) runs the
particles, the host (2 MHz) draws them in MODE 1 and plays the music. 25 Hz, stock palette.
**`PLAN.md` is the plan** (decisions, design, estimates, steps, status).

**Budget: keep this file small.** Rules, measured facts and traps only.

## Rules

- Decisions are KC's; write them in PLAN.md after.
- **Measure, do not recall**: jsbeeb main (`D:/beeb/third-party/jsbeeb-latest/src`), a Master
  with the Tube65C102 (4 MHz). Hand cycle counts are estimates until measured.
- The choreography is Push's own: derive it from its source, don't invent it.
- Never commit Push's build output or Arculator captures (work/).
- It's a surprise for Rhino: nothing published without KC.

## Build and checks

(none yet - step 1 of PLAN.md)

## Measured

(none yet)

## Traps

- Push's coordinates: origin at the screen centre, y up; 320x256; particles are 2x2 blocks.
