"""Generates the research note and the issue body for the lost lean overlay of the served ArcadeDB arm. Every number is read from the copies."""
import glob, json, os, sys
R = "$BUILD_SCRATCH/l3d-landing-rehearsal-20261114/"
OUT = sys.argv[1]; ISSUE = sys.argv[2]
rows = {}
for f in sorted(glob.glob(R + "raw/mp_rows/*")):
    chain = os.path.basename(f).split("-mp_rows")[0]
    size = "small" if "mp_rows_small" in f else "deep10m"
    for l in open(f):
        r = json.loads(l)
        if r.get("backend") != "arcadedb_dense_server":
            continue
        rid = r["run_id"]
        kind = "lean" if "_clientlean_" in rid else "pgwire" if "_clientpgwire_" in rid else "headline"
        rep = rid.rsplit("_r", 1)[1]
        rows[(chain, size, rep, kind)] = (str(r["ts_utc"])[:16].replace("T", " "), r.get("build_s"))
surv = []
for d, chain, size in (("fa-jvm-deep", "fourarm-wt-jvm", "deep10m"), ("fa-jvm-small", "fourarm-wt-jvm", "small"), ("cu-jvm-small", "fourarm-catchup-wt-jvm", "small"),
                       ("fa-nat-small", "fourarm-wt-native", "small"), ("cu-nat-small", "fourarm-catchup-wt-native", "small")):
    for fp in sorted(glob.glob(R + f"ov/{d}/mp_arcsrv*_b*.json")):
        p0 = json.load(open(fp))[0]
        client = ("pgwire (psycopg)" if p0.get("arcadedb_client_wire") == "pgwire" else "vendor driver" if p0.get("arcadedb_http_client_role") == "headline" else "lean" if "lean_http" in str(p0.get("arcadedb_http_client")) else "?")
        surv.append((chain, size, os.path.basename(fp), client, str(p0.get("ts_utc"))[:16].replace("T", " ")))
t1 = ["| chain | size | rep | lean twin row (UTC) | headline row (UTC) | pgwire row (UTC) |", "|---|---|---|---|---|---|"]
for (chain, size, rep) in sorted({(c, s, r) for (c, s, r, k) in rows}):
    cell = lambda k: (rows.get((chain, size, rep, k)) or ("-",))[0]
    t1.append(f"| {chain} | {size} | {rep} | {cell('lean')} | {cell('headline')} | {cell('pgwire')} |")
t2 = ["| chain | size | overlay file that survived | client it names | pass-0 time (UTC) |", "|---|---|---|---|---|"]
for s in surv:
    t2.append("| " + " | ".join(s) + " |")
