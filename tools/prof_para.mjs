// prof_para.mjs - a statistical profile of the co-processor: where its time goes, by source line.
//
//   node tools/prof_para.mjs [build/push.ssd] [--samples=40000]
//
// Needs build/push.lst (tools/build.py writes it). Samples the 65C102's PC between short runs, maps
// each to the listing line at or below it (Para's section), and adds up macro lines across their
// expansions (they share the text). Shares are of all samples, waits included.
import { readFileSync } from "node:fs";
import { cli, num } from "./harness.mjs";
import { keys as keyNames, loadMachineSession } from "./jsbeeb_src.mjs";

const { pos, opt } = cli();
const disc = pos[0] || "build/push.ssd";
const SAMPLES = num(opt.samples, 40000);

const lst = readFileSync("build/push.lst", "utf8").split(/\r?\n/);
const start = lst.findIndex((l) => l.includes("SECTION Para"));
const lines = [];
for (const l of lst.slice(start)) {
    const m = /^\s+([0-9A-F]{4})  ((?:[0-9A-F]{2} )+)\s*(.*)$/.exec(l);
    if (m) lines.push([parseInt(m[1], 16), m[3].trim()]);
}
lines.sort((a, b) => a[0] - b[0]);
const lineAt = (pc) => {
    let lo = 0, hi = lines.length - 1, r = "?";
    while (lo <= hi) { const m = (lo + hi) >> 1; if (lines[m][0] <= pc) { r = lines[m][1]; lo = m + 1; } else hi = m - 1; }
    return r;
};

const MS = await loadMachineSession();
const s = new MS("Master", { tube: true });
await s.initialise();
const cpu = s._machine.processor, K = keyNames(), tube = cpu.tube;
s.loadDisc(disc);
s.keyDown(K.SHIFT); s.reset(true); await s.runFrames(50); s.keyUp(K.SHIFT);
await s.runFrames(300);
const hist = new Map();
for (let i = 0; i < SAMPLES; i++) {
    await s.runFor(37 + (i % 13));
    const k = lineAt(tube.pc);
    hist.set(k, (hist.get(k) || 0) + 1);
}
[...hist.entries()].sort((a, b) => b[1] - a[1]).slice(0, num(opt.top, 45))
    .forEach(([k, v]) => console.log((100 * v / SAMPLES).toFixed(1).padStart(5), k));
