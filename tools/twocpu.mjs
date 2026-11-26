// twocpu.mjs - the grind's instruments for a two-CPU demo: the equivalence check and the profile.
//
//   node tools/twocpu.mjs record DISC [--frames N] [--out F.json]
//   node tools/twocpu.mjs compare CTL TEST [--frames N]
//   node tools/twocpu.mjs profile DISC [--cpu para|host] [--stretches K:N,...] [--out PC.json]
//
// DISC is a bench build (tools/build.py --bench: BENCH=1, the time lock on a fixed schedule, so a
// faster build plays exactly the same frames as its control). Its symbols are the dump beside it
// (<stem>.symbols.json: push.symbols.json) and the listing (<stem>.lst: both CPUs' sections).
//
// record: boots DISC and runs the demo through its loop (N co-processor frames, default 5100: the
//   bench skips one track frame in 8, so the 5588-frame track loops at frame ~4970), hashing
//     - the co-processor's particle state (ARRAYS .. ARRAYS_END) at each frame's start (frame_loop)
//     - the host's drawn buffer (&3000-&7FFF as the CPU sees it, the ball drawn) and the palette it
//       is about to show, at each flip (the host's `flip`, once a frame)
//   in order. Timing is not compared: only what each frame computed and drew.
// compare: records CTL and TEST (two processes at once) and compares them frame by frame; the
//   first difference is reported with both frames. Exit 0 same, 1 different, 2 could not judge.
// profile: each instruction's cycles by address and phase, over STRETCHES (track frame K for N
//   co-processor frames; default the heavy scenes), for --cpu para (the 65C102's own cycles, 4 MHz)
//   or host (2 MHz): phase "wait" for the Tube polling loops (a `bit` of a Tube status register
//   and its branch, found in the CPU's listing, up to the branch's target) and the host's 25 Hz
//   lock (flip's spin), "irq" inside a host interrupt (the MOS, the music, the bass), else "run".
//   A pass is a co-processor frame. The last JSON line: perPass.work = run cycles a frame (irq
//   and wait excluded: the music's interrupts come per field, so a faster build has fewer a frame).
//   --out writes grind.py's --profile format ({passes, pc: {"phase:addr": cycles}}).
//
// Measured 2026-11-25 on jsbeeb main (see docs/grind/README.md and the commit): determinism, run
// twice on one image.
import { readFileSync, writeFileSync, existsSync, statSync } from "node:fs";
import { createHash } from "node:crypto";
import { spawn } from "node:child_process";
import path from "node:path";
import { keys as keyNames, loadMachineSession } from "./jsbeeb_src.mjs";
import { IrqTracker, cpuCycles } from "./irqprofile.mjs";

const argv = process.argv.slice(2);
const mode = argv[0];
const opt = (name, dflt) => { const i = argv.indexOf(name); if (i < 0) return dflt; const v = argv[i + 1]; argv.splice(i, 2); return v; };
const OUT = opt("--out", null), FRAMES = parseInt(opt("--frames", "5100"), 10), CPU = opt("--cpu", "para");
const STRETCHES = opt("--stretches", "700:100,1700:100,3000:100,3700:100,4450:100,5150:100")
    .split(",").map((s) => s.split(":").map(Number));
const pos = argv.slice(1);
const die = (msg, code = 2) => { console.error("twocpu: " + msg); console.log(JSON.stringify({ ok: false, why: msg })); process.exit(code); };

// ---- symbols and listings
function symbolsOf(disc) {
    const f = disc.replace(/\.ssd$/, ".symbols.json");
    if (!existsSync(f)) die(`no ${f}`);
    const d = JSON.parse(readFileSync(f, "utf8"));
    const by = { host: new Map(), para: new Map() };
    d.assemblies.forEach((a, i) => {
        const cpu = a.sources[0].includes("para") ? "para" : "host";
        const walk = (s) => {
            for (const k of ["labels", "assignments"]) for (const [n, v] of Object.entries(s[k] || {})) if (!by[cpu].has(n)) by[cpu].set(n, v.value);
            (s.sections || []).forEach(walk);
        };
        a.sections.forEach(walk);
    });
    return by;
}
function need(map, name) { const v = map.get(name); if (v === undefined) die(`no symbol ${name}`); return v; }