lean_n = sum(1 for s in surv if s[3] == "lean")
note = f"""# The lean overlay of the served ArcadeDB arm was overwritten (2026-11-14)

Found while rehearsing the l3d landing: the exporter refuses the dense table because `mp_arcsrv_b1..b3.json` at deep10m name the vendor driver, not the benchmark's own lean HTTP client ("REFUSING to print: 3 overlay file(s) were not measured through the benchmark's own HTTP client"). The question was whether the arm should simply be left out at one size (per-size arm lists) or run again.

## What happened (read from the pulled copies, by script: `gen_lean_note.py`)

Each overlay cell of a served ArcadeDB arm runs as two or three jobs (headline = vendor driver, the lean twin, and at the small tier the PostgreSQL-wire twin). All of them write `mp_arcsrv_b<rep>.json` in the same directory, so the LAST job to finish keeps the name (the comment in `export_web._refuse_other_client_overlays` assumes the lean twin runs last). In the four-arm pass the lean twin ran FIRST and the headline job after it, so the headline file replaced the lean one; at the small tier the PostgreSQL-wire twin ran last. The lean jobs did run and completed (their rows are in `mp_rows_*.jsonl`); only their pass lists, which the exporter reads, were overwritten.

{chr(10).join(t1)}

{chr(10).join(t2)}

Lean files that survived anywhere: {lean_n}.

## Decision

(a) A per-size arm list does not help: the arm fails the same rule at both sizes, so the files that exist are not valid by the rule every other arm is held to (the exporter sets the vendor-driver and wire rows aside everywhere else). Leaving the arm out at one size would hide that, and the lane cells of the arm (lean rows, three reps) are valid but are not what the dense table reads. (b) The lean twin has to be measured again, alone, in a directory of its own. It was our fault (a file-name collision in the harness), so by the owner's rule of 2026-11-14 it is rerun and the page says nothing about it.

## Proposal (nothing is queued or run)

Code first, in humemai/mmdbbench (one PR, tested): `runner.CLIENT_CHOICES` gets `lean` (`keep_clients` already filters on `http_client == clients`, and the lean twin's is `lean`), and the stage generator's `FOURARM_CLIENTS` switch gets a `lean)` case beside `pgwire)` (`CLIENTS_ARG="--clients lean"`, own rep-state file). Then, on the mini, in a NEW worktree of the four-arm harness commit with its own results directory (so no file name can collide with the live overlay), the existing l3d stages run twin-only, exactly as the PostgreSQL-wire catch-up ran:

```
FOURARM_CLIENTS=lean bash qV04.sh    # JVM chain, l3d small, pass 1   (qV12, qV20: passes 2 and 3)
FOURARM_CLIENTS=lean bash qV06.sh    # JVM chain, l3d deep10m, pass 1 (qV14, qV22: passes 2 and 3)
# native chain: the l3d small stages of its own chain; the native served deep10m cell has no clean rep (out of memory at CREATE INDEX), so there is nothing to rerun there
```

The stage ids are the ones `grep -l dense_multipass_driver ~/stages-2611c/fourarm/work/run/jvm/*.sh` lists on the mini (qV04, qV06, qV12, qV14, qV20, qV22); the native ids come from the same grep in `.../native/`. Time: the headline job of one deep10m rep took about an hour (table above, gap between the lean and headline rows), small reps take minutes; the lean-only rerun is that, three times for deep10m and three times per chain for small, with the usual temperature gate and the rep-1-first rule. Landing: `land_stage --overlay-merge lean:<pin>:<worktree results dir> --overlay-merge ...` (humemai/mmdbbench#61), where a lean file replaces a vendor-driver or wire file of the same name and the manifest says so.

## Until then

The landing prints the dense table without the served ArcadeDB arm: `--mp-arms` names the arms that have valid files and `--overlay-exclude arcsrv` leaves its files out of the merged directory (the exporter scans every file of the directory). The embedded arms, both wheels, and every comparator are unaffected.
"""
open(OUT, "w").write(note)
open(ISSUE, "w").write(f"""In the n=3 four-arm pass the overlay files of the served ArcadeDB arm (`mp_arcsrv_b<rep>.json`) were overwritten by a different client's job, so no lean overlay file survives at either size and the exporter refuses to print the dense table ("REFUSING to print: 3 overlay file(s) were not measured through the benchmark's own HTTP client").

The headline job (vendor driver), the lean twin and, at the small tier, the PostgreSQL-wire twin all write the same file name in one directory, and the last one to finish keeps it. `export_web._refuse_other_client_overlays` says the lean twin is expected to run last. In this pass it ran first at deep10m, so the headline file replaced it, and at the small tier the wire twin ran last. The lean jobs ran and completed (their rows are in `mp_rows_*.jsonl`); the pass lists the exporter reads are gone. Surviving overlay files that name the lean client: {lean_n}.

I read this from copies of the mini's files; the times of the three jobs per rep, and the client each surviving file names, are in the research note `research/l3d-served-overlay-lean-rerun-20261114/README.md` of the bench notes. A per-size arm list would not help, because the arm fails the same rule at both sizes.

The fix I propose is a rerun of the lean twin alone in its own worktree (a `--clients lean` choice in the runner and a `lean)` case in the stage generator, as the PostgreSQL-wire catch-up did) and, so that this cannot happen again, the file name or directory of a twin job must carry its client. The landing side is already in #61: a lean file replaces a vendor-driver or wire file of the same name, anything else refuses.
""")
print("note and issue body written;", len(rows), "job rows;", len(surv), "surviving overlay files;", lean_n, "lean")
