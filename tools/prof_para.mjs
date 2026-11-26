// prof_para.mjs - a statistical profile of the co-processor: where its time goes, by source line.
//
//   node tools/prof_para.mjs [build/push.ssd] [--samples=40000] [--at=K] [--by=label] [--cpu=host]
//
// --cpu=host: the host instead (sections Host, Host2 and Ball; the music player at &2000-&2BFF, the MOS
// and its interrupt code at &8000 up, and the rest by region).
// --at=K: start sampling once the co-processor's track frame (&70) reaches K. --by=label: add up
// by the nearest label above each line (a routine or a macro's local label) instead of by line.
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
const HOST = opt.cpu === "host";
// the listing lines of the sections profiled (Para, or Host + Host2)
const secs = HOST ? ["SECTION Host,", "SECTION Host2", "SECTION Ball"] : ["SECTION Para"];
const body = [];
for (const name of secs) {
    const i = lst.findIndex((l) => l.includes(name));
    const j = lst.findIndex((l, n) => n > i && l.includes("ENDSECTION"));
    body.push(...lst.slice(i, j < 0 ? undefined : j));
}
const lines = [];
for (const l of body) {
    const m = /^\s+([0-9A-F]{4})  ((?:[0-9A-F]{2} )+)\s*(.*)$/.exec(l);
    if (m) lines.push([parseInt(m[1], 16), m[3].trim()]);
}
// the labels, for --by=label: each address's nearest label line above it in the listing
const labels = [];
{ let cur = "?";
  for (const l of body) {
    const lab = /^\s+([0-9A-F]{4})  \.(\S+)/.exec(l);
    if (lab && !lab[2].startsWith("@")) cur = lab[2];
    const m = /^\s+([0-9A-F]{4})  ((?:[0-9A-F]{2} )+)/.exec(l);
    if (m) labels.push([parseInt(m[1], 16), cur]);
  }
  labels.sort((a, b) => a[0] - b[0]); }
lines.sort((a, b) => a[0] - b[0]);
const region = (pc) => pc >= 0x8000 ? (pc >= 0xc000 ? "MOS" : "sideways") : pc >= 0x2000 && pc < 0x2c00 ? "music player" : null;
const lineAt = (pc) => {
    if (HOST && region(pc)) return region(pc);
    const L = opt.by === "label" ? labels : lines;
    let lo = 0, hi = L.length - 1, r = "?";
    while (lo <= hi) { const m = (lo + hi) >> 1; if (L[m][0] <= pc) { r = L[m][1]; lo = m + 1; } else hi = m - 1; }
    return r;
};

const MS = await loadMachineSession();
const s = new MS("Master", { tube: true });
await s.initialise();
const cpu = s._machine.processor, K = keyNames(), tube = cpu.tube;
s.loadDisc(disc);
s.keyDown(K.SHIFT); s.reset(true); await s.runFrames(50); s.keyUp(K.SHIFT);
await s.runFrames(300);
// (the PARA stub's zero page reads as a large frame number while it unpacks: wait for the demo first)
while (!(tube.memory[0x800] === 0xa2 && tube.memory[0x70] >= 2 && tube.memory[0x70] < 20 && tube.memory[0x71] === 0)) await s.runFrames(1);
if (opt.at) while ((tube.memory[0x70] | (tube.memory[0x71] << 8)) < num(opt.at, 0)) await s.runFrames(25);
const hist = new Map();
for (let i = 0; i < SAMPLES; i++) {
    await s.runFor(37 + (i % 13));
    const k = lineAt(HOST ? cpu.pc : tube.pc);
    hist.set(k, (hist.get(k) || 0) + 1);
}
[...hist.entries()].sort((a, b) => b[1] - a[1]).slice(0, num(opt.top, 45))
    .forEach(([k, v]) => console.log((100 * v / SAMPLES).toFixed(1).padStart(5), k));
