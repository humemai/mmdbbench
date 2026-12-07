#!/usr/bin/env python3
"""Why were the dense large-tier (deep10m) cells of qC06 (rep 1) slower than their later reps (qC14 rep 2, qC22 rep 3)?

Stdlib only. Run: python3 -I dense_rep1.py > output.md   (cwd = this folder; inputs are copies under ./inputs).
Every figure in README.md comes from this output. Read-only: nothing here touches the mini.

Inputs (inputs/): dense_rows.jsonl (18 search rows), mp_rows.jsonl (17 multipass overlay rows), manifests/ (one per cell),
STATUS_qC06_qC14_qC22.txt (stage lines incl. TEMP GATE lines), sar/*.csv (sadf -d -U of the mini's sysstat files, 10 min samples,
timestamp = END of interval), journal_kernel.txt (thermal lines), backup-repos_user.txt (user journal of the backup unit).
"""
import csv, json, math, os, re, statistics as st
from collections import defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
IN = os.path.join(HERE, "inputs")
BACKENDS = ["arangodb_dense", "pgvector_dense", "mongodb_dense", "duckdb_vss_dense", "sqlite_vec_dense", "ladybug_dense"]
SHORT = {"arangodb_dense": "arangodb", "pgvector_dense": "pgvector", "mongodb_dense": "mongodb", "duckdb_vss_dense": "duckdb_vss",
         "sqlite_vec_dense": "sqlite_vec", "ladybug_dense": "ladybug"}
STAGE = {1: "qC06", 2: "qC14", 3: "qC22"}
MULTI = [b for b in BACKENDS if b != "sqlite_vec_dense"]  # sqlite_vec build is single-threaded


def ts(s):
    s = s.strip().replace("Z", "+00:00")
    return datetime.fromisoformat(s).astimezone(timezone.utc).timestamp()


def fmt_t(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%m-%dT%H:%M")


def f(x, nd=1):
    if x is None:
        return "-"
    return f"{x:.{nd}f}"


def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    pts = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if len(pts) < 4:
        return None, len(pts)
    ra, rb = rank([p[0] for p in pts]), rank([p[1] for p in pts])
    ma, mb = st.mean(ra), st.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))
    return (num / den if den else None), len(pts)


def jl(p):
    return [json.loads(l) for l in open(os.path.join(IN, p)) if l.strip()]


rows = jl("dense_rows.jsonl")
mprows = jl("mp_rows.jsonl")
main = {(r["backend"], r["rep"]): r for r in rows}
mpd = {(r["backend"], r["rep"]): r for r in mprows}

# ---------- cell windows from STATUS TEMP GATE lines ----------
gate_begin, gate_done, gate_temp = {}, {}, {}
stage_end = {}
pat = re.compile(r"^\[([^\]]+)\] (qC\d+): l3d/deep10m/(\w+)/search( multipass)? TEMP GATE: (.*)$")
for line in open(os.path.join(IN, "STATUS_qC06_qC14_qC22.txt")):
    m = pat.match(line.strip())
    if m:
        t, stg, be, mp, rest = ts(m.group(1)), m.group(2), m.group(3), bool(m.group(4)), m.group(5)
        key = (stg, be, "mp" if mp else "main")
        if rest.startswith("package"):
            gate_begin[key] = t
            gate_temp[key] = float(re.search(r"package ([\d.]+) C", rest).group(1))
        elif rest.startswith("start"):
            w = int(re.search(r"waited (\d+) s", rest).group(1))
            gate_done[key] = (t, w)
    m2 = re.match(r"^\[([^\]]+)\] (qC\d+): deep10m overlay dir holds", line.strip())
    if m2:
        stage_end[m2.group(2)] = ts(m2.group(1))
cells = {}  # key -> dict(start,end,wait,order)
for stg in STAGE.values():
    keys = sorted([k for k in gate_done if k[0] == stg], key=lambda k: gate_done[k][0])
    for i, k in enumerate(keys):
        start, w = gate_done[k]
        if i + 1 < len(keys):
            nk = keys[i + 1]
            end = gate_done[nk][0] - gate_done[nk][1]
        else:
            end = stage_end.get(stg, start)  # qC22's last cell (ladybug multipass) was still running at the snapshot: no row, not used
        cells[k] = dict(start=start, end=end, wait=w, order=i + 1, ncell=len(keys))

# ---------- sar ----------
def read_sar(name):
    out = []
    with open(os.path.join(IN, "sar", name + ".csv")) as fh:
        for r in csv.reader(fh, delimiter=";"):
            out.append(r)
    return out

cpu = defaultdict(dict)  # t_end -> cpu -> (usr,sys,iow,idle); interval stored
sar_int = {}
for r in read_sar("cpu"):
    t, iv, c = int(r[2]), int(r[1]), int(r[3])
    cpu[t][c] = (float(r[4]), float(r[6]), float(r[7]), float(r[9]))
    sar_int[t] = iv
