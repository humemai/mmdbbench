"""compare.py PARENT10 MERGE10: #10921 before/after table from the selectivity sweep outputs (verify-10685-20261028/out/sel-<sha10>-m<M>.txt).

Prints one markdown row per (M, JDK, shape) with p50 before, p50 after, the ratio, and recall@10 / wrong rows of both, and a fail count. Every figure is read
from the files; nothing is typed. Exit 1 when a file is missing, a commit line does not match, or a run has fails > 0.
"""
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "verify-10685-20261028" / "out"
MS = (20, 200, 2000, 20000)
SHAPES = ("querynodes-where-map", "querynodes-where-sql", "querynodes-broad-control")
ROW = re.compile(r"^RESULT shape (\S+) query .*rows_mean (\S+) under10 (\S+) wrong_rows (\S+) recall10 (\S+) p50_ms (\S+)")


def parse(sha, m):
    f = OUT / f"sel-{sha}-m{m}.txt"
    if not f.exists():
        sys.exit(f"missing {f}")
    res, jdk, ok = {}, None, True
    for line in f.read_text().splitlines():
        if line.startswith("engine library") and sha not in line:
            sys.exit(f"{f}: library line does not name {sha}")
        if line.startswith("--- JDK "):
            jdk = line.split()[2]
        mo = ROW.match(line)
        if mo and jdk:
            res[(jdk, mo.group(1))] = dict(rows=mo.group(2), under=mo.group(3), wrong=mo.group(4), recall=mo.group(5), p50=float(mo.group(6)))
        if line.startswith("RESULT fails=") and not line.startswith("RESULT fails=0 "):
            ok = False
    return res, ok


def main(argv):
    before, after = argv[0], argv[1]
    bad = 0
    print(f"| matching rows (of 100,000) | JDK | `where` form | p50 before ({before}) | p50 after ({after}) | after/before | recall@10 before / after | wrong rows before / after |")
    print("|---:|---:|---|---:|---:|---:|---|---|")
    for m in MS:
        b, okb = parse(before, m)
        a, oka = parse(after, m)
        bad += (not okb) + (not oka)
        for jdk in ("21", "25"):
            for sh in SHAPES:
                if (jdk, sh) not in b or (jdk, sh) not in a:
                    sys.exit(f"M={m} JDK {jdk} {sh}: missing in one file")
                x, y = b[(jdk, sh)], a[(jdk, sh)]
                form = {"querynodes-where-map": "`{tenant: 1}`, indexed", "querynodes-where-sql": "`\"tag = 'small'\"`, no index", "querynodes-broad-control": "`{tenant: 0}` (broad), indexed"}[sh]
                print(f"| {m:,} | {jdk} | {form} | {x['p50']:.2f} ms | {y['p50']:.2f} ms | {y['p50'] / x['p50']:.3f} | {x['recall']} / {y['recall']} | {x['wrong']} / {y['wrong']} |")
    print(f"\nruns with fails > 0: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
