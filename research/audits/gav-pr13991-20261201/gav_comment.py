import json, sys, os, re
root, out_path = sys.argv[1], sys.argv[2]
R = ("out-0", "out-1"); ARMS = ("off", "auto", "explicit")
RUN_URL = "https://github.com/humemai/arcadedb/actions/runs/46461946209"
WF_URL = "https://github.com/humemai/arcadedb/blob/5b5be69118f20212628babe318b9b754281c8a22/.github/workflows/tmp-gav-pr13991.yml"
DRV_URL = "https://github.com/humemai/arcadedb/blob/5b5be69118f20212628babe318b9b754281c8a22/tmp-gav/driver.py"
MMDB_URL = "https://github.com/humemai/mmdbbench/blob/af583abc859145765929df119dd2f0933c56cb56/experiments/l2_graph.py"
rows = {(r, a): json.load(open(os.path.join(root, r, f"row-{a}.json"))) for r in R for a in ARMS}
info = {(r, a): json.load(open(os.path.join(root, r, f"info-{a}.json"))) for r in R for a in ARMS}
logs = {r: open(os.path.join(root, r, "log-auto.txt"), errors="replace").read() for r in R}
cpu = {r: re.search(r"Model name:\s+(.+)", open(os.path.join(root, r, "runner.txt")).read()).group(1).strip() for r in R}
build = {r: open(os.path.join(root, r, "BUILD-INFO.txt")).readline().split()[1] for r in R}
assert len(set(build.values())) == 1
head = build["out-0"]
qs = [k[:-7] for k in rows[("out-0", "off")] if k.endswith("_p50_ms") and not k.startswith("warm_")]
iters = {rows[k].get(f"{q}_iters") for k in rows for q in qs}
digests_equal = all(len({rows[k].get(f"res_{q}_digest") for k in rows} - {None}) == 1
                    and None not in {rows[k].get(f"res_{q}_digest") for k in rows} for q in qs)
assert digests_equal
def view(r, a, name, key):
    v = [x for x in info[(r, a)][{"auto": "views_raised_limit", "explicit": "views_after_build"}[a]] if x["name"] == name][0]
    return v[key]
for r in R:
    assert info[(r, "auto")]["views_default_limits"] == [] and info[(r, "off")]["views_raised_limit"] == []
ratio = {q: [rows[(r, "off")][f"{q}_p50_ms"] / rows[(r, "auto")][f"{q}_p50_ms"] for r in R] for q in qs}
big = [q for q in qs if min(ratio[q]) >= 2.5]
small = [q for q in qs if q not in big]
lo = min(min(ratio[q]) for q in big); hi = max(max(ratio[q]) for q in big)
slo = min(min(ratio[q]) for q in small); shi = max(max(ratio[q]) for q in small)
ratio_x = {q: [rows[(r, "off")][f"{q}_p50_ms"] / rows[(r, "explicit")][f"{q}_p50_ms"] for r in R] for q in small}
alo = min(rows[(r, "auto")][f"{q}_p50_ms"] / rows[(r, "explicit")][f"{q}_p50_ms"] for q in big for r in R)
ahi = max(rows[(r, "auto")][f"{q}_p50_ms"] / rows[(r, "explicit")][f"{q}_p50_ms"] for q in big for r in R)
xlo = min(min(v) for v in ratio_x.values()); xhi = max(max(v) for v in ratio_x.values())
mem_auto = view("out-0", "auto", "_auto", "memoryUsageBytes")
assert mem_auto == view("out-1", "auto", "_auto", "memoryUsageBytes")
mem_x = view("out-0", "explicit", "l2gav", "memoryUsageBytes")
est = int(re.search(r"about (\d+) bytes\)", logs["out-0"]).group(1))
skip_line = re.search(r"holds \d+ edges, more than arcadedb\.gavAutoCreateMaxEdges=\d+: no automatic Graph Analytical View", logs["out-0"]).group(0)
nodes = view("out-0", "auto", "_auto", "nodeCount"); edges = view("out-0", "auto", "_auto", "edgeCount")
heap = info[("out-0", "auto")]["max_heap_bytes"]
ready = [info[(r, "auto")]["open_to_ready_s"] for r in R]
opens = [info[(r, "auto")]["open_raised_limit_s"] for r in R]
jv = rows[("out-0", "auto")]["jvm_java_version"]
censored = {r: rows[(r, "off")][f"lsqb_q5_iters"] for r in R if rows[(r, "off")].get("lsqb_q5_censored")}
n_iter = max(iters)
f1 = lambda x: f"{x:,.1f}"
def cell(q, a):
    return " / ".join(f1(rows[(r, a)][f"{q}_p50_ms"]) for r in R)