pag, mem, swp, dsk, que = {}, {}, {}, defaultdict(dict), {}
for r in read_sar("paging"):
    pag[int(r[2])] = dict(pgpgin=float(r[3]), majflt=float(r[6]), scank=float(r[8]), scand=float(r[9]), steal=float(r[10]))
for r in read_sar("mem"):
    mem[int(r[2])] = dict(free=int(r[3]), cached=int(r[8]), dirty=int(r[13]))
for r in read_sar("swap"):
    swp[int(r[2])] = int(r[4])
for r in read_sar("disk"):
    dsk[int(r[2])][r[3]] = (float(r[5]), float(r[6]))
for r in read_sar("queue"):
    que[int(r[2])] = dict(runq=int(r[3]), ld1=float(r[5]), blocked=int(r[8]))


def window(t0, t1):
    """time-weighted overlap of sar samples (interval [t-iv, t]) with [t0, t1]; returns list of (t, weight_s)"""
    res = []
    for t, iv in sar_int.items():
        ov = min(t, t1) - max(t - iv, t0)
        if ov > 0:
            res.append((t, ov))
    return sorted(res)


def wmean(ws, fn):
    vals = [(fn(t), w) for t, w in ws if fn(t) is not None]
    tw = sum(w for _, w in vals)
    return sum(v * w for v, w in vals) / tw if tw else None


def sar_cell(t0, t1):
    ws = window(t0, t1)
    d = {"n": len(ws), "cov": sum(w for _, w in ws) / (t1 - t0) if t1 > t0 else 0}
    pset = range(0, 12)
    oth = range(12, 20)
    d["busy_0_11"] = wmean(ws, lambda t: sum(100 - cpu[t][c][3] for c in pset if c in cpu[t]) / 100.0)  # cores busy
    d["busy_12_19"] = wmean(ws, lambda t: sum(100 - cpu[t][c][3] for c in oth if c in cpu[t]) / 100.0)
    d["sys_share_0_11"] = wmean(ws, lambda t: (sum(cpu[t][c][1] for c in pset) / max(1e-9, sum(100 - cpu[t][c][3] for c in pset))))
    d["iowait_all"] = wmean(ws, lambda t: cpu[t][-1][2])
    d["pgpgin_MBs"] = wmean(ws, lambda t: pag[t]["pgpgin"] / 1024.0 if t in pag else None)
    d["majflt_s"] = wmean(ws, lambda t: pag[t]["majflt"] if t in pag else None)
    d["scand_s"] = wmean(ws, lambda t: pag[t]["scand"] if t in pag else None)
    d["scank_s"] = wmean(ws, lambda t: pag[t]["scank"] if t in pag else None)
    d["cached_GB"] = wmean(ws, lambda t: mem[t]["cached"] / 1048576.0 if t in mem else None)
    d["cached_first_GB"] = (mem[ws[0][0]]["cached"] / 1048576.0) if ws and ws[0][0] in mem else None
    d["free_min_GB"] = min((mem[t]["free"] for t, _ in ws if t in mem), default=0) / 1048576.0
    d["swap_max_MB"] = max((swp[t] for t, _ in ws if t in swp), default=0) / 1024.0
    d["nvme_rd_GB"] = sum(dsk[t].get("nvme0n1", (0, 0))[0] * w for t, w in ws) / 1048576.0
    d["nvme_wr_GB"] = sum(dsk[t].get("nvme0n1", (0, 0))[1] * w for t, w in ws) / 1048576.0
    d["ld1"] = wmean(ws, lambda t: que[t]["ld1"] if t in que else None)
    d["blocked_max"] = max((que[t]["blocked"] for t, _ in ws if t in que), default=0)
    return d


# ---------- backup journal ----------
bk_runs = []
cur = None
for line in open(os.path.join(IN, "backup-repos_user.txt")):
    m = re.match(r"^(\S+) mini systemd\[\d+\]: backup-repos.service: Consumed .* over (?:(\d+)min )?([\d.]+)s wall clock", line)
    s = re.match(r"^(\S+) mini systemd\[\d+\]: Started backup-repos.service", line)
    if s:
        cur = [ts(s.group(1)), None]
        bk_runs.append(cur)
    elif m and cur:
        cur[1] = ts(m.group(1))
known = [b[1] - b[0] for b in bk_runs if b[1]]
med_bk = st.median(known) if known else 240
for b in bk_runs:
    b.append(b[1] is not None)
    if b[1] is None:
        b[1] = b[0] + med_bk


def bk_overlap(t0, t1):
    ov = sum(max(0, min(b[1], t1) - max(b[0], t0)) for b in bk_runs)
    unk = any(max(0, min(b[1], t1) - max(b[0], t0)) > 0 and not b[2] for b in bk_runs)
    return ov, unk


