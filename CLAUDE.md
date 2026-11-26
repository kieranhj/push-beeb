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
- Headless checks wait for the boot (tube &0800 = &A2 and the track frame at tube &70 small):
  the PARA stub uses zero page &70-&77 while it unpacks.
- It's a surprise for Rhino: nothing published without KC.

## Build and checks

```
python tools/build.py                              # -> build/push.ssd (+ push.lst, push.json)
node tools/probe_spike.mjs --seconds=20 --shot=work/spike.png   # fps, waits, full-path count
node tools/prof_para.mjs                           # the co-processor's time by source line
python tools/arc_record.py                         # Push's state every field (A5000) -> work/rec
python tools/rec.py                                # ... as segments
python tools/model.py --variant=fixed              # the 6502 design scored against it
python tools/arc_capture.py --every=2              # Push's frames -> work/ref; mock_mode1.py
```
Arculator: the headless build in D:\archie\third-party\arculator-sarah (its mcp/ client), DLLs
from C:\msys64\ucrt64\bin.
jsbeeb via `JSBEEB_SRC=D:/beeb/third-party/jsbeeb-latest/src`; a Master fits the 65C102 at 4 MHz.

## Measured (jsbeeb main 2.22.1+c97b2c7)

- Push on the A5000 (ARM3) holds 50 Hz; on the A3000 it drops frames, and its motion ticks per
  frame while its script waits in fields - record on the A5000 (the designed choreography).
- The spike: 480 grid particles at 24.4 fps free-running, 22.3 locked (PLAN.md step 1 table).
- Boot (Toob / Rose recipe; src/boot.6502, decision 19): !BOOT prints the stamp (INFO) and *RUNs
  PUSH, which checks for the co-processor, unpacks the host's files (ZX02) and *RUNs PARA, which
  unpacks the co-processor's program; that points the host's WRCHV at HOST (OSWORD 6) and sends one character; the host clears the Tube's
  interrupt enables (&0F to &FEE0), drains, says &A5 on R4 first, the co-processor acks. (The
  Tube host's &0406 action 4 never returns - it drops into its idle loop.)

## Traps

- The host takes every interrupt itself (IRQ1V: the bass, then VSync; all else off at its chip):
  nothing may rely on the MOS's interrupt work (VDU 19, TIME, keys, the sound driver, events).

- The co-processor must not write R4 before the host's hello: the host OS takes it as a
  system-control byte and the boot wedges (Rose).
- Baron: branches go out of range easily in the long PASS macro - use `bcc @+ : jmp x`.

- Push's coordinates: origin at the screen centre, y up; 320x256; particles are 2x2 blocks.
- Sideways RAM at boot: *SRLOAD from the co-processor took 35 s for 38 KB in jsbeeb, and OSWORD
  &42 from co-processor memory hangs; *LOAD to host &3000 + OSWORD &42 host-to-host takes ~6 s.
- Baron: a label in another SECTION is not visible (sizes go through build/sizes.6502); two
  `.@` close together make `beq @+` land on the wrong one - name the label.
- The host must never wait on R1 h->p (the co-processor drains it only at frame starts while it
  may be filling the FIFO): the field count is sent only when the latch is free (fpend).
