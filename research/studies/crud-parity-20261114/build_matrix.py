"""Builds crud-matrix.md. Every number comes from a result file (parsed here) or from git/gh output."""
import json
import re
import subprocess
import sys
from pathlib import Path

OUT = Path("/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/crud-matrix")
REPROS = Path("$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros")
REPO = "$REPOS/humemai/arcadedb-python"
MISSING = []


def lines(rel):
    return (REPROS / rel).read_text().splitlines()


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


RATIO = re.compile(r"(\d+\.\d+)\s*\|?\s*\[(\d+\.\d+),\s*(\d+\.\d+)\]")


def fig(rel, name, first=None, tag=None):
    """First table row holding a cell equal to `name` (or `name (`...); returns 'r [lo, hi]'."""
    for ln in lines(rel):
        if not ln.startswith("|"):
            continue
        cs = cells(ln)
        if first is not None and cs[0] != first:
            continue
        for i, c in enumerate(cs):
            if c == name or c.startswith(name + " ("):
                m = RATIO.search(" | ".join(cs[i + 1 :]))
                if m:
                    return f"{m.group(1)} [{m.group(2)}, {m.group(3)}]"
    MISSING.append((rel, name, first))
    return "MISSING"


def med(rel, name):
    """Post1 glue table: A median s, B median s (cells 3 and 4)."""
    for ln in lines(rel):
        if ln.startswith("|"):
            cs = cells(ln)
            if cs[0] == name and len(cs) > 5:
                return cs[3], cs[4]
    MISSING.append((rel, name, "med"))
    return "MISSING", "MISSING"


def verdict(rel, name):
    for ln in lines(rel):
        if ln.startswith("|"):
            cs = cells(ln)
            if cs[0] == name:
                for c in cs:
                    if c in ("WIN", "GRAY", "NO-CHANGE", "REGRESSION", "INFO", "WEAK", "INVALID", "DURABILITY-CONFOUNDED"):
                        return c
    return "MISSING"


def rt_cells(rel):
    """{(width, path): [c1k, c100k, c1M]} from the ratio tables of a result-transport ab-score.md."""
    out, width = {}, None
    for ln in lines(rel):
        m = re.match(r"## (\w+): native / JVM time ratio", ln)
        if m:
            width = m.group(1)
            continue
        if ln.startswith("## ") or ln.startswith("### "):
            if not ln.startswith("## " + (width or "") + ":"):
                width = None if ln.startswith("## ") else width
        if width and ln.startswith("|") and not ln.startswith("| path") and not ln.startswith("|---"):
            cs = cells(ln)
            if len(cs) == 4 and cs[0] in PATHS15:
                out.setdefault((width, cs[0]), cs[1:])
    return out


PATHS15 = ["iter_get", "iter_dict", "iter_dicts", "list_rs", "to_list", "first", "count", "to_json_list",
           "iter_json_batches", "to_columns", "to_arrow", "to_dataframe", "to_polars", "to_list_rec", "iter_get_rec"]

CONC = "concurrency-oltp-ab-laptop-20261026/ab/ab-score.md"
WP = "which-package-ab-laptop-20261026/ab2/ab-score.md"
P1 = "bindings-post1-glue-ab-laptop-20261109/ab2/ab-score.md"
RT2 = "result-transport-ab-laptop-20261026/ab2/ab-score.md"
RT3 = "result-transport-ab-laptop-20261026/ab3/ab-score.md"
PTR = "native-point-read-ab-laptop-20261030/ab/ab-score.md"
PTO = "native-point-op-glue-ab-laptop-20261104/ab/ab-score.md"
RIDP = "native-rid-param-ab-laptop-20261103/ab2/ab-score.md"
TXG = "native-tx-glue-ab-laptop-20261104/ab/ab-score.md"
TXC = "native-tx-crossings-ab-laptop-20261103/ab/ab-score.md"
STR = "native-streaming-ab-laptop-20261104/ab/ab-score.md"
TS = "native-timeseries-binary-ab-laptop-20261104/ab/ab-score.md"
GB = "native-gb-binary-vectors-ab-laptop-20261104/ab/ab-score.md"
PGC = "python-gc-ingest-ab-laptop-20261025/ab/ab-score.md"
SAVE = "native-save-echo-ab-laptop-20261104/ab/ab-score.md"
JRP3 = "jvm-readpath-glue-ab-laptop-20261103/ab3/ab-score.md"

F = {}
for key, name in [("create_s", "oltp_create_s"), ("update_s", "oltp_update_s"), ("lookup_s", "oltp_lookup_s"),
                  ("select_s", "oltp_select_s"), ("create_p50", "oltp_create_p50_us"), ("create_p99", "oltp_create_p99_us"),
                  ("update_p50", "oltp_update_p50_us"), ("update_p99", "oltp_update_p99_us"),
                  ("lookup_p50", "oltp_lookup_p50_us"), ("lookup_p99", "oltp_lookup_p99_us"),
                  ("select_p50", "oltp_select_p50_us"), ("select_p99", "oltp_select_p99_us"),
                  ("rss", "oltp_peak_rss_mib")]:
    F["c_" + key] = fig(CONC, name, first="oltp1")