# ---------- thermal journal lines ----------
thr_lines = []
for line in open(os.path.join(IN, "journal_kernel.txt")):
    if "above threshold" in line:
        thr_lines.append(ts(line.split()[0]))

# ---------- per-cell assembly ----------
recs = []
for be in BACKENDS:
    for rep in (1, 2, 3):
        for kind, src in (("main", main), ("mp", mpd)):
            r = src.get((be, rep))
            if r is None:
                continue
            c = cells[(STAGE[rep], be, kind)]
            wall = c["end"] - c["start"]
            sr = sar_cell(c["start"], c["end"])
            cpu_cores = r["cpu_usec_sum"] / 1e6 / wall
            rec = dict(be=be, rep=rep, kind=kind, stage=STAGE[rep], start=c["start"], end=c["end"], wall=wall, wait=c["wait"],
                       order=c["order"], build=r["build_s"], ingest=r.get("ingest_s"), index=r.get("index_s"),
                       p50=r.get("query_p50_ms"), cpu_ks=r["cpu_usec_sum"] / 1e9, cpu_cores=cpu_cores,
                       t0=r["host_temp_c_start"], t1=r["host_temp_c_end"], gate_c=r["precell_gate_temp_c"],
                       thr_ms_s=r["host_throttled_ms"] / wall, thr_ev_s=(r["host_throttle_count_end"] - r["host_throttle_count_start"]) / wall,
                       dma=r["cpu_dma_latency_us"], io_load_rd=r.get("io_load_read_mib"), io_sum_rd=r.get("io_read_mib_sum"),
                       rowts=ts(r["ts_utc"]), sar=sr)
            ov, unk = bk_overlap(c["start"], c["end"])
            rec["bk_s"], rec["bk_unk"] = ov, unk
            rec["thr_journal"] = sum(1 for t in thr_lines if c["start"] <= t <= c["end"])
            rec["outside_cores"] = (sr["busy_0_11"] + sr["busy_12_19"] - cpu_cores) if sr["busy_0_11"] is not None else None
            recs.append(rec)
R = {(x["be"], x["rep"], x["kind"]): x for x in recs}

out = []
P = out.append
P("# Dense deep10m rep 1 (qC06) against reps 2 and 3: script output\n")
P("Every figure below is computed by `dense_rep1.py` from the copies under `inputs/`. Cell window = from the end of its pre-cell TEMP GATE wait "
  "(STATUS.txt) to the start of the next cell's gate wait (or the stage's overlay line for the last cell). `main` = the search row (build, "
  "queries); `mp` = the multipass overlay row (a second, independent build of the same cell in the same stage). rep 1 = qC06, rep 2 = qC14 "
  "(excluded as turbo-affected, DECISIONS #228), rep 3 = qC22 (turbo guarded, idle-state hold 0 us, DECISIONS #234).\n")

# window consistency
P("## 0. Window check (main row `ts_utc` is the END of the cell; difference to the STATUS-derived end)\n")
diffs = [abs(x["rowts"] - x["end"]) for x in recs if x["kind"] == "main"]
P(f"- main cells: {len(diffs)}; |row ts_utc - derived end|: median {f(st.median(diffs),0)} s, max {f(max(diffs),0)} s")
P(f"- sar samples: {len(sar_int)} (10 min); per-cell coverage (share of the cell window covered by samples): min {f(min(x['sar']['cov'] for x in recs),2)}")
P(f"- backup runs in the journal: {len(bk_runs)}; with a recorded end {len(known)}; median wall {f(med_bk,0)} s (runs without an end line are given this length and flagged `?`)")
P(f"- kernel 'above threshold' lines in the journal copy: {len(thr_lines)} (first {fmt_t(min(thr_lines))} UTC)\n")

# ---------- 1. per cell table ----------
P("## 1. Per-cell table (main rows)\n")
P("`build` = build_s; `ingest`/`index` = its two parts; `p50` = query_p50_ms; `cpu cores` = cgroup cpu seconds (server + client) per wall second of the "
  "cell; `thr ms/s` = host thermal-throttle ms per wall second (row counters); `thr ev/s` = throttle events per second; `T start/end` = package C at row "
  "start/end; `gate` = pre-cell wait (s); `bk s` = seconds of backup-repos running in the cell (`?` = end not in journal); `busy 0-11` / `busy 12-19` = "
  "cores busy (sar); `outside` = sar busy cores (all 20) minus cgroup cores = CPU use by everything outside the cell's containers.\n")