L = []
L.append(f"Thank you for this. I ran the on-versus-off comparison I offered in #11439: the graph analytics cell of MMDBBench on this PR's head `{head[:7]}`, with `arcadedb.gavAutoCreate` off and on, and the same data and load in each run. Every answer matched across the arms and both runners. With `_auto`, {len(big)} of the {len(qs)} queries ran {lo:.0f} to {hi:.0f} times faster than with the setting off, and took {alo:.1f} to {ahi:.1f} times the time they take with the benchmark's own hand-made view. The {len(small)} queries that read vertex properties gained {slo:.1f} to {shi:.1f} times, against {xlo:.1f} to {xhi:.1f} times with the hand-made view, which copies those properties.")
L.append("")
L.append(f"Median time per query in ms, runner A / runner B ({n_iter} runs per query after a first run). These are shared GitHub runners, so the times are indicative only:")
L.append("")
L.append("| Query | setting off | setting on (`_auto`) | hand-made view | answers |")
L.append("|---|---:|---:|---:|---|")
for q in qs:
    star = " \\*" if q == "lsqb_q5" and censored else ""
    L.append(f"| `{q}` | {cell(q, 'off')}{star} | {cell(q, 'auto')} | {cell(q, 'explicit')} | same in all 6 runs |")
L.append("")
if censored:
    L.append(f"\\* `lsqb_q5` with the setting off: only {censored['out-0']} (A) and {censored['out-1']} (B) of the {n_iter} runs fit the query's 300 s budget, and the medians are over those runs.")
    L.append("")
L.append("What the engine reports for the two views (`SELECT FROM schema:graphAnalyticalViews`):")
L.append("")
L.append("| | `_auto` | hand-made view |")
L.append("|---|---:|---:|")
L.append("| properties copied | none | `id`, `name`, `age`, `city`, edge `since` |")
L.append(f"| `memoryUsageBytes` | {mem_auto:,} | {mem_x:,} |")
L.append(f"| `buildDurationMs`, A / B | {view('out-0','auto','_auto','buildDurationMs'):,} / {view('out-1','auto','_auto','buildDurationMs'):,} | {view('out-0','explicit','l2gav','buildDurationMs'):,} / {view('out-1','explicit','l2gav','buildDurationMs'):,} |")
L.append("")
L.append("Two things I noticed, neither of them a problem as far as I can tell:")
L.append("")
L.append(f"- The estimate in the log line (\"about {est:,} bytes\") was within {abs(mem_auto - est):,} bytes of the `memoryUsageBytes` the built view reports.")
L.append(f"- With the default `arcadedb.gavAutoCreateMaxEdges` this graph ({edges:,} edges) gets no view, and the log says so (`{skip_line}`). Its view takes {mem_auto / heap * 100:.1f}% of the {heap / 2**30:.0f} GiB heap, within the 10% budget, so at the defaults the edge limit is what decides for a graph of this size, not the heap budget. For the runs above I raised the edge limit to 20,000,000.")
L.append("")
L.append("Not tested: writes while the view exists (the overlay and compaction cost the setting's description warns about), reuse of the persisted CSR on the next open, the server and its HTTP API, a graph under the default edge limit, lightweight edges, JDK 21, and the large size of the benchmark.")
L.append("")
L.append("<details><summary>What I ran</summary>")
L.append("")
L.append(f"- Engine: `{head}` (26.12.1-SNAPSHOT), the full distribution built on GitHub Actions, loaded through the `arcadedb-jvm` 26.12.1.dev2 Python wheel with its engine jars replaced by that build, Java {jv} from the wheel, `-Xmx8g`.")
L.append(f"- Data: the LDBC SNB Interactive v1 SF1 network, persons, `KNOWS`, and the message half: {nodes:,} vertices and {edges:,} edges. This is not an LDBC Benchmark Result.")
L.append(f"- Harness: [`l2_graph.py --workload olap --scale sf1full`]({MMDB_URL}), our five aggregates and seven of the LSQB counts (`q6` and `q9` are too long at this size).")
L.append("- Setting off: after the load, the database is closed and opened again with `arcadedb.gavAutoCreate=false`. Setting on: the same, with `true`. The first open kept the default limits (no view, as above), the second raised `arcadedb.gavAutoCreateMaxEdges` to 20,000,000. The setting is set through `GlobalConfiguration` before each open.")
L.append(f"- View build with the setting on: the open returned in {opens[0]:.3f} s / {opens[1]:.3f} s and `_auto` was `READY` {ready[0]:.1f} s / {ready[1]:.1f} s after the open started; the queries started after that.")
L.append("- Hand-made view: the benchmark's own `CREATE GRAPH ANALYTICAL VIEW` over every type, `UPDATE MODE OFF`, setting off.")
L.append(f"- Runners: GitHub-hosted, 4 vCPU and 16 GB each. A ({cpu['out-0']}) ran the arms in the order off, on, hand-made; B ({cpu['out-1']}) in the reverse order.")
L.append(f"- [Workflow run]({RUN_URL}), [workflow]({WF_URL}), [driver]({DRV_URL}).")
L.append("")
L.append("</details>")
text = "\n".join(L) + "\n"
assert ", " not in text and "–" not in text
open(out_path, "w").write(text)
print(text)
