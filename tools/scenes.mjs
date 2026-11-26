// node tools/scenes.mjs [build/push.ssd] > table.txt   (JSBEEB_SRC as the other tools)
// the whole demo, per 100 track frames: frame rate, the engine, particles, ball, and both CPUs' waits
import { keys as keyNames, loadMachineSession } from "./jsbeeb_src.mjs";
const MS = await loadMachineSession();
const s = new MS("Master", { tube: true });
await s.initialise();
const cpu = s._machine.processor, K = keyNames();
s.loadDisc(process.argv[2] || "build/push.ssd");
s.keyDown(K.SHIFT); s.reset(true); await s.runFrames(50); s.keyUp(K.SHIFT);
const T = cpu.tube.memory, h = a => cpu.readmem(a);
const k = () => T[0x70] | T[0x71] << 8, shown = () => h(0x7d) | h(0x7e) << 8;
const st = () => T[0x30] | T[0x31] << 8 | T[0x32] << 16, hst = () => h(0x80) | h(0x81) << 8 | h(0x82) << 16;
const mv = () => T[0x38] | T[0x39] << 8;
import { readFileSync } from "node:fs";
const SYMS = readFileSync("build/push.json", "utf8");
const symv = (name) => { const key = `"${name}": {"value": `; const i = SYMS.indexOf(key); return parseInt(SYMS.slice(i + key.length), 10); };
const OUTH = symv("OUTH");
// the boot: the PARA stub uses &70-&77 while it unpacks (CLAUDE.md)
for (let g = 0; !(T[0x800] === 0xa2 && k() < 100) && g < 2000; g++) await s.runFrames(1);
let seg = null; const rows = [];
const B = 100;
for (let f = 0; f < 11300; f++) {
  await s.runFrames(1);
  const kk = k(); if (kk < 2) continue;
  const b = Math.floor((kk - 2) / B);
  if (!seg || seg.b !== b) {
    if (seg) rows.push(seg);
    seg = { b, f0: f, s0: shown(), st0: st(), h0: hst(), mv0: mv(), n: 0, on: 0, br: 0, cr: 0, modes: new Set(), em: new Set(), tot: 0, rotn: 0, expn: 0 };
  }
  seg.f1 = f; seg.s1 = shown(); seg.st1 = st(); seg.h1 = hst(); seg.mv1 = mv();
  seg.n++; let on = 0; for (let i = 0; i < 490; i++) if (T[OUTH + i] !== 0xff) on++;
  seg.on += on; seg.br += T[0x4f]; seg.cr += T[0x50]; seg.modes.add(T[0x45] & 0x1f); seg.em.add(T[0x75]); seg.tot += T[0x47] | T[0x48] << 8; if (T[0x62] | T[0x63] | T[0x64]) seg.rotn++; if (T[0x44]) seg.expn++;
}
rows.push(seg);
console.log("k      fields frames f/100  on   total ballr collr mode  emit  hostwait%  parawait%  fullpath/frame rot% zoom%");
for (const r of rows) {
  const fl = r.f1 - r.f0 + 1, fr = r.s1 - r.s0;
  // spin loops: host RD wait ~14 cycles/iteration at 2 MHz (40000 a field); para send wait ~14 at 4 MHz (80000 a field)
  const hw = 100 * (r.h1 - r.h0) * 14 / (fl * 40000), pw = 100 * (r.st1 - r.st0) * 14 / (fl * 80000);
  console.log(`${String(r.b * B).padEnd(6)} ${String(fl).padStart(5)} ${String(fr).padStart(5)} ${(100 * fr / fl).toFixed(0).padStart(5)} ${(r.on / r.n).toFixed(0).padStart(5)} ${(r.tot / r.n).toFixed(0).padStart(5)} ${(r.br / r.n / 8).toFixed(1).padStart(5)} ${(r.cr / r.n / 4).toFixed(1).padStart(5)}  ${[...r.modes].join("/").padEnd(5)} ${[...r.em].join("/").padEnd(5)} ${hw.toFixed(0).padStart(6)} ${pw.toFixed(0).padStart(9)} ${((r.mv1 - r.mv0) & 0xffff) / Math.max(1, fr) | 0} ${(100*r.rotn/r.n)|0} ${(100*r.expn/r.n)|0}`);
}