// the Tube polling loops in a CPU's code: [from, to) address ranges, from the listing beside the
// image (<stem>.lst: both CPUs, so only that CPU's sections: Para, or Host, Host2 and Ball)
function waitRanges(lstPath, cpu) {
    const all = readFileSync(lstPath, "utf8").split(/\r?\n/), body = [];
    for (const name of cpu === "para" ? ["SECTION Para"] : ["SECTION Host,", "SECTION Host2", "SECTION Ball"]) {
        const i = all.findIndex((l) => l.includes(name));
        if (i < 0) die(`${lstPath}: no ${name}`);
        const j = all.findIndex((l, n) => n > i && l.includes("ENDSECTION"));
        body.push(...all.slice(i, j < 0 ? undefined : j));
    }
    const L = body.map((l) => /^\s+([0-9A-F]{4})  ((?:[0-9A-F]{2} )+)\s*(.*)$/.exec(l)).filter(Boolean)
        .map((m) => ({ a: parseInt(m[1], 16), b: m[2].trim().split(" ").map((x) => parseInt(x, 16)), t: m[3] }));
    const out = [];
    for (let i = 0; i + 1 < L.length; i++) {
        const x = L[i], y = L[i + 1];
        if (x.b[0] !== 0x2c || x.b.length !== 3) continue;                 // BIT abs
        const ea = x.b[1] | (x.b[2] << 8);
        if (!((ea >= 0xfee0 && ea <= 0xfee7) || (ea >= 0xfef8 && ea <= 0xfeff))) continue;
        if (y.a !== x.a + 3 || y.b.length !== 2 || (y.b[0] & 0x1f) !== 0x10) continue;   // a branch next
        const target = y.a + 2 + ((y.b[1] ^ 0x80) - 0x80);
        out.push(target > y.a ? [x.a, target] : [target, y.a + 2]);
    }
    return out;
}

// ---- the machine
async function boot(disc) {
    const MS = await loadMachineSession();
    const s = new MS("Master", { tube: true });
    await s.initialise();
    const cpu = s._machine.processor, K = keyNames(), tube = cpu.tube;
    s.loadDisc(disc);
    s.keyDown(K.SHIFT); s.reset(true); await s.runFrames(50); s.keyUp(K.SHIFT);
    const T = tube.memory;
    let f = 0;
    while (!(T[0x800] === 0xa2 && T[0x70] >= 1 && T[0x70] < 20 && T[0x71] === 0)) { await s.runFrames(1); if (++f > 3000) die("the demo never started"); }
    // the co-processor's instruction hook: its execute loop, unchanged but for the call
    let paraHook = null;
    tube.execute = function (cycles) {
        this.cycles += cycles * this.cyclesPerHostCycle * this.cpuMultiplier;
        if (this.cycles < 3) return;
        while (this.cycles > 0) {
            const pc = this.pc, c0 = this.cycles;
            const opcode = this.readmem(pc);
            this.incpc();
            this.runner.run(opcode);
            if (this.takeInt) this.brk(true);
            if (paraHook) paraHook(pc, c0 - this.cycles);
        }
    };
    return { s, cpu, tube, T, setParaHook: (h) => { paraHook = h; } };
}

const sha = (buf) => createHash("sha1").update(buf).digest("hex").slice(0, 16);

async function record(disc, frames) {
    const sym = symbolsOf(disc);
    const FL = need(sym.para, "frame_loop"), A0 = need(sym.para, "ARRAYS"), A1 = need(sym.para, "ARRAYS_END");
    const FLIP = need(sym.host, "flip"), FRAME = need(sym.host, "frame"), PALPEND = need(sym.host, "palpend");
    const FC = need(sym.para, "frame");             // (frame_loop is also the drain loop's top: key on the counter)
    const m = await boot(disc);
    const para = [], host = [];
    let lastF = -1;
    m.setParaHook((pc) => {
        if (pc !== FL) return;
        const f = m.T[FC] | (m.T[FC + 1] << 8);
        if (f !== lastF) { lastF = f; para.push(sha(m.T.subarray(A0, A1))); }
    });
    let armed = true;
    m.cpu.debugInstruction.add((at) => {
        if (at === FRAME) armed = true;
        else if (at === FLIP && armed) {
            armed = false;
            const b = Buffer.alloc(0x5001);
            for (let i = 0; i < 0x5000; i++) b[i] = m.cpu.readmem(0x3000 + i);
            b[0x5000] = m.cpu.readmem(PALPEND);
            host.push(sha(b));
        }
        return false;
    });
    let guard = 0;
    while (para.length < frames && guard++ < frames * 6) await m.s.runFrames(1);
    if (para.length < frames) die(`only ${para.length} frames in ${guard} fields`);
    return { disc, para: para.slice(0, frames), host: host.slice(0, Math.min(host.length, frames - 2)) };
}

