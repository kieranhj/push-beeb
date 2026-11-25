"""
grind_lines.py - which source line wrote each instruction, macro bodies included, for tools/grind.py.

    GRIND_CPU=para python tools/grind_lines.py [--plain]

The debug file tools/baron_dbg.py writes for the analyses credits a macro's whole expansion to the
line that CALLS it (`PASS 0, 240, lim0`): ld65's format places only top-level statements. The
co-processor's hot code is all in macro bodies (PASS, FPASS, SHAPEPASS, the push), so its windows
would show one call line holding most of the frame's cycles and none of the code to change. This
walks the same listing with the converter (patched to keep each statement's own line, `body`) and
writes build/<cpu>/linemap.json: "file:line" -> [[segment, address, size], ...] for every line that
assembled to an instruction, a macro's own lines summing every expansion. grind.py reads it in
place of the debug file (grind_config.LINEMAP).

--plain also writes build/<cpu>/plain/<file>: the sources with "   ;| -" on each such line, for a
CPU whose whole-program range analysis does not finish (the co-processor's: 21 GB at the default
budget, NOT sound at a tenth of it - docs/grind/README.md). The windows then carry the source and
the measured cycles a line, without dataflow facts.

push-beeb, 2026-11-25 (the grind's prep).
"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import baron_dbg  # noqa: E402

CPU = os.environ.get('GRIND_CPU', 'para')


def main(argv):
    b = ROOT / 'build' / 'bench'
    c = baron_dbg.Converter(ROOT, b / f'{CPU}.lst', b / f'{CPU}.json', b / f'{CPU}.ssd', None)
    c.walk()
    m = defaultdict(list)
    for e in c.emits:
        if e['kind'] != 'insn' or not e['body']:
            continue
        f, n = e['body']
        seg = c.segs[e['seg']]['name'] if e['seg'] is not None else '?'
        m[f'{f.rel}:{n}'].append([seg, e['addr'], e['size']])
    out = ROOT / 'build' / CPU
    out.mkdir(parents=True, exist_ok=True)
    (out / 'linemap.json').write_text(json.dumps(m))
    print(f'{CPU}: {sum(len(v) for v in m.values())} instructions on {len(m)} source lines -> {out / "linemap.json"}')
    if '--plain' in argv:
        files = defaultdict(set)
        for k in m:
            f, _, n = k.rpartition(':')
            files[f].add(int(n))
        for f, lines in files.items():
            src = (ROOT / f).read_text(encoding='latin-1').split('\n')
            dst = out / 'plain' / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text('\n'.join(l.rstrip('\r') + ('   ;| -' if i + 1 in lines else '')
                                     for i, l in enumerate(src)), encoding='latin-1')
        print(f'  plain annotations: {", ".join(sorted(files))} -> {out / "plain"}')


if __name__ == '__main__':
    main(sys.argv[1:])