P("| backend | rep | stage | order | wall s | build s | ingest s | index s | p50 ms | cpu cores | thr ms/s | thr ev/s | T start/end | gate s | bk s | busy 0-11 | busy 12-19 | outside | dma us |")
P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for be in BACKENDS:
    for rep in (1, 2, 3):
        x = R[(be, rep, "main")]
        s = x["sar"]
        P(f"| {SHORT[be]} | {rep} | {x['stage']} | {x['order']}/{x['ncell'] if 'ncell' in x else cells[(x['stage'],be,'main')]['ncell']} | {f(x['wall'],0)} | {f(x['build'],0)} | {f(x['ingest'],0)} | {f(x['index'],0)} | {f(x['p50'])} | "
          f"{f(x['cpu_cores'],2)} | {f(x['thr_ms_s'],0)} | {f(x['thr_ev_s'],0)} | {f(x['t0'],0)}/{f(x['t1'],0)} | {x['wait']} | {f(x['bk_s'],0)}{'?' if x['bk_unk'] else ''} | "
          f"{f(s['busy_0_11'],2)} | {f(s['busy_12_19'],2)} | {f(x['outside_cores'],2)} | {x['dma']} |")
P("")
P("## 1b. Per-cell table (multipass overlay rows, a second build of the same cell)\n")
P("| backend | rep | stage | wall s | build s | cpu cores | thr ms/s | thr ev/s | T start/end | gate s | bk s | busy 0-11 | busy 12-19 | outside |")
P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for be in BACKENDS:
    for rep in (1, 2, 3):
        x = R.get((be, rep, "mp"))
        if not x:
            P(f"| {SHORT[be]} | {rep} | {STAGE[rep]} | - | - | - | - | - | - | - | - | - | - | - |")
            continue
        s = x["sar"]
        P(f"| {SHORT[be]} | {rep} | {x['stage']} | {f(x['wall'],0)} | {f(x['build'],0)} | {f(x['cpu_cores'],2)} | {f(x['thr_ms_s'],0)} | {f(x['thr_ev_s'],0)} | "
          f"{f(x['t0'],0)}/{f(x['t1'],0)} | {x['wait']} | {f(x['bk_s'],0)}{'?' if x['bk_unk'] else ''} | {f(s['busy_0_11'],2)} | {f(s['busy_12_19'],2)} | {f(x['outside_cores'],2)} |")
P("")

# ---------- 2. ratios ----------
P("## 2. Ratios against rep 1, by phase (main rows)\n")
P("| backend | build r2/r1 | build r3/r1 | ingest r2/r1 | ingest r3/r1 | index r2/r1 | index r3/r1 | cpu-s r2/r1 | cpu-s r3/r1 | p50 r2/r1 | p50 r3/r1 | mp build r2/r1 | mp build r3/r1 |")
P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
def ratio(a, b):
    return None if a is None or b is None or not b else a / b
for be in BACKENDS:
    a = [R[(be, k, "main")] for k in (1, 2, 3)]
    m = [R.get((be, k, "mp")) for k in (1, 2, 3)]
    def rr(key, i):
        return ratio(a[i][key], a[0][key])
    mm = lambda i: ratio(m[i]["build"], m[0]["build"]) if m[i] and m[0] else None
    P(f"| {SHORT[be]} | {f(rr('build',1),2)} | {f(rr('build',2),2)} | {f(rr('ingest',1),2)} | {f(rr('ingest',2),2)} | {f(rr('index',1),2)} | {f(rr('index',2),2)} | "
      f"{f(rr('cpu_ks',1),2)} | {f(rr('cpu_ks',2),2)} | {f(rr('p50',1),2)} | {f(rr('p50',2),2)} | {f(mm(1),2)} | {f(mm(2),2)} |")
P("")
sh = {}
for be in MULTI:
    a = [R[(be, k, "main")] for k in (1, 2, 3)]
    if all(x["index"] for x in a) and a[0]["ingest"]:
        sh[be] = ((a[0]["build"] - a[1]["build"]), (a[0]["index"] - a[1]["index"]), (a[0]["ingest"] - a[1]["ingest"]))
P("Where the rep-1 excess over rep 2 sits (seconds, rep 1 minus rep 2): " + "; ".join(
    f"{SHORT[b]} build {f(v[0],0)} = index {f(v[1],0)} + ingest {f(v[2],0)}" for b, v in sh.items()))
P("")

# ---------- 3. hypothesis (a): thermal ----------
P("## 3. Hypothesis (a): thermal throttling\n")
P("Spearman rank correlation, over the 5 multi-threaded backends x 3 reps (n = 15, main rows) and over the 5 x up to 3 multipass rows, between a cell's "
  "slowdown (its build_s over the smallest build_s of the same backend and kind) and each candidate. A throttle explanation needs a clear positive correlation with the throttle measures.\n")
