#!/usr/bin/env python3
"""rows_check.py [--smoke] ROWS.jsonl [ROWS.jsonl ...]: are the SurrealDB lifecycle rows of humemai/mmdbbench#211 the rows the page needs?

ROWS are the rows files of the three claims; with --smoke, of the smoke (one repetition, its own cells). The expected cells, caps and the cells the cap
rule leaves out come from groups-s.json (groups-m.json); the October answers come from october-digests.json (the same SurrealDB version). Rules:
every expected cell has repetition 1; a clean repetition 1 has clean repetitions 2 and 3; a repetition 1 that ended at its cap has no later one; a
left-out cell has no row; any other failure is printed as BAD so that it is read before the landing (a failed cell stays a failed row, #114).
A row of a cell that ended at its cap may name no engine_version and no image: the runner writes it from outside a container that printed nothing (the
landed capped rows of the other comparators are the same, and the export takes the version of the page's sentence from the finished runs of the engine,
#205). Its run is then read from the run manifest beside its rows file, which must name the same image digest, iterations, and warm-ups as the manifests
of the rows that finished.
Read only. Exit 0 OK, 1 problems. It judges what the rows say, not the host: s_judge.py reads the lane of each claim."""
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WANT = {"backend": "surrealdb_lifecycle", "lane": "lifecycle", "engine_commit": "a3a5d124572608412aa187f9c4b290e071699473", "cpuset": "0-11",
        "tier": "paper", "instrument": "2026-11", "bench_host": "mini", "durability_class": "relaxed"}
MEM_CAP = {"lc10k": "8g", "lc100k": "8g", "lc1m": "24g"}
DIGEST = "res_lifecycle_read_digest"


def text(v):
    return "" if v is None else str(v)