F["c_r1"] = fig(CONC, "mix_total_ops_s", first="mixed_r1")
F["c_r4"] = fig(CONC, "mix_total_ops_s", first="mixed_r4")
F["c_r4_wp99"] = fig(CONC, "mix_writer_p99_ms", first="mixed_r4")
F["c_w1"] = fig(CONC, "wr_total_ops_s", first="writers_w1")
F["c_w4"] = fig(CONC, "wr_total_ops_s", first="writers_w4")
F["wp_create"] = fig(WP, "oltp_create_s", first="oltp_s")
F["wp_lookup"] = fig(WP, "oltp_lookup_key_s", first="oltp_s")
F["wp_select"] = fig(WP, "oltp_select_id_s", first="oltp_s")
F["wp_update"] = fig(WP, "oltp_update_s", first="oltp_s")
F["wp_cold"] = fig(WP, "cold_first_query_ms", first="cold")
F["wp_lookup_l"] = fig(WP, "oltp_lookup_key_s", first="oltp_l")
F["wp_select_l"] = fig(WP, "oltp_select_id_s", first="oltp_l")
for key in ["n_create_batched", "n_update_batched", "n_edge_batched", "n_li_par", "n_li_date", "j_li_par"]:
    F["p1_" + key] = fig(P1, key)
    F["p1v_" + key] = verdict(P1, key)
F["p1_n_li_seq"] = fig(P1, "n_li_seq")
F["p1_n_e2_cv"] = fig(P1, "n_e2_cv")
F["p1_j_e2_cv"] = fig(P1, "j_e2_cv")
F["p1_n_g1_cv"] = fig(P1, "n_g1_cv")
na, nb = med(P1, "n_to_arrow_1M"); ja, jb = med(P1, "j_to_arrow_1M")
na1, nb1 = med(P1, "n_to_arrow_100k"); ja1, jb1 = med(P1, "j_to_arrow_100k")
nc, ncb = med(P1, "n_to_columns_1M"); jc, jcb = med(P1, "j_to_columns_1M")
F.update(n_ta1M_A=na, n_ta1M_B=nb, j_ta1M_A=ja, j_ta1M_B=jb, n_ta100_B=nb1, j_ta100_B=jb1,
         n_tc1M_B=ncb, j_tc1M_B=jcb)
F["ptr_sql"] = fig(PTR, "sql_by_id_first_us")
F["ptr_lk"] = fig(PTR, "lookup_by_key_us")
F["pto_lk"] = fig(PTO, "pg_lookup_key_us")
F["pto_rid"] = fig(PTO, "pg_lookup_rid_us")
F["pto_oe"] = fig(PTO, "pg_out_edges_us")
F["rid_save"] = fig(RIDP, "save_us")
F["txg_bc"] = fig(TXG, "tx_begin_commit_us")
F["txg_empty"] = fig(TXG, "tx_empty_us")
F["txc_empty"] = fig(TXC, "rit_empty_us")
F["str_rss"] = fig(STR, "rss_ijb_mib")
F["str_wall"] = fig(STR, "wall_ijb_s")
F["ts_wall"] = fig(TS, "ts_ingest_wall_s")
F["gb_sift"] = fig(GB, "sift_load_s")
F["gb_deep"] = fig(GB, "deep_load_s")
F["pgc_jvm"] = fig(PGC, "docs_insert_s", first="jvm")
F["save_med"] = fig(SAVE, "save_medium_us")
F["jrp_lk"] = fig(JRP3, "lookup_by_key_us")  # WEAK run, quoted only as the reason it is not used


def rt_cell(rt, width, path, size):
    d = rt_cells(rt)
    c = d.get((width, path))
    if not c:
        return "-"
    return c[{"1k": 0, "100k": 1, "1M": 2}[size]]


def rt_valid(width, path, size):
    """A non-weak cell of ab2, else of ab3, else a statement that both are weak."""
    idx = {"100k": 1, "1M": 2}[size]
    for label, rt in (("ab2", RT2), ("ab3", RT3)):
        c = rt_cells(rt).get((width, path))
        if c and c[idx] != "-" and not c[idx].endswith(" W"):
            return f"{c[idx]} ({label})"
    return "weak in ab2 and ab3, not reportable"


for w in ["narrow", "wide", "vec128", "vec768"]:
    for p in ["first", "to_arrow", "to_columns", "to_dataframe", "to_polars", "to_json_list", "iter_json_batches"]:
        for s_ in ["100k", "1M"]:
            F[f"rtv_{w}_{p}_{s_}"] = rt_valid(w, p, s_)