P("| set | measure | rho | n |")
P("|---|---|---|---|")
for kind in ("main", "mp"):
    pts = [R[(be, rep, kind)] for be in MULTI for rep in (1, 2, 3) if (be, rep, kind) in R]
    slow = []
    for x in pts:
        mn = min(R[(x["be"], k, kind)]["build"] for k in (1, 2, 3) if (x["be"], k, kind) in R)
        slow.append(x["build"] / mn)
    for name, fn in (("thr ms/s", lambda x: x["thr_ms_s"]), ("thr ev/s", lambda x: x["thr_ev_s"]), ("T end", lambda x: x["t1"]),
                     ("T start", lambda x: x["t0"]), ("gate wait s", lambda x: x["wait"]), ("busy 0-11", lambda x: x["sar"]["busy_0_11"]),
                     ("busy 12-19", lambda x: x["sar"]["busy_12_19"]), ("outside cores", lambda x: x["outside_cores"]),
                     ("rep number", lambda x: x["rep"])):
        rho, n = spearman(slow, [fn(x) for x in pts])
        P(f"| {kind} | {name} | {f(rho,2)} | {n} |")
P("")
P("Throttle rate per rep, medians over the 5 multi-threaded backends (main rows): " + "; ".join(
    f"rep {k}: thr ms/s {f(st.median(R[(b,k,'main')]['thr_ms_s'] for b in MULTI),0)}, thr ev/s {f(st.median(R[(b,k,'main')]['thr_ev_s'] for b in MULTI),0)}, "
    f"T end {f(st.median(R[(b,k,'main')]['t1'] for b in MULTI),0)}, build {f(st.median(R[(b,k,'main')]['build'] for b in MULTI),0)} s" for k in (1, 2, 3)))
P("")
sq = [R[("sqlite_vec_dense", k, "main")] for k in (1, 2, 3)]
P("Control, single-threaded build (sqlite_vec, main): " + "; ".join(
    f"rep {x['rep']} build {f(x['build'],1)} s, T end {f(x['t1'],0)}, thr ms/s {f(x['thr_ms_s'],0)}, dma {x['dma']}" for x in sq))
P("")
P("Kernel throttle journal lines ('above threshold') inside each cell window (the journal copy starts " + fmt_t(min(thr_lines)) + " UTC, after qC06's first 14 h): " +
  "; ".join(f"{STAGE[k]}: {sum(R[(b,k,kd)]['thr_journal'] for b in BACKENDS for kd in ('main','mp') if (b,k,kd) in R)}" for k in (1, 2, 3)))
P("")

# ---------- 4. hypothesis (b): cold cache ----------
P("## 4. Hypothesis (b): cold page cache / first touch of the dataset\n")
ds = open(os.path.join(IN, "dataset_stat.txt")).read()
mt = re.findall(r"(deep_base\.npy) (\d+) (\S+ \S+)", ds)
P(f"- dataset file on the mini: {mt[0][0]} {mt[0][1]} bytes, mtime {mt[0][2]} (before every rep; no file change between reps; sha256 not computed, it would read 3.8 GB on the benchmark host)")
nd = sum(1 for l in open(os.path.join(IN, "STATUS_dropcache_grep.txt")) if l.strip() and not l.startswith("#"))
P(f"- drop-caches lines in the full STATUS.txt, 2026-10 and 2026-11 (grep result in inputs/STATUS_dropcache_grep.txt): {nd}; the kernel-keyword journal pull of the three stage windows also lists none (windows.txt)")
P("")
P("| backend | rep | io_load_read MiB (cgroup) | io_read_sum MiB | ingest s | sar nvme read GB in cell | sar pgpgin MB/s | majflt/s | cache GB at cell start | cache GB mean | free min GB | direct reclaim scand/s | kswapd scank/s | swap max MB | iowait % |")
P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for be in BACKENDS:
    for rep in (1, 2, 3):
        x = R[(be, rep, "main")]
        s = x["sar"]
        P(f"| {SHORT[be]} | {rep} | {f(x['io_load_rd'],1)} | {f(x['io_sum_rd'],1)} | {f(x['ingest'],0)} | {f(s['nvme_rd_GB'],1)} | {f(s['pgpgin_MBs'],1)} | {f(s['majflt_s'],2)} | "
          f"{f(s['cached_first_GB'],1)} | {f(s['cached_GB'],1)} | {f(s['free_min_GB'],1)} | {f(s['scand_s'],1)} | {f(s['scank_s'],1)} | {f(s['swap_max_MB'],0)} | {f(s['iowait_all'],2)} |")
P("")
P("Dataset size 3836160128 bytes = " + f(3836160128 / 1048576, 0) + " MiB; a cold first read inside a cell's cgroup would show at least that in io_load_read_mib.")
P("")

