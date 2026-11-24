# CLAUDE.md

Push on the BBC: Bitshifters' Archimedes demo *Push* (Revision 2024; source `D:\bitshifters\push`,
ours to use and release) on a **BBC Master Turbo**: the 65C102 co-processor (4 MHz) runs the
particles, the host (2 MHz) draws them in MODE 1 and plays the music. 25 Hz, stock palette.
**`PLAN.md` is the plan** (decisions, design, estimates, steps, status).

**Budget: keep this file small.** Rules, measured facts and traps only.

## Rules

- **The four rules** (beeb-port-kit PORTING.md §1): the original is the specification; deviations
  are agreed before they are built and written down after; no hardware abstraction layer, one
  layer at a time, visible in the emulator before the next; measure, do not recall.
- Decisions are KC's; write them in PLAN.md after.
- Kit: `D:\beeb\mine\beeb-port-kit` (skills copied into `.claude/skills`); Tube prior art: Rose
  `D:\archie\mine\Rose\bbc\docs\tube.md` (and its build/*-tube), `D:\beeb\mine\tube-demo`.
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
- Boot (Toob / Rose recipe): !BOOT is the co-processor's program; it *LOADs HOST to FFFF0E00,
  points the host's WRCHV at it (OSWORD 6) and sends one character; the host clears the Tube's
  interrupt enables (&0F to &FEE0), drains, says &A5 on R4 first, the co-processor acks. (The
  Tube host's &0406 action 4 never returns - it drops into its idle loop.)

## Traps

- The co-processor must not write R4 before the host's hello: the host OS takes it as a
  system-control byte and the boot wedges (Rose).
- Baron: branches go out of range easily in the long PASS macro - use `bcc @+ : jmp x`.

- Push's coordinates: origin at the screen centre, y up; 320x256; particles are 2x2 blocks.