measured = {p for rt in (RT2, RT3) for (w, p), cs_ in rt_cells(rt).items() if any(c != "-" for c in cs_)}
F["rt_measured"] = ", ".join(p for p in PATHS15 if p in measured)
F["rt_unmeasured"] = ", ".join(p for p in PATHS15 if p not in measured)
F["rt_n_unmeasured"] = str(len([p for p in PATHS15 if p not in measured]))
F["rt_n_measured"] = str(len(measured))
for kind in ("to_arrow", "to_columns", "to_dataframe"):
    for size in ("100k", "1M"):
        a_n, b_n = med(P1, f"n_{kind}_{size}")
        a_j, b_j = med(P1, f"j_{kind}_{size}")
        F[f"rmA_{kind}_{size}"] = f"{float(a_n) / float(a_j):.2f}"
        F[f"rmB_{kind}_{size}"] = f"{float(b_n) / float(b_j):.2f}"
F["c_gating"] = str(sum(1 for l in lines(CONC) if l.startswith("|") and len(cells(l)) > 3 and cells(l)[2] == "yes"))
F["rid_save_ab1"] = fig("native-rid-param-ab-laptop-20261103/ab/ab-score.md", "save_us")

# stress and crash
stress = [ln.split() for ln in lines("ingest-integrity-stress-20261110/results/score.txt")[1:]
          if re.match(r"^(cand_jvm|cand_native|rel_jvm|rel_native|jvm|native)\s+\w+\s+\d+\s+\d+", ln)]
F["stress_pairs"] = str(len(stress))
F["stress_cycles"] = str(sum(int(r[2]) for r in stress))
F["stress_silent"] = str(sum(int(r[3]) for r in stress))
F["crash_lines"] = "; ".join(l.strip() for l in lines("ingest-crash-20261110/results/score.txt") if "kill cycles failed" in l)
F["readpath_r6"] = " / ".join(re.sub(r"^R6 first\(\) (\w+): first batch 1 is ([\d.]+) x the default.*$", r"\1 \2 x the default", l)
                               for l in lines("bindings-readpath-profile-20261109/results/score.txt") if l.startswith("R6 first()"))
bdr = [cells(l) for l in lines("bulk-delete-reuse-10709-laptop-20261026/ab/ab-score.md")
       if re.match(r"\| (native|jvm) \|.*measured, small", l)]
F["bdr"] = "; ".join(f"{r[0]}: {r[-1]}" for r in bdr)

# PR -> tag table by git
PRS = [147, 152, 201, 202, 214, 226, 230, 233, 236, 241, 242, 320, 321, 326, 327, 328, 329, 330, 331, 333, 334, 335]
TAGS = ["26.11.1", "26.11.1.post1", "26.11.1.post2"]
rows_pr = []
for n in PRS:
    j = json.loads(subprocess.run(["gh", "pr", "view", str(n), "--repo", "ArcadeData/arcadedb-python", "--json", "title,state,mergeCommit,baseRefName"],
                                  capture_output=True, text=True).stdout or "{}")
    sha = (j.get("mergeCommit") or {}).get("oid")
    inn = []
    for t in TAGS:
        ok = bool(sha) and subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", sha, t]).returncode == 0
        inn.append("yes" if ok else "no")
    rows_pr.append((n, j.get("state"), j.get("baseRefName"), (j.get("title") or "")[:92], inn))

PRTAB = "\n".join(f"| #{n} | {s} | {b} | {t.replace('|', '/')} | {a[0]} | {a[1]} | {a[2]} |" for n, s, b, t, a in rows_pr)

# appendix: result-transport 26.11.1 baseline cells
def appendix(rt, label):
    d = rt_cells(rt)
    out = [f"### {label}\n"]
    for w in ["narrow", "wide", "vec128", "vec768"]:
        out.append(f"\n**{w}** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)\n")
        out.append("| path | 1k (info) | 100k | 1M |\n|---|---|---|---|")
        for p in PATHS15:
            c = d.get((w, p))
            out.append(f"| {p} | " + " | ".join(c if c else ["-", "-", "-"]) + " |")
    return "\n".join(out)

APP = appendix(RT2, "ab2 (26.11.1 pair, bindings 2f28a328be): all 15 paths requested, 7 produced cells") + "\n\n" + appendix(RT3, "ab3 (same pair; reruns of the weak ab2 paths; the study ended WEAK at its cap)")

if MISSING:
    print("MISSING LOOKUPS:", MISSING, file=sys.stderr)

TEMPLATE = (OUT / "template.md").read_text()
text = TEMPLATE
for k, v in F.items():
    text = text.replace("{{" + k + "}}", v)
text = text.replace("{{PRTAB}}", PRTAB).replace("{{APPENDIX}}", APP)
left = re.findall(r"\{\{[^}]+\}\}", text)
if left:
    print("UNRESOLVED:", sorted(set(left)), file=sys.stderr)
(OUT / "crud-matrix.md").write_text(text)
print("written", len(text), "chars; missing", len(MISSING), "unresolved", len(set(left)))

if len(sys.argv) > 1:
    print(json.dumps(F, indent=1))