# ---------- 5. hypothesis (c): concurrent host load ----------
P("## 5. Hypothesis (c): concurrent host load\n")
P("Backup runs (user journal of backup-repos.service, laptop pull to the mini's HDD; `?` = no end line in the journal copy):\n")
P("| start (UTC) | end | wall s | overlaps cells |")
P("|---|---|---|---|")
for b in bk_runs:
    ov = [f"{SHORT[x['be']]} r{x['rep']} {x['kind']}" for x in recs if min(b[1], x['end']) - max(b[0], x['start']) > 0]
    P(f"| {fmt_t(b[0])} | {fmt_t(b[1])}{'' if b[2] else '?'} | {f(b[1]-b[0],0)} | {', '.join(ov) if ov else '-'} |")
P("")
P("Backup seconds inside the cell windows, main + mp rows, summed per rep: " + "; ".join(
    f"rep {k}: {f(sum(x['bk_s'] for x in recs if x['rep']==k),0)} s of {f(sum(x['wall'] for x in recs if x['rep']==k),0)} s" for k in (1, 2, 3)))
P("")
P("CPU use outside the cell's containers (sar busy cores on all 20 CPUs minus cgroup cores), median per rep over the main cells: " + "; ".join(
    f"rep {k}: {f(st.median(x['outside_cores'] for x in recs if x['rep']==k and x['kind']=='main'),2)} cores (max {f(max(x['outside_cores'] for x in recs if x['rep']==k and x['kind']=='main'),2)})" for k in (1, 2, 3)))
P("")
P("Busy cores on the E-cores 12-19 (outside the cell cpuset), median per rep: " + "; ".join(
    f"rep {k}: {f(st.median(x['sar']['busy_12_19'] for x in recs if x['rep']==k and x['kind']=='main'),2)}" for k in (1, 2, 3)))
P("")

# ---------- 5b. cpu seconds, sys share ----------
P("## 5b. Where the extra CPU went (sar, cpus 0-11)\n")
P("| backend | rep | build s | cgroup cpu cores | sar busy 0-11 | system share of busy 0-11 | load avg 1 | blocked max |")
P("|---|---|---|---|---|---|---|---|")
for be in BACKENDS:
    for rep in (1, 2, 3):
        x = R[(be, rep, "main")]
        s = x["sar"]
        P(f"| {SHORT[be]} | {rep} | {f(x['build'],0)} | {f(x['cpu_cores'],2)} | {f(s['busy_0_11'],2)} | {f(s['sys_share_0_11'],3)} | {f(s['ld1'],2)} | {s['blocked_max']} |")
P("")

# ---------- 6. config diff ----------
P("## 6. Hypothesis (d): configuration of these cells, rep 1 vs 2 vs 3\n")
CFG = ["cpuset", "mem_cap", "client_mem_cap", "server_mem_cap", "server_cpuset", "server_cmd", "server_image", "durability_class", "n_docs", "dims", "k",
       "n_queries", "m", "ef_construction", "hnsw_M", "quantization", "ivf_nlists", "ivf_resolved_nlists", "backend_version", "engine_version",
       "harness_arcadedb_version", "image", "jpype_version", "server_shm_size", "topology", "mem_split", "producer", "dense_id_index", "instrument",
       "engine_commit", "mem_probe_phases", "cpu_dma_latency_us", "tier", "workload", "bench_host"]
MANI = ["heap", "mem", "client_mem", "cpuset", "workers", "reps", "seed", "ncpu", "arcadedb_http_client", "jpype_version"]
diffs = []
for be in BACKENDS:
    rs = [main[(be, k)] for k in (1, 2, 3)]
    for key in CFG:
        v = [json.dumps(r.get(key)) for r in rs]
        if len(set(v)) > 1:
            diffs.append((SHORT[be], "row." + key, [str(r.get(key))[:40] for r in rs]))
    mf = [json.load(open(os.path.join(IN, "manifests", "manifest-%s.json" % r["manifest"]))) for r in rs]
    for key in MANI:
        v = [json.dumps(m.get(key)) for m in mf]
        if len(set(v)) > 1:
            diffs.append((SHORT[be], "manifest." + key, [str(m.get(key)) for m in mf]))
    for key in sorted(set().union(*[set(m["runner_env"]) for m in mf])):
        v = [json.dumps(m["runner_env"].get(key)) for m in mf]
        if len(set(v)) > 1:
            diffs.append((SHORT[be], "runner_env." + key, [str(m["runner_env"].get(key)) for m in mf]))
    ik = sorted(set().union(*[set(m["images"]) for m in mf]))
    for key in ik:
        v = [m["images"].get(key) for m in mf]
        if len(set(v)) > 1:
            diffs.append((SHORT[be], "image " + key.split("@")[0], [str(x)[7:19] if x else "-" for x in v]))
    ec = [json.dumps(m["engine_config"], sort_keys=True) for m in mf]
    if len(set(ec)) > 1:
        diffs.append((SHORT[be], "manifest.engine_config", ["differs"] * 3))
