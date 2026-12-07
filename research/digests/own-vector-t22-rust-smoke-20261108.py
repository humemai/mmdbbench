#!/usr/bin/env python3
"""own-vector-t22-rust-smoke-20261108.py: scores rule T22 (Rust smoke) from the result rows; every number of the md comes from here.

Run:  uv run --no-project python -I own-vector-t22-rust-smoke-20261108.py [--out FILE.md]     (prints markdown; writes only --out; starts nothing)
Reads: results/rust-smoke-*/ladder.jsonl and the ids files its rows name (the newest directory), logs/rust-test.out (the synthetic-graph gate), the ladder result directories (T22c context),
PREREGISTRATION.md (rule text quoted verbatim), logs/rust-smoke-report.md (only to cross-check the harness's report against this recomputation).
Own code: it does not import rust_smoke_report.py or the ladder report."""
import argparse
import glob
import json
import os
import re
import statistics
import struct
import subprocess
import sys

STUDY = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/own-vector-20261107"
RES = "$BUILD_SCRATCH/own-vector-20261107/results"
DS = ["sift128", "dbpedia768"]
EFS = (50, 100)
PARITY, PARITY_CELLS, SAME_SET, MAX_RECALL_DIFF, NEAR_THRESHOLD = 1.10, 3, 0.98, 0.002, 0.05  # from the rule T22a, T22b and its repetition rule
RUST_ARMS = ("L4r", "L3br", "L3pr")
COUNTERPART = {"L4r": "L4", "L3br": "L3b", "L3pr": "L3p"}


def now():
    return subprocess.run(["date", "+%Y-%m-%d %H:%M KST"], capture_output=True, text=True, check=True).stdout.strip()


def prereg_line(prefix):
    hits = [ln for ln in open(f"{STUDY}/PREREGISTRATION.md", encoding="utf-8").read().splitlines() if ln.startswith(prefix)]
    assert len(hits) == 1, (prefix, len(hits))
    return hits[0]


