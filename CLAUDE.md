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

```
python tools/build.py                              # -> build/push.ssd (+ push.lst, push.json)
node tools/probe_spike.mjs --seconds=20 --shot=work/spike.png   # fps, waits, full-path count
node tools/prof_para.mjs                           # the co-processor's time by source line
```
jsbeeb via `JSBEEB_SRC=D:/beeb/third-party/jsbeeb-latest/src`; a Master fits the 65C102 at 4 MHz.

## Measured (jsbeeb main 2.22.1+c97b2c7)

- The spike: 480 grid particles at 24.4 fps free-running, 22.3 locked (PLAN.md step 1 table).
- The Tube host's &0406 action 4 (execute) never returns: host.6502 does its steps itself.

## Traps

- Baron: branches go out of range easily in the long PASS macro - use `bcc @+ : jmp x`.

- Push's coordinates: origin at the screen centre, y up; 320x256; particles are 2x2 blocks.