P("Fields that differ between rep 1, 2 and 3 of the same backend (everything listed in the script's CFG/MANI lists, every runner_env key, every image digest). "
  "Fields not listed here were identical for all six backends.\n")
P("| backend | field | rep 1 | rep 2 | rep 3 |")
P("|---|---|---|---|---|")
for b, k, v in diffs:
    P(f"| {b} | {k} | {v[0]} | {v[1]} | {v[2]} |")
P("")
same = [k for k in CFG if not any(d[1] == "row." + k for d in diffs)]
P("Row fields identical in all six backends: " + ", ".join(same))
P("")
# search-parameter detail
P("Index-build parameters that the harness set per cell (rows): " + "; ".join(
    f"{SHORT[b]}: " + "/".join(f"m={main[(b,k)].get('m')},efc={main[(b,k)].get('ef_construction')},nlists={main[(b,k)].get('ivf_nlists')}" for k in (1, 2, 3)) for b in MULTI))
P("")

# ---------- 7. order inside the stage ----------
P("## 7. Order inside the stage, and the hot start of rep 1\n")
P("| rep | cell order (main then mp, as run) | gate waits s | T at gate end |")
P("|---|---|---|---|")
for rep in (1, 2, 3):
    ks = sorted([k for k in cells if k[0] == STAGE[rep]], key=lambda k: cells[k]["order"])
    P(f"| {rep} | " + ", ".join(f"{SHORT[k[1]+'' if k[1] in SHORT else k[1]] if k[1] in SHORT else k[1]}{'*' if k[2]=='mp' else ''}" for k in ks) + " | " +
      ", ".join(str(cells[k]['wait']) for k in ks) + " | 70 (gate) |")
P("")
P("(`*` = multipass overlay cell.) Gate waits, median over the cells of each stage: " + "; ".join(
    f"{STAGE[k]}: {f(st.median(c['wait'] for kk, c in cells.items() if kk[0]==STAGE[k]),0)} s" for k in (1, 2, 3)))
P("")
P("Row temperature at the END of each cell (C), median over all cells: " + "; ".join(
    f"rep {k}: {f(st.median(x['t1'] for x in recs if x['rep']==k),0)} (n {sum(1 for x in recs if x['rep']==k)})" for k in (1, 2, 3)))
P("")
# build per second rank within stage: first cell vs the rest
P("## 8. Same-rep repeatability (main build vs mp build, same cell, same stage)\n")
P("| backend | rep | main build s | mp build s | mp / main |")
P("|---|---|---|---|---|")
for be in BACKENDS:
    for rep in (1, 2, 3):
        a, b = R.get((be, rep, "main")), R.get((be, rep, "mp"))
        if a and b:
            P(f"| {SHORT[be]} | {rep} | {f(a['build'],0)} | {f(b['build'],0)} | {f(b['build']/a['build'],2)} |")
P("")

# ---------- 9. P-core clock (mini wear sampler, 5 min samples, only exists from 2026-11-02) ----------
P("## 9. P-core clock during the cells (mini-wear sampler `samples.csv`, one sample per 5 min; exists only from the start of rep 3's era)\n")
smp = []
with open(os.path.join(IN, "samples.csv")) as fh:
    for r in csv.DictReader(fh):
        if r["p_mhz"] != "" and r["p_util"] != "":
            smp.append(dict(t=int(r["epoch"]), pkg=float(r["pkg_c"]), mhz=float(r["p_mhz"]), util=float(r["p_util"]), thr_ms=float(r["thr_ms"]) if r["thr_ms"] else None))
P(f"- samples with a P-core clock: {len(smp)}, from {fmt_t(min(x['t'] for x in smp))} to {fmt_t(max(x['t'] for x in smp))} UTC; qC06 (rep 1) and qC14 (rep 2) cells end before the first one: {all(R[k]['end'] < min(x['t'] for x in smp) for k in R if k[1] in (1, 2))}")
busy_all = [x for x in smp if x["util"] >= 50]
hist = defaultdict(int)
for x in busy_all:
    hist[int(x["mhz"])] += 1
P(f"- busy samples (P-core util >= 50 %): {len(busy_all)}; clock values seen (MHz: count): " + ", ".join(f"{k}: {v}" for k, v in sorted(hist.items())))
P("")
P("| backend | kind | build s | busy samples | mean P MHz | share of busy samples below 2500 MHz | min MHz | mean pkg C | expected slowdown 2500/mean MHz | observed build / fastest build of this backend in rep 3 |")
P("|---|---|---|---|---|---|---|---|---|---|")
pts = []
for be in MULTI:
    fastest = min(R[(be, 3, kd)]["build"] for kd in ("main", "mp") if (be, 3, kd) in R)
    for kd in ("main", "mp"):
        x = R.get((be, 3, kd))
        if not x:
            continue
        ss = [q for q in busy_all if x["start"] <= q["t"] <= x["end"]]
        if not ss:
            continue
        mh = st.mean(q["mhz"] for q in ss)
        pts.append((x["build"], mh, be, kd))
        P(f"| {SHORT[be]} | {kd} | {f(x['build'],0)} | {len(ss)} | {f(mh,0)} | {f(100*sum(1 for q in ss if q['mhz']<2500)/len(ss),0)} % | {f(min(q['mhz'] for q in ss),0)} | {f(st.mean(q['pkg'] for q in ss),1)} | {f(2500/mh,2)} | {f(x['build']/fastest,2)} |")
