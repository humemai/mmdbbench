#!/usr/bin/env python3
"""analysis.txt of the size-making pass: every number below is written from sizes_result.json by this script, never typed.
Run: python3 -I analyze.py OUT/sizes_result.json > OUT/analysis.txt   (build_sizes.py calls render() itself)"""
import json
import sys


def pc(n, total, digits=4):
    return "%.*f%%" % (digits, 100.0 * n / total) if total else "n/a"


def f0(x):
    return "{:,}".format(int(round(x)))


def table(head, rows):
    cols = [head] + rows
    w = [max(len(str(r[i])) for r in cols) for i in range(len(head))]
    line = lambda r: "  ".join(str(c).ljust(w[i]) if i == 0 else str(c).rjust(w[i]) for i, c in enumerate(r))  # noqa: E731
    return "\n".join([line(head), "  ".join("-" * x for x in w)] + [line(r) for r in rows])


def binding_ok(row, size, a_min, d07a_range):
    """The rule for one drawn binding. A binding drawn on the small data runs on small and on large: it needs a_min matches in both. One drawn on the large
    data runs on large only. D07a is chosen to match d07a_range works (design 3.3), so its rule is that range in its own size."""
    if row["query"] == "D07a":
        return d07a_range[0] <= row[size] <= d07a_range[1]
    return row[size] >= a_min and (size == "large" or row["large"] >= a_min)