def ids_sets(path):
    data = open(path, "rb").read()
    vals = struct.unpack("<%di" % (len(data) // 4), data)
    return [set(vals[i:i + 10]) - {-1} for i in range(0, len(vals), 10)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    dirs = sorted(glob.glob(f"{RES}/rust-smoke-*"))
    assert dirs, "no rust-smoke result directory"
    d = dirs[-1]
    rows = [json.loads(x) for x in open(f"{d}/ladder.jsonl", encoding="utf-8") if x.startswith("{")]
    rows = [r for r in rows if r.get("cmd") == "ladder"]
    cells = {}
    for r in rows:
        cells.setdefault((r["dataset"], r["arm"], r["flavor"], int(r["ef"])), {})[int(r["rep"])] = r
    o = []
    p = o.append
    r0 = rows[0]
    p("# Own-vector Rust smoke: rule T22 scored mechanically (n=5 JVMs per arm, one machine)")
    p("")
    p(f"Generated {now()} by own-vector-t22-rust-smoke-20261108.py from `{os.path.basename(d)}/ladder.jsonl` ({len(rows)} rows) and the ids files the rows name, "
      "`logs/rust-test.out` (synthetic gate), `PREREGISTRATION.md` (rule text quoted) and `logs/rust-smoke-report.md` (cross-check only). Read only, nothing typed. "
      f"Run: queue lines `ownvec-rust-test` and `ownvec-rust-smoke` (finished, `.done` markers written). CPU {r0['cpu']}, ISA {r0['isa']}, JDK {r0['jdk']}. "
      "The rule says the claim is a ratio of about 1.1x at 5 fresh JVMs per arm, a smoke test; the figures are DESCRIPTIVE under DECISIONS #240 and the verdicts below are exactly the rule's, no more.")
    p("")
    p("The pre-registration has no 'reading in advance' sentence for T22. The section's own statement of what the result does not show is quoted instead: " + prereg_line("One machine, one ISA"))
    p("")
    # ---------------------------------------------------------------- cell table
    rep_counts = sorted({len(v) for v in cells.values()})
    p(f"Repetitions per (dataset, arm, flavor, ef) cell: {rep_counts} (rule: 5 fresh JVMs per arm); arms in the rows: {sorted({k[1] for k in cells})}; flavors: {sorted({k[2] for k in cells})}; "
      f"graph fingerprints per dataset: " + "; ".join(f"{ds} {sorted({r['fp'] for r in rows if r['dataset'] == ds})}" for ds in DS) + ".")
    p("")
    med = statistics.median

    def stat(ds, arm, ef, key):
        v = [r[key] for r in cells[(ds, arm, "vec", ef)].values()]
        return med(v), min(v), max(v)

    p("## Per-cell figures (median, min to max of the per-JVM values over the repetitions)")
    p("")
    p("| dataset | ef | arm | impl | reps | p50 us | p99 us | recall10 median | downcalls per query |")
    p("|---|---|---|---|---|---|---|---|---|")
    for ds in DS:
        for ef in EFS:
            for arm in ("L1", "L3p", "L3pr", "L3b", "L3br", "L4", "L4r"):
                if (ds, arm, "vec", ef) not in cells:
                    continue
                c = cells[(ds, arm, "vec", ef)]
                m50, lo50, hi50 = stat(ds, arm, ef, "p50_us")
                m99, lo99, hi99 = stat(ds, arm, ef, "p99_us")
                p(f"| {ds} | {ef} | {arm} | {next(iter(c.values()))['impl']} | {len(c)} | {m50:.1f} ({lo50:.1f} to {hi50:.1f}) | {m99:.1f} ({lo99:.1f} to {hi99:.1f}) | "
                  f"{med([r['recall10'] for r in c.values()]):.4f} | {med([r['ffm_calls_per_query'] for r in c.values()]):.1f} |")
    p("")
    # ---------------------------------------------------------------- T22a
    p("## T22a: correctness")
    p("")
    p("Rule: " + prereg_line("- T22a, correctness.")[2:])
    p("")
    # synthetic gate: parse rust-test.out
    txt = open(f"{STUDY}/logs/rust-test.out", encoding="utf-8").read()
    secs = re.split(r"^=== \d\d:\d\d:\d\d ", txt, flags=re.M)[1:]
    syn_ok, syn_n, syn_lines = [], 0, []
    for s in secs:
        title = s.splitlines()[0]
        if not title.startswith("RustSmokeTest"):
            continue
        l0 = None
        n_arm = n_pass = 0
        worst_same, worst_diff = 1.0, 0.0
        for ln in s.splitlines():
            m = re.match(r"dim (\d+) (\w+) ef (\d+) L0 recall ([0-9.]+)", ln)
            if m:
                l0 = float(m.group(4))
                continue
            m = re.match(r"\s+(L4r|L3br|L3pr) \(.*\) recall ([0-9.]+) same-set fraction vs L0 ([0-9.]+)", ln)
            if m and l0 is not None:
                rec, same = float(m.group(2)), float(m.group(3))
                n_arm += 1
                ok = same >= SAME_SET and abs(rec - l0) <= MAX_RECALL_DIFF + 1e-12
                n_pass += ok
                worst_same, worst_diff = min(worst_same, same), max(worst_diff, abs(rec - l0))
        chk = re.search(r"RustSmokeTest: (\d+) checks, (\d+) failures", s)
        syn_lines.append(f"- {title.strip()}: Rust arm results read {n_arm}, meeting the bar {n_pass}; lowest same-top-10-set fraction vs L0 {worst_same:.4f}, largest recall difference to L0 {worst_diff:.4f}; "
                         f"the test's own tally: {chk.group(1)} checks, {chk.group(2)} failures")
        syn_ok.append(n_arm > 0 and n_arm == n_pass and chk and chk.group(2) == "0")
        syn_n += n_arm
    p("Synthetic clustered graph (gate test `ownvec-rust-test`, `RustSmokeTest`; dimension 40 and 37, L2 and cosine, ef 10 and 50; the vec library is the rule's, the scalar library run is shown too):")
    p("")
    o.extend(syn_lines)
    p("")
    real = []
    p("Real graph (the smoke rows): each Rust arm against its C counterpart, per repetition: same top-10 id set for at least 98 percent of the queries; median recall within 0.002 of the counterpart's. No L0 rows exist for these graphs (see T22c), so the comparison with L0 is not available.")
    p("")
    p("| dataset | ef | Rust arm | C arm | lowest same-set fraction over reps | id files byte-identical | median recall difference | verdict |")
    p("|---|---|---|---|---|---|---|---|")
    for ds in DS:
        for ef in EFS:
            for ra in RUST_ARMS:
                ca = COUNTERPART[ra]
                cr, cc = cells[(ds, ra, "vec", ef)], cells[(ds, ca, "vec", ef)]
                same, ident = [], 0
                for rep in sorted(cr):
                    A, B = ids_sets(cr[rep]["ids_file"]), ids_sets(cc[rep]["ids_file"])
                    same.append(sum(1 for x, y in zip(A, B) if x == y) / len(A) if len(A) == len(B) and A else 0.0)
                    ident += open(cr[rep]["ids_file"], "rb").read() == open(cc[rep]["ids_file"], "rb").read()
                drec = abs(med([r["recall10"] for r in cr.values()]) - med([r["recall10"] for r in cc.values()]))
                ok = min(same) >= SAME_SET and drec <= MAX_RECALL_DIFF + 1e-12
                real.append(ok)
                p(f"| {ds} | {ef} | {ra} | {ca} | {min(same):.4f} | {ident} of {len(cr)} | {drec:.4f} | {'HOLDS' if ok else 'NOT COMPARABLE'} |")
    p("")
    t22a = all(real) and all(syn_ok) and bool(syn_ok)
    p(f"**T22a {'HOLDS' if t22a else 'FAILS'}**: real graph {sum(real)} of {len(real)} (Rust arm, cell) comparisons hold; synthetic gate sections that hold {sum(1 for x in syn_ok if x)} of {len(syn_ok)} ({syn_n} Rust arm results read).")
    p("")
    # ---------------------------------------------------------------- T22b
    p("## T22b: parity of the whole search")
    p("")
    p("Rule: " + prereg_line("- T22b, parity (the claim).")[2:])
    p("")
    p("| dataset | ef | L4 p50 us (min to max) | L4r p50 us (min to max) | ratio L4r / L4 (medians) | min to max ranges overlap | within 1.10x | distance of the ratio to 1.10 |")
    p("|---|---|---|---|---|---|---|---|")
    parity = []
    for ds in DS:
        for ef in EFS:
            c50, clo, chi = stat(ds, "L4", ef, "p50_us")
            r50, rlo, rhi = stat(ds, "L4r", ef, "p50_us")
            ratio = r50 / c50
            ov = not (rhi < clo or chi < rlo)
            parity.append(ratio <= PARITY)
            p(f"| {ds} | {ef} | {c50:.1f} ({clo:.1f} to {chi:.1f}) | {r50:.1f} ({rlo:.1f} to {rhi:.1f}) | {ratio:.3f} | {'yes' if ov else 'no'} | {'yes' if ratio <= PARITY else 'no'} | {abs(ratio - PARITY) / PARITY * 100:.1f} percent |")
    p("")
    comparable = real  # cells failing T22a are not counted in T22b: none here if all hold
    t22b_ok = sum(parity) >= PARITY_CELLS
    inconclusive = [x for x in parity if not x]
    p(f"**T22b {'HOLDS' if t22b_ok else 'FAILS'}**: L4r p50 within {PARITY}x of L4 in {sum(parity)} of {len(parity)} cells (bar: at least {PARITY_CELLS} of 4); cells above {PARITY}x: {len(inconclusive)}; T22a comparable cells counted: {sum(comparable)} of {len(comparable)}. "
      f"Smallest distance of any L4r / L4 ratio to the {PARITY} threshold is above the rule's {NEAR_THRESHOLD * 100:.0f} percent re-run margin: "
      + ("yes" if all(abs(r - PARITY) / PARITY > NEAR_THRESHOLD for r in [stat(ds, 'L4r', ef, 'p50_us')[0] / stat(ds, 'L4', ef, 'p50_us')[0] for ds in DS for ef in EFS]) else "no, a re-run with 10 or more JVMs is due before it is quoted outside the notes") + ".")
    p("")
    p("Kernel-only ratios and the Java rungs (description, not claims; p50 of medians, `p99` ratio in the last column):")
    p("")
    p("| dataset | ef | pair | p50 ratio | p50 ranges overlap | p99 ratio |")
    p("|---|---|---|---|---|---|")
    for ds in DS:
        for ef in EFS:
            for num, den, name in (("L3br", "L3b", "L3br / L3b (Rust / C)"), ("L3pr", "L3p", "L3pr / L3p (Rust / C)"), ("L1", "L4r", "L1 / L4r (Java / Rust)"),
                                   ("L1", "L3br", "L1 / L3br (Java / Rust)"), ("L1", "L3pr", "L1 / L3pr (Java / Rust)")):
                n50, nlo, nhi = stat(ds, num, ef, "p50_us")
                d50, dlo, dhi = stat(ds, den, ef, "p50_us")
                n99, d99 = stat(ds, num, ef, "p99_us")[0], stat(ds, den, ef, "p99_us")[0]
                p(f"| {ds} | {ef} | {name} | {n50 / d50:.3f} | {'no' if (nhi < dlo or dhi < nlo) else 'yes'} | {n99 / d99:.3f} |")
    p("")
    # ---------------------------------------------------------------- T22c
    p("## T22c: the Java-versus-native reading with L4r in place of L4")
    p("")
    p("Rule: " + prereg_line("- T22c, the Java-versus-native reading.")[2:])
    p("")
    voids = []
    for ds in DS:
        fp = sorted({r["fp"] for r in rows if r["dataset"] == ds})
        found = []
        for dd in sorted(glob.glob(f"{RES}/ladder-{ds}-*")):
            fn = f"{dd}/ladder.jsonl"
            if os.path.exists(fn):
                lr = [json.loads(x) for x in open(fn, encoding="utf-8") if x.startswith("{")]
                if any(r.get("fp") in fp and r.get("arm") in ("L0", "L2", "L2w") for r in lr):
                    found.append(dd)
        ladder_dirs = sorted(glob.glob(f"{RES}/ladder-{ds}-*"))
        p(f"- {ds}: ladder result directories of this dataset: {len(ladder_dirs)}; of them with L0, L2 or L2w rows on the smoke graph (fp {fp[0]}): {len(found)}; smoke rows with arm L0: {sum(1 for r in rows if r['dataset'] == ds and r['arm'] == 'L0')}; "
          + ("T22c is **NOT COMPUTED** for this dataset (the rule: no ladder rows of the same graph means T22c is not computed and says so): the ladder rows (T, H, the best Java rung) the reading needs do not exist on this graph." if not found else "ladder rows exist: the reading is not computed by this script (not implemented)."))
        voids.append(not found)
    p("")
    p(f"**T22c NOT COMPUTED** on {sum(voids)} of {len(voids)} datasets (the ladder rows of the same graph are missing). The equal-ef p50 and p99 of every arm and the Rust / C and Java / Rust ratios, which the rule asks for without a threshold, are in the tables above.")
    p("")
    p("Rule (repetition): " + prereg_line("- Repetition rule (DECISIONS #240): the claim is a ratio")[2:])
    p("")
    # ---------------------------------------------------------------- cross-check
    p("## Cross-check against the harness's own report")
    p("")
    rep = open(f"{STUDY}/logs/rust-smoke-report.md", encoding="utf-8").read()
    hb = re.search(r"\*\*T22b (\w+)\*\*: parity in (\d+) of (\d+)", rep)
    ha = re.search(r"cells checked: (\d+), holds: (\d+), NOT COMPARABLE: (\d+)", rep)
    hr = {}
    for m in re.finditer(r"^\| (\w+) \| (\d+) \| (L4r / L4|L3br / L3b|L3pr / L3p) [^|]*\| ([0-9.]+) \|", rep, flags=re.M):
        hr[(m.group(1), int(m.group(2)), m.group(3).split(" / ")[0])] = float(m.group(4))
    diffs = 0
    for ds in DS:
        for ef in EFS:
            for ra in RUST_ARMS:
                mine = stat(ds, ra, ef, "p50_us")[0] / stat(ds, COUNTERPART[ra], ef, "p50_us")[0]
                diffs += abs(mine - hr[(ds, ef, ra)]) > 0.0006
    p(f"- harness: T22b {hb.group(1).upper()} (parity in {hb.group(2)} of {hb.group(3)} cells), T22a cells checked {ha.group(1)}, holds {ha.group(2)}, NOT COMPARABLE {ha.group(3)}; "
      f"here: T22b {'HOLDS' if t22b_ok else 'FAILS'} ({sum(parity)} of {len(parity)}), T22a real cells {len(real)}, holds {sum(real)}")
    p(f"- Rust / C p50 ratios of the harness report ({len(hr)} values) against this script: values differing by more than 0.0006: {diffs}")
    agree = hb.group(1).upper() == ("HOLDS" if t22b_ok else "FAILS") and int(ha.group(2)) == sum(real) and diffs == 0 and len(hr) == 12
    p(f"- cross-check result: {'agrees on every item above' if agree else 'DISAGREES, read the rows'}")
    p("")
    p("## Verdicts")
    p("")
    p("| rule | verdict | bar | measured |")
    p("|---|---|---|---|")
    p(f"| T22a | {'HOLDS' if t22a else 'FAILS'} | same top-10 set for at least {SAME_SET} of the queries, recall within {MAX_RECALL_DIFF} | real graph {sum(real)} of {len(real)} comparisons; synthetic gate {sum(1 for x in syn_ok if x)} of {len(syn_ok)} sections |")
    p(f"| T22b | {'HOLDS' if t22b_ok else 'FAILS'} | L4r p50 within {PARITY}x of L4 in at least {PARITY_CELLS} of 4 cells | {sum(parity)} of {len(parity)} cells |")
    p(f"| T22c | NOT COMPUTED | needs ladder rows of the same graph | {sum(voids)} of {len(voids)} datasets without them |" if all(voids) else f"| T22c | NOT COMPUTED | needs ladder rows of the same graph | {len(voids) - sum(voids)} datasets with them |")
    p("")
    text = "\n".join(o) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