rho, n = spearman([p_[0] for p_ in pts], [-p_[1] for p_ in pts])
P("")
P(f"Spearman rho between build_s and (minus) mean busy P-core clock over the rep-3 multi-threaded cells: {f(rho,2)} (n = {n}). Sampling is every 5 min, so a cell of 1000 s has about 3 busy samples: this is a coarse view.")
P("")

# ---------- 10. implied clock and cool-down rate ----------
P("## 10. What rep 1's slowness implies, and how fast the box cooled\n")
P("Implied mean P-core clock = 2500 MHz x (fastest build of the backend over all its main and mp cells) / (this build). This assumes build time is proportional to 1/clock and that the fastest cell ran at 2500 MHz; section 9 supports that for rep 3 (main cells all at 2500 MHz), and for ladybug the fastest cell was itself below 2500 MHz in 42 % of busy samples, so its numbers are upper bounds on the clock.\n")
P("| backend | rep 1 main | rep 1 mp | rep 2 main | rep 2 mp | rep 3 main | rep 3 mp |")
P("|---|---|---|---|---|---|---|")
for be in MULTI:
    fastest = min(R[(be, k, kd)]["build"] for k in (1, 2, 3) for kd in ("main", "mp") if (be, k, kd) in R)
    cellsx = []
    for k in (1, 2, 3):
        for kd in ("main", "mp"):
            x = R.get((be, k, kd))
            cellsx.append(f(2500 * fastest / x["build"], 0) if x else "-")
    P(f"| {SHORT[be]} | " + " | ".join(cellsx) + " |")
P("")
P("Cool-down rate seen by the pre-cell gate: (package C when the gate began waiting - 70 C) / wait s, in C per minute, for waits of at least 60 s. A slower fall for the same start temperature means worse heat removal (fan, dust, ambient). Median over cells per stage:\n")
P("| stage | cells with a wait >= 60 s | median begin C | median wait s | median C/min | min C/min | max C/min |")
P("|---|---|---|---|---|---|---|")
for k in (1, 2, 3):
    ks = [kk for kk in cells if kk[0] == STAGE[k] and cells[kk]["wait"] >= 60 and kk in gate_temp and (kk[2] == "main" or True)]
    rates = [(gate_temp[kk] - 70.0) / (cells[kk]["wait"] / 60.0) for kk in ks]
    P(f"| {STAGE[k]} | {len(ks)} | {f(st.median(gate_temp[kk] for kk in ks),0)} | {f(st.median(cells[kk]['wait'] for kk in ks),0)} | {f(st.median(rates),2)} | {f(min(rates),2)} | {f(max(rates),2)} |")
P("")
sel = lambda k: [kk for kk in cells if kk[0] == STAGE[k] and cells[kk]["wait"] >= 60 and kk in gate_temp and 86 <= gate_temp[kk] <= 91]
P("Same, only gates that began at 86 to 91 C (equal start temperature): " + "; ".join(
    f"{STAGE[k]}: n {len(sel(k))}, median wait {f(st.median(cells[kk]['wait'] for kk in sel(k)),0)} s, median {f(st.median((gate_temp[kk]-70.0)/(cells[kk]['wait']/60.0) for kk in sel(k)),2)} C/min" for k in (1, 2, 3) if sel(k)))
P("")

# ---------- 11. campaign-wide gate waits per day ----------
P("## 11. Pre-cell gate waits of ALL stages per UTC day (mini-wear `daily.jsonl`, written from the TEMP GATE lines of STATUS.txt)\n")
P("A wait is the time for the package to fall from the previous cell's end temperature to 70 C. Days of the dense large-tier stages: qC06 2026-10-28 and 29, qC14 2026-10-31 and 11-01, qC22 2026-11-02 and 11-03.\n")
P("| day | gate waits n | median s | p90 s | max s |")
P("|---|---|---|---|---|")
for line in open(os.path.join(IN, "daily.jsonl")):
    d = json.loads(line)
    w = d.get("waits") or []
    if w:
        P(f"| {d['day']} | {len(w)} | {f(st.median(w),0)} | {f(sorted(w)[int(0.9*(len(w)-1))],0)} | {max(w)} |")
P("")
print("\n".join(out))
