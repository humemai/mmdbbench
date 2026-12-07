"""compare.py RESULTS_DIR > RESULT.md: the matrix, the path-vs-path comparison and the verdict (rule in README.md). Needs no engine."""
import glob, json, os, sys

d = sys.argv[1]
U = {}
for f in sorted(glob.glob(d + "/*.json")):
    r = json.load(open(f))
    if isinstance(r, dict) and "unit" in r: U[r["unit"]] = r
col_fail, json_find, void, diffs, engine = [], [], [], [], []
out = [f"# Merged native build: fault and concurrency probe ({os.path.basename(os.path.abspath(d))})", ""]

out += ["## Case 1: kill -9 mid bulk load", "", "| unit | status | kills | mid-load | acked chunks | lost | partial | torn | dup | index/scan mismatch | CHECK flags | reopen failed | colp / json crossings |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for u, r in U.items():
    if r["case"] != "kill": continue
    s = r["summary"]
    out.append(f"| {u} | {r['status']} | {s['runs']} | {s['mid_load']} | {s['acked_chunks_total']} | {s['acked_lost']} | {s['partial_rows']} | {s['torn_docs']} | {s['duplicates']} | {s['index_mismatch']} | {s['check_flags']} | {s['reopen_failed']} | {s['colp_crossings']} / {s['json_crossings']} |")
c = U.get("control")
out += ["", "## Negative control (the verifier must flag injected faults)", "", (f"{c['status']}: " + ", ".join(f"{k}={'ok' if v.get('detected', v.get('accepted')) else 'MISSED'}" for k, v in c["mutations"].items())) if c else "not run"]
out += ["", "## Case 4: readers during a bulk load", "", "| unit | status | scans | partial chunk | non-contiguous | regressed | uncommitted visible | committed invisible | torn | vanished | reader errors | distinct sizes seen (min per rep) |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for u, r in U.items():
    if r["case"] != "readers": continue
    s = r["summary"]
    out.append(f"| {u} | {r['status']} | {s['scans']} | {s['partial_chunk']} | {s['noncontiguous']} | {s['regressed']} | {s['uncommitted_visible']} | {s['committed_invisible']} | {s['torn_docs']} | {s['vanished']} | {len(s['errors'])} | {s['distinct_m_min']} |")

out += ["", "## Cases 2 and 3: deterministic outcomes", "", "| subcase | columnar ok | json ok | outcomes equal |", "|---|---|---|---|"]
dc, dj = U.get("det-columnar"), U.get("det-json")
if dc and dj:
    jm = {s["name"]: s for s in dj["subcases"]}
    for s in dc["subcases"]:
        j = jm.get(s["name"])
        if j is None:
            out.append(f"| {s['name']} | {s['ok']} | n/a (no json counterpart) | n/a |"); continue
        eq = s["outcome"] == j["outcome"]
        if not eq: diffs.append(f"{s['name']}: columnar {json.dumps(s['outcome'])} vs json {json.dumps(j['outcome'])}")
        out.append(f"| {s['name']} | {s['ok']} | {j['ok']} | {eq} |")
elif dc or dj:
    out.append("| (only one path has a result yet) | | | |")

out += ["", "## Case 5: kill -9 mid GraphBatch load", "", "| unit | status | kills | mid-load | edge-phase kills | acked v chunks | acked e chunks | lost v | lost e | partial v | torn v | torn e | dangling edges | dup | CHECK flags | list errors | adjacency (unclosed runs, max) | reopen failed |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for u, r in U.items():
    if r["case"] != "graphbatch": continue
    s = r["summary"]
    out.append(f"| {u} | {r['status']} | {s['runs']} | {s['mid_load']} | {s['edge_phase_kills']} | {s['acked_v']} | {s['acked_e']} | {s['lost_v']} | {s['lost_e']} | {s['partial_v']} | {s['torn_v']} | {s['torn_e']} | {s['dangling']} | {s['dup']} | {s['check_flags']} | {s['trav_errors']} | {s['adjacency_max_unclosed']} | {s['reopen_failed']} |")
c5 = U.get("control5")
out += ["", "Negative control (case 5 verifier): " + ((f"{c5['status']}: " + ", ".join(f"{k}={'ok' if v.get('detected', v.get('accepted')) else 'MISSED'}" for k, v in c5["mutations"].items())) if c5 else "not run")]
out += ["", "## Case 6: Ctrl-C (SIGINT)", "", "| unit | status | runs | on time | KeyboardInterrupt | other outcome | late | abort/crash | follow-up failed | reopen failed | CHECK flags | partial chunk | torn | chained from ArcadeDBError | handler in child |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for u, r in U.items():
    if r["case"] != "sigint": continue
    s = r["summary"]
    out.append(f"| {u} | {r['status']} | {s['runs']} | {s['on_time']} | {s['keyboard_interrupt']} | {s['other']} | {s['late']} | {s['crash']} | {s['followup_failed']} | {s['reopen_failed']} | {s['check_flags']} | {s['partial']} | {s['torn']} | {s['chained']} | {s['handler']} |")
out += ["", "## Case 7: kill -9 during AsyncExecutor transaction()", "", "| unit | status | kills | mid-load | acked tx | acked incomplete | partial tx | cross-type partial | errored tx with rows | dup | torn | index mismatch | CHECK flags | reopen failed | tx after kill (complete/total, sum) |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for u, r in U.items():
    if r["case"] != "async": continue
    s = r["summary"]
    out.append(f"| {u} | {r['status']} | {s['runs']} | {s['mid_load']} | {s['acked_tx']} | {s['acked_incomplete']} | {s['partial_tx']} | {s['cross_partial']} | {s['errored_with_rows']} | {s['dup']} | {s['torn']} | {s['index_mismatch']} | {s['check_flags']} | {s['reopen_failed']} | {s['complete_tx']}/{s['stored_tx']} |")
for u, r in U.items():
    for f in r.get("engine_findings") or []: engine.append(f"{u}: {f}")

# partial chunk visible to a reader: an engine READ_COMMITTED scan against a multi-page commit (amendment 1); columnar fails only if json never shows it
for u, r in U.items():
    if r["case"] == "readers" and r["path"] == "columnar":
        j = U.get(u.replace("readers-columnar", "readers-json"))
        pc, pj = r["summary"]["partial_chunk"], (j["summary"]["partial_chunk"] if j else None)
        if pc and pj == 0: col_fail.append(f"{u}: {pc} partial chunk(s) visible to readers, json path 0")
        elif pc and pj: engine.append(f"{u}: partial chunk visible to readers on BOTH paths (columnar {pc} of {r['summary']['scans']} scans, json {pj} of {j['summary']['scans']}): engine-level, not the path")
for u, r in U.items():
    st, path = r["status"], r["path"]
    if st == "VOID": void.append(f"{u}: {'; '.join(r['void'])}")
    elif st == "FAIL" and path in ("columnar", "native"): col_fail.append(u)
    elif st == "FAIL": json_find.append(u)
if diffs: col_fail.append("outcome differs between paths in %d subcase(s)" % len(diffs))
out += ["", "## Differences and failures", ""]
out += [f"- columnar FAIL: {x}" for x in col_fail] + [f"- json-path finding (not a columnar fail): {x}" for x in json_find] + [f"- engine-level finding, both paths (not a columnar fail): {x}" for x in engine] + [f"- VOID: {x}" for x in void] + [f"- outcome difference: {x}" for x in diffs]
if not (col_fail or json_find or engine or void or diffs): out.append("- none")
for u, r in U.items():
    for f in (r.get("failures") or [])[:1]: out.append(f"- first failed run of {u}: `{json.dumps({k: f.get(k) for k in ('it','count','acked_chunks','acked_lost','partial_rows','torn_docs','duplicates','check_flags','error')})}`")
    for s in r.get("subcases") or []:
        if not s["ok"]: out.append(f"- failed subcase {u}/{s['name']}: `{json.dumps(s['outcome'])}` {s.get('detail','')[:160]}")
verdict = "FAIL" if col_fail else ("VOID" if void else ("PASS" if len(U) else "EMPTY"))
out.insert(2, f"VERDICT {verdict} (units: {len(U)}; columnar fails: {len(col_fail)}; json-path findings: {len(json_find)}; engine-level findings: {len(engine)}; void: {len(void)})")
out.insert(3, "")
print("\n".join(out))