async function profile(disc) {
    const sym = symbolsOf(disc);
    const waits = waitRanges(disc.replace(/\.ssd$/, ".lst"), CPU);
    if (CPU === "host") {           // the 25 Hz lock: flip's spin, up to its BCC back
        const FLIP = need(sym.host, "flip");
        waits.push([FLIP, sym.host.has("flipnow") ? need(sym.host, "flipnow") : FLIP + 11]);
        // RD's wait once round (host.6502 rdwait: the stall count and the greets' idle work)
        if (sym.host.has("rdwait")) waits.push([need(sym.host, "rdwait"), need(sym.host, "rdwait_end")]);
    }
    const inWait = (pc) => waits.some(([a, b]) => pc >= a && pc < b);
    const FL = need(sym.para, "frame_loop"), FC = need(sym.para, "frame");
    const m = await boot(disc);
    let lastF = -1;
    const pcs = new Map(), byPhase = { run: 0, wait: 0, irq: 0 };
    let on = false, frames = 0, stretch = 0, want = 0, passes = 0;
    const add = (key, phase, c) => { pcs.set(`${phase}:${key}`, (pcs.get(`${phase}:${key}`) || 0) + c); byPhase[phase] += c; };
    const k = () => m.T[0x70] | (m.T[0x71] << 8);
    // passes: co-processor frames; a stretch starts at the first frame whose track frame is >= K
    m.setParaHook((pc, c) => {
        if (pc === FL && (m.T[FC] | (m.T[FC + 1] << 8)) !== lastF) {
            lastF = m.T[FC] | (m.T[FC + 1] << 8);
            if (on && --want <= 0) { on = false; stretch++; }
            if (!on && stretch < STRETCHES.length && k() >= STRETCHES[stretch][0]) { on = true; want = STRETCHES[stretch][1]; }
            if (on) passes++;
        }
        if (on && CPU === "para") add(pc, inWait(pc) ? "wait" : "run", c);
    });
    if (CPU === "host") {
        const irq = new IrqTracker(m.cpu);
        let last = null, lastPhase = null, lastC = 0;
        m.cpu.debugInstruction.add((at, opcode) => {
            const c = cpuCycles(m.cpu);
            irq.step(at, opcode, c);
            if (on && last !== null) add(last, lastPhase, c - lastC);
            if (on) { lastPhase = irq.depth ? "irq" : inWait(at) ? "wait" : "run"; last = at; lastC = c; }
            else last = null;
            return false;
        });
    }
    let guard = 0;
    while (stretch < STRETCHES.length && guard++ < 20000) await m.s.runFrames(1);
    if (stretch < STRETCHES.length) die(`stretch ${stretch} never finished`);
    const per = (n) => +(n / Math.max(1, passes)).toFixed(1);
    if (OUT) writeFileSync(OUT, JSON.stringify({ disc, cpu: CPU, passes, pc: Object.fromEntries(pcs) }));
    const rep = { ok: true, disc, cpu: CPU, passes, perPass: { run: per(byPhase.run), wait: per(byPhase.wait), irq: per(byPhase.irq), work: per(byPhase.run) } };
    console.error(`${disc} ${CPU}: ${passes} frames; a frame: run ${rep.perPass.run}, wait ${rep.perPass.wait}, irq ${rep.perPass.irq}`);
    console.log(JSON.stringify(rep));
}

if (mode === "record") {
    const r = await record(pos[0], FRAMES);
    if (OUT) writeFileSync(OUT, JSON.stringify(r));
    console.log(JSON.stringify({ ok: true, disc: r.disc, para: r.para.length, host: r.host.length }));
} else if (mode === "_child") {
    const r = await record(pos[0], FRAMES);
    writeFileSync(pos[1], JSON.stringify(r));
} else if (mode === "compare") {
    const [ctl, test] = pos;
    if (!ctl || !test) die("usage: compare CTL TEST");
    const tmp = (n) => path.join(path.dirname(test), `.twocpu-${n}-${process.pid}.json`);
    const run = (img, out) => new Promise((res) => {
        const p = spawn(process.execPath, [process.argv[1], "_child", img, out, "--frames", String(FRAMES)], { stdio: ["ignore", "ignore", "inherit"] });
        p.on("exit", (code) => res(code));
    });
    const codes = await Promise.all([run(ctl, tmp("c")), run(test, tmp("t"))]);
    if (codes.some((c) => c !== 0)) die(`a recording failed (${codes})`);
    const a = JSON.parse(readFileSync(tmp("c"), "utf8")), b = JSON.parse(readFileSync(tmp("t"), "utf8"));
    const first = (x, y) => { for (let i = 0; i < Math.max(x.length, y.length); i++) if (x[i] !== y[i]) return i; return -1; };
    const dp = first(a.para, b.para), dh = first(a.host, b.host);
    const ok = dp < 0 && dh < 0;
    console.log(JSON.stringify({ ok, frames: a.para.length, hostFrames: a.host.length,
        why: ok ? `the same over ${a.para.length} co-processor frames and ${a.host.length} host frames`
                : `differs: co-processor from frame ${dp}, host from frame ${dh}` }));
    process.exit(ok ? 0 : 1);
} else if (mode === "profile") {
    await profile(pos[0]);
} else die("usage: twocpu.mjs record|compare|profile ...");
