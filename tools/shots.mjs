// shots.mjs - the BBC at chosen track frames, screenshotted (jsbeeb, Master + 65C102), for side by
// side with Push's reference frames (tools/compare_ref.py).
//
//   node tools/shots.mjs [build/push.ssd] --frames=25,250,1000 [--out=work/bbc]
//
// Track frame k: once the co-processor has read k + 2 track frames (its count at &70; it runs a frame
// ahead of the display). Also prints the frame rate between the first and last shot.
import { mkdirSync, writeFileSync } from "node:fs";
import { cli } from "./harness.mjs";
import { keys as keyNames, loadMachineSession } from "./jsbeeb_src.mjs";

const { pos, opt } = cli();
const disc = pos[0] || "build/push.ssd";
const frames = String(opt.frames || "25").split(",").map(Number).sort((a, b) => a - b);
const out = opt.out || "work/bbc";
mkdirSync(out, { recursive: true });

const MS = await loadMachineSession();
const s = new MS("Master", { tube: true });
await s.initialise();
const cpu = s._machine.processor, K = keyNames();
s.loadDisc(disc);
s.keyDown(K.SHIFT); s.reset(true); await s.runFrames(50); s.keyUp(K.SHIFT);
const tube = cpu.tube;
const shown = () => cpu.readmem(0x7d) | (cpu.readmem(0x7e) << 8);
const tframe = () => tube.memory[0x70] | (tube.memory[0x71] << 8);
// the boot: the PARA stub uses &70-&77 while it unpacks (CLAUDE.md)
for (let g = 0; !(tube.memory[0x800] === 0xa2 && tframe() < 100) && g < 2000; g++) await s.runFrames(1);
let fields = 0, f0 = null, t0 = null;
for (const k of frames) {
    let guard = 0;
    while (tframe() < k + 2 && guard++ < 200000) { await s.runFrames(1); fields++; }
    if (f0 === null) { f0 = shown(); t0 = fields; }
    const png = await s.screenshot();
    writeFileSync(`${out}/k${String(k).padStart(5, "0")}.png`, png.data ?? png);
    console.log(`k ${k}: track ${tframe()}, shown ${shown()} after ${fields} fields`);
}
if (frames.length > 1) {
    const fr = shown() - f0, fl = fields - t0;
    console.log(`${fr} frames in ${fl} fields: ${(fl / Math.max(1, fr)).toFixed(2)} fields a frame`);
}