def run_setting(folder, row, image):
    """(image digest, iterations, warm-ups) of the row's run, from the run manifest beside its rows file; None when the manifest does not say."""
    try:
        m = json.loads((folder / f"manifest-{row['manifest']}.json").read_text(encoding="utf-8"))
        return str(m["images"][image]), str(m["runner_env"]["BENCH_LC_ITERS"]), str(m["runner_env"]["BENCH_LC_WARMUP"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def main(argv):
    smoke = "--smoke" in argv
    argv = [a for a in argv if a != "--smoke"]
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    plan = json.loads((HERE / ("groups-m.json" if smoke else "groups-s.json")).read_text(encoding="utf-8"))
    (group,) = plan["groups"].values()
    october = json.loads((HERE / "october-digests.json").read_text(encoding="utf-8"))
    reps = (1,) if smoke else (1, 2, 3)
    bad, warn, censored = [], [], []
    new, folder_of, bare = {}, {}, []
    for path in argv[1:]:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                r = json.loads(line)
                label = f"{r.get('lane')}/{r.get('scale')}/{r.get('backend')}/{r.get('workload')}"
                k = (label, int(r.get("rep", 0)))
                if k in new:
                    bad.append(f"two rows of one cell: {k}")
                new[k] = r
                folder_of[k] = Path(path).parent
    left_out = dict(group["left_out"])
    # and the cap rule at run time, as the claim applies it: a cell that ended at its cap in repetition 1 leaves out the same workload at larger sizes
    capped_at = {}
    for label in group["expect_labels"]:   # smaller sizes come first
        _, scale, _, wl = label.split("/")
        if wl in capped_at:
            left_out.setdefault(label, capped_at[wl])
        if text(new.get((label, 1), {}).get("error")).startswith("timeout_after_"):
            capped_at.setdefault(wl, scale)
    for label, n in sorted(new):
        if label not in group["expect_labels"] or n not in reps:
            bad.append(f"a row of a cell this study does not run: {label} rep {n}")
        elif label in left_out:
            bad.append(f"a row of a cell the cap rule leaves out: {label} rep {n}")
    table = []
    for label in group["expect_labels"]:
        if label in left_out:
            continue
        _, scale, _, wl = label.split("/")
        declared = wl in group["unexpressible"]
        first = new.get((label, 1))
        if first is None:
            bad.append(f"{label}: no row of repetition 1")
            continue
        got = [new[(label, n)] for n in reps if (label, n) in new]
        for r in got:
            n = r.get("rep")
            at_its_cap = text(r.get("error")) == f"timeout_after_{group['caps'][label]}s"
            for f, want in dict(WANT, scale=scale, workload=wl, engine_version=group["engine_version"], image=group["image"]).items():
                if at_its_cap and f in ("engine_version", "image") and r.get(f) is None:
                    if (label, n) not in bare:
                        bare.append((label, n))
                    continue
                if text(r.get(f)) != want:
                    bad.append(f"{label} rep {n}: {f} is {r.get(f)!r}, not {want!r}")
            if text(r.get("mem_cap")) != MEM_CAP[scale]:
                bad.append(f"{label} rep {n}: mem_cap is {r.get('mem_cap')!r}, not {MEM_CAP[scale]!r}")
        if first.get("error"):
            at_cap = f"timeout_after_{group['caps'][label]}s"
            if text(first.get("error")) == at_cap:
                censored.append(f"{label}: {at_cap} at repetition 1")
            else:
                bad.append(f"{label} rep 1: failed, not at its cap of {group['caps'][label]} s: {text(first.get('error'))[:120]}; read it before the landing")
            for n in reps[1:]:
                if (label, n) in new:
                    bad.append(f"{label}: repetition {n} ran although repetition 1 failed")
            table.append((label, text(first.get("error"))[:30], "", ""))
            continue
        for n in reps:
            if (label, n) not in new:
                bad.append(f"{label}: no row of repetition {n} although repetition 1 is clean")
        for r in got:
            n = r.get("rep")
            if r.get("error") or r.get("rc") not in (0, None):
                bad.append(f"{label} rep {n}: failed: rc {r.get('rc')}, {text(r.get('error'))[:120]}")
                continue
            for f in ("lc_iters", "lc_warmup"):
                if r.get(f) != group[f]:
                    bad.append(f"{label} rep {n}: {f} is {r.get(f)!r}, not {group[f]!r}")
            if bool(r.get("lifecycle_situation_unexpressible")) != declared:
                bad.append(f"{label} rep {n}: lifecycle_situation_unexpressible is {'absent' if declared else 'set'}")
            if not declared and r.get("clean_session_ms") is None:
                bad.append(f"{label} rep {n}: no clean_session_ms")
        if not declared:
            digests = sorted({text(r.get(DIGEST)) for r in got if not r.get("error")})
            if len(digests) != 1 or not digests[0]:
                bad.append(f"{label}: the repetitions do not agree on one answer digest: {digests}")
            elif label in october and digests[0] != october[label]:
                (warn if wl == "vector" else bad).append(f"{label}: the answer digest differs from October's on the same SurrealDB version")
        clean = [r for r in got if not r.get("error")]
        build = statistics.median([float(r["build_s"]) for r in clean if r.get("build_s") is not None] or [float("nan")])
        session = [float(r["clean_session_ms"]) for r in clean if r.get("clean_session_ms") is not None]
        table.append((label, "declared" if declared else f"{len(clean)} clean", f"{build:.1f}", f"{statistics.median(session):.2f}" if session else "-"))
    finished = {run_setting(folder_of[k], r, group["image"]) for k, r in new.items() if not r.get("error")}
    for k in bare:
        got_setting = run_setting(folder_of[k], new[k], group["image"])
        if got_setting is None:
            bad.append(f"{k[0]} rep {k[1]}: at its cap with no engine_version or image on the row, and no run manifest says what ran")
        elif got_setting[1:] != (str(group["lc_iters"]), str(group["lc_warmup"])):
            bad.append(f"{k[0]} rep {k[1]}: its run manifest has iterations and warm-ups {got_setting[1:]}, not {(group['lc_iters'], group['lc_warmup'])}")
        elif finished != {got_setting}:
            bad.append(f"{k[0]} rep {k[1]}: its run manifest does not match the one setting of the finished rows (image, iterations, warm-ups)")
        else:
            print(f"CAPPED ROW without version or image, run manifest matches the finished rows: {k[0]} rep {k[1]} ({got_setting[0][:19]})")
    print(f"{'cell':46} {'rows':30} {'build s':>9} {'clean session ms':>17}   (medians over the clean repetitions)")
    for label, state, build, session in table:
        print(f"{label:46} {state:30} {build:>9} {session:>17}")
    for c in censored:
        print("CENSORED", c)
    for c in sorted(left_out):
        print("LEFT OUT by the cap rule", c, "(censored at", left_out[c] + ")")
    for w in warn:
        print("WARN", w)
    for b in bad:
        print("BAD", b)
    print(f"{len(new)} rows read, {len(censored)} cells at their cap")
    print("OK" if not bad else f"{len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