def render(r):
    out = []
    w = out.append
    S = r["sizes"]
    a_min, dr = r["min_binding"], r["d07a_range"]
    w("openalex-small-20261204: sizes of the OpenAlex works for the document lanes (label %s%s)" % (r["label"], ", PARTIAL RUN: a smoke or a test, never a result" if r["partial"] else ""))
    w("release %s, seed %s, pool of %s parts, pool target %s, pool threshold %s" % (r["release"], r["seed"], f0(r["pool_parts"]), f0(r["pool_target"]), r["pool_threshold"]))
    w("small = the %s works with the lowest rank hash (cut-off %s); large = the whole pool (%s works, highest rank %s)" % (
        f0(r["k_small"]), r["cutoff_rank_hash"]["small"], f0(S["large"]["works"]), r["cutoff_rank_hash"]["large"]))
    w("")
    w("1. Integrity checks (one failed check makes the run FINAL FAIL)")
    w(table(["check", "result", "detail"], [[c["name"], "ok" if c["ok"] else "FAIL", c["detail"]] for c in r["checks"]]))
    w("")
    w("2. Size of the records (JSON bytes are the line plus its newline, as pool_summary.json counts them)")
    rows = []
    for s in ("small", "large"):
        x = S[s]
        rows.append([s, f0(x["works"]), f0(x["bytes_total"]), "%.2f GB" % (x["bytes_total"] / 1e9), f0(x["mean"]), f0(x["median"]), f0(x["p90"]), f0(x["p99"]), f0(x["p999"]), f0(x["max"]), f0(x["min"])])
    w(table(["size", "works", "raw JSON bytes", "raw GB", "mean B/work", "median", "p90", "p99", "p99.9", "max", "min"], rows))
    rows = []
    for s in ("small", "large"):
        x = S[s]
        rows.append([s, f0(x["gzip_bytes"]), "%.2f GB" % (x["gzip_bytes"] / 1e9), f0(x["gzip_bytes"] / x["works"]), "%.3f" % (x["bytes_total"] / x["gzip_bytes"]), x["gzip_note"]])
    w(table(["size", "gzip bytes", "gzip GB", "gzip B/work", "raw/gzip", "what was measured"], rows))
    w("")
    w("3. Raw JSON bytes by rank prefix (the k lowest ranks of the pool): what the size of large is chosen on")
    w(table(["k works", "raw JSON bytes", "raw GB", "mean B/work"], [[f0(x["k"]), f0(x["raw_bytes"]), "%.2f GB" % (x["raw_bytes"] / 1e9), f0(x["mean_bytes"])] for x in r["rank_table"]]))
    w("")
    w("4. Fields that are missing, null or empty (missing: the key is absent, or its parent object is absent or null; empty: [] or {} or an empty string)")
    rows = []
    for fld in S["small"]["fields"]:
        for s in ("small", "large"):
            c, n = S[s]["fields"][fld], S[s]["works"]
            rows.append([fld, s, f0(c["missing"]), f0(c["null"]), f0(c["empty"]), f0(c["present"]), pc(c["missing"] + c["null"], n), pc(c["missing"] + c["null"] + c["empty"], n)])
    w(table(["field", "size", "missing", "null", "empty", "present", "null or missing", "null, missing or empty"], rows))
    w("")
    w("5. Distribution of `type` (null: the key is absent or null; D12 groups by type and the design wants it present in every work)")
    types = sorted({t for s in S for t, _ in S[s]["types"]}, key=lambda t: -dict(S["large"]["types"]).get(t, 0))
    dl, ds = dict(S["large"]["types"]), dict(S["small"]["types"])
    w(table(["type", "small", "small share", "large", "large share"], [[t, f0(ds.get(t, 0)), pc(ds.get(t, 0), S["small"]["works"]), f0(dl.get(t, 0)), pc(dl.get(t, 0), S["large"]["works"])] for t in types]))
    w("")
    w("6. Value spaces of the bindings (values with at least %d matching works; D11 and D13 also with at least 5, the harness floor)" % a_min)
    rows = []
    for fam in S["large"]["families"]:
        for s in ("small", "large"):
            x = S[s]["families"][fam]
            rows.append([fam, s, f0(x["values"]), f0(x["ge_min"]), f0(x["ge_5"]) if "ge_5" in x else "", f0(x["no_predicate"]) if "no_predicate" in x else ""])
    w(table(["value space", "size", "values", ">= %d works" % a_min, ">= 5 works", "no predicate"], rows))
    w("")
    w("7. The bindings the harness draws (seed %d, K=%d, D07a %d predicates, floors %s; a mirror of document_data.draw_params)" % (r["bind"]["seed"], r["bind"]["K"], r["bind"]["d07a"], json.dumps(r["bind"]["floors"])))
    w("A binding drawn on the small data runs on small and on large and needs >= %d matches in both; one drawn on the large data runs on large only. D07a needs %d to %d matches in its own size (design 3.3: chosen per size). D12 has no binding; D01, D02, D03, D04, D05, D06 and D07b take keys (section 8)." % (a_min, dr[0], dr[1]))
    below = []
    for s in ("small", "large"):
        rows = []
        for x in r["drawn"][s]:
            ok = binding_ok(x, s, a_min, dr)
            if not ok:
                below.append((s, x))
            rows.append([x["query"], json.dumps(x["binding"], sort_keys=True), f0(x["small"]), f0(x["large"]), "ok" if ok else "BELOW"])
        w("drawn on the %s data" % s)
        w(table(["query", "binding", "matches small", "matches large", "rule"], rows))
    w("")
    w("Bindings that fail their rule: %d" % len(below))
    for s, x in below:
        w("  drawn on %s: %s %s matches small %s, large %s" % (s, x["query"], json.dumps(x["binding"], sort_keys=True), f0(x["small"]), f0(x["large"])))
    w("")
    w("8. Keys, eligibility and inserts")
    kn = r["keys_needed"]
    rows = []
    for s in ("small", "large"):
        e = S[s]["eligible"]
        rows.append([s, f0(e["works"]), f0(e["authorships_present"]), f0(e["keywords_present"]), f0(e["type_present"]), "yes" if min(e["works"], e["authorships_present"], e["keywords_present"]) >= kn else "NO"])
    w(table(["size", "works (D01, D04a, D06, D07b keys)", "authorships present (D04b)", "keywords present (D05)", "type present (D12)", "each >= %d keys" % kn], rows))
    ins = r["insert"]
    w("Insert works (D02, D03, D06 absent keys): the small profile needs %s. Works of the pool outside the small size: %s (%s). Outside the large size: %s (the large size is the whole pool, so its inserts need another source or a reserve cut from it)." % (
        f0(ins["need"]), f0(ins["small_outside"]), "enough" if ins["small_outside"] >= ins["need"] else "NOT ENOUGH", f0(ins["large_outside"])))
    w("")
    w("9. Run")
    t = r["timings_s"]
    w("workers %d, seconds: %s; peak RSS main %s MB, largest worker %s MB" % (r["workers"], ", ".join("%s %s" % (k, f0(v)) for k, v in t.items()), f0(r["peak_rss_main_mb"]), f0(r["peak_rss_worker_mb"])))
    w("kit sha256: " + ", ".join("%s %s" % (k, v[:12]) for k, v in r["kit_sha256"].items()))
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.stdout.write(render(json.load(open(sys.argv[1]))))
