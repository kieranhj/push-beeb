// probe_spike.mjs - boot the spike on jsbeeb's Master Turbo (Master + 65C102 at 4 MHz) and measure it.
//
//   node tools/probe_spike.mjs [build/push.ssd] [--seconds=20] [--shot=work/spike.png]
//
// Reports frames drawn (the host's counter), fields a frame, and how long each side spent waiting on
// the Tube's R1 (the host for data, the co-processor for room): whichever waits less is the limit.
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { cli, num } from "./harness.mjs";
import { keys as keyNames, loadMachineSession } from "./jsbeeb_src.mjs";

const { pos, opt } = cli();
const disc = pos[0] || "build/push.ssd";
const SECONDS = num(opt.seconds, 20);

const MS = await loadMachineSession();
const s = new MS("Master", { tube: true });
await s.initialise();
const cpu = s._machine.processor, K = keyNames();
const tube = cpu.tube;
if (!tube) throw new Error("no co-processor fitted");
console.log(`co-processor: ${tube.model?.name ?? "?"} at ${tube.model?.clockMhz ?? "?"} MHz`);
s.loadDisc(disc);
s.keyDown(K.SHIFT); s.reset(true); await s.runFrames(50); s.keyUp(K.SHIFT);

const host = (a) => cpu.readmem(a);
const para = (a) => tube.memory[a];
const r24 = (rd, a) => rd(a) | (rd(a + 1) << 8) | (rd(a + 2) << 16);
const snap = () => ({ frames: host(0x7d) | (host(0x7e) << 8), hs: r24(host, 0x80), ps: r24(para, 0x30),
    pframes: para(0x2c) | (para(0x2d) << 8) });

// wait for it to start drawing
for (let i = 0; i < 400 && snap().frames < 2; i++) await s.runFrames(5);
const a = snap();
if (a.frames < 2) { console.log("never started drawing"); process.exit(1); }
await s.runFrames(SECONDS * 50);
const b = snap();
const fr = b.frames - a.frames, fields = SECONDS * 50;
console.log(`${fr} frames in ${SECONDS} s: ${(fr / SECONDS).toFixed(2)} fps, ${(fields / fr).toFixed(2)} fields a frame`);
console.log(`co-processor frames: ${b.pframes - a.pframes}`);
// spins: host RD loop ~11 cycles at 2 MHz; co-processor EMIT loop ~11 at 4 MHz
const hsec = (b.hs - a.hs) * 11 / 2e6, psec = (b.ps - a.ps) * 11 / 4e6;
console.log(`host waited for data: ${(100 * hsec / SECONDS).toFixed(1)}% of the time; co-processor waited for room: ${(100 * psec / SECONDS).toFixed(1)}%`);
// the full path's share: the co-processor's 16-bit count over 2 s
{
    const m0 = para(0x38) | (para(0x39) << 8), f0 = snap().pframes;
    await s.runFrames(100);
    const m1 = para(0x38) | (para(0x39) << 8), f1 = snap().pframes;
    console.log(`full path: ${(((m1 - m0) & 0xffff) / Math.max(1, f1 - f0)).toFixed(0)} particles a frame (of 480)`);
}
if (opt.shot) {
    mkdirSync(dirname(opt.shot), { recursive: true });
    const png = await s.screenshot(); writeFileSync(opt.shot, png.data ?? png);
    console.log(`screenshot: ${opt.shot}`);
}
