#!/usr/bin/env python3
"""cell.py UNIT ARM: ONE fresh process that OPENS AN EXISTING database (CELL_DB, a fresh copy of the template of the arm's wheel) with the JVM wheel unzipped in
CELL_TREE and runs 120 queries of the same SQL text (gen.SQL, only the parameter changes). study.py starts it, never by hand on a lane.

Timed (seconds): import_s = "import arcadedb"; open_s = open_database only (it starts the JVM); first_query_s = query 1 (cold); q02_s, q05_s, q10_s, q20_s = the 2nd, 5th, 10th and
20th query; q_med_s = median of queries 21 to 120 (the warmed reference); ready_s = from before the import to the first answer; close_s; total_s.
Memory (MiB, /proc/self/status and smaps_rollup of this process, read OUTSIDE every timed span) at four phases: import (before the JVM starts), open (right after open_database,
before any query), q20 (right after the 20th query), idle (after the 120th query and a 1 s pause): rss_*, rssanon_*, rssfile_*, pss_*. peak_rss_mib = VmHWM after the close.
cds_mapped = 1 when this process maps a class-data-sharing archive (a .jsa file in /proc/self/maps), cds_rss_mib / cds_pss_mib its resident and proportional size.
Prints "CHECK ok c1" only when the backend, the wheel version (distribution metadata of the tree), the JVM arguments and the archive state are the arm's and every answer is right.
"""
import json
import os
import re
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.abspath(os.environ["CELL_TREE"])
sys.path.insert(0, HERE)
sys.path.insert(0, TREE)
import gen as S  # noqa: E402

T = time.perf_counter
UNIT, ARM = sys.argv[1], sys.argv[2]
DBPATH = os.environ["CELL_DB"]
WANT_VERSION = os.environ["CELL_WANT_VERSION"]
WANT_CDS = os.environ["CELL_EXPECT_CDS"] == "1"
WANT_XSHARE_OFF = os.environ["CELL_XSHARE_OFF"] == "1"
MIB = 1048576.0


def res(name, value, unit):
    print(f"\nRESULT {name} {value:.9g} {unit}", flush=True)


def status():
    d = {}
    with open("/proc/self/status") as f:
        for line in f:
            k, _, v = line.partition(":")
            if k in ("VmRSS", "RssAnon", "RssFile", "VmHWM"):
                d[k] = int(v.split()[0]) / 1024.0
    return d


def pss():
    d = {}
    with open("/proc/self/smaps_rollup") as f:
        for line in f:
            k, _, v = line.partition(":")
            if k in ("Pss", "Pss_Anon", "Pss_File"):
                d[k] = int(v.split()[0]) / 1024.0
    return d


def snap(phase):
    s, p = status(), pss()
    for name, v in (("rss", s["VmRSS"]), ("rssanon", s["RssAnon"]), ("rssfile", s["RssFile"]), ("pss", p["Pss"]), ("pssanon", p["Pss_Anon"]), ("pssfile", p["Pss_File"])):
        mem[f"{name}_{phase}_mib"] = v


def cds_state():
    """(mapped, rss MiB, pss MiB) of the .jsa mappings of this process; smaps is read once, after the queries."""
    mapped, rss, p = False, 0.0, 0.0
    inside = False
    with open("/proc/self/smaps") as f:
        for line in f:
            if re.match(r"^[0-9a-f]+-[0-9a-f]+ ", line):
                inside = ".jsa" in line
                mapped = mapped or inside
            elif inside and line.startswith("Rss:"):
                rss += int(line.split()[1]) / 1024.0
            elif inside and line.startswith("Pss:"):
                p += int(line.split()[1]) / 1024.0
    return mapped, rss, p


mem = {}
ks = S.keys()
t0 = T()
import arcadedb as a  # noqa: E402
t_imp = T()
snap("import")
t_o = T()
db = a.open_database(DBPATH)
t_open = T()
snap("open")
ok = a.__backend__ == "jvm"
lat, good = [], True
for i, k in enumerate(ks):
    t = T()
    r = db.query("sql", S.SQL, k).to_list()
    d = T() - t
    lat.append(d)
    if i == 0:
        t_ready = T()
    good = good and len(r) == 1 and r[0]["v"] == 7 * k
    if i == 19:
        snap("q20")
ok = ok and good
time.sleep(1.0)
snap("idle")
cds_mapped, cds_rss, cds_pss = cds_state()
ok = ok and cds_mapped == WANT_CDS
ok = ok and int(db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]) == S.N
engine = str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"])
t = T()
db.close()
close_s = T() - t
t_end = T()
peak = status()["VmHWM"]
try:
    from importlib.metadata import version as dist_version
    dist = dist_version("arcadedb-jvm")
except Exception as e:  # noqa: BLE001
    dist = "unread " + type(e).__name__
import jpype  # noqa: E402
args = [str(x) for x in jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments()]
heap_mib = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / MIB
xshare = [x for x in args if x.startswith("-Xshare")]
ok = ok and dist == WANT_VERSION and (xshare == ["-Xshare:off"]) == WANT_XSHARE_OFF and (WANT_XSHARE_OFF or not xshare)
identity = {"backend": a.__backend__, "version": a.__version__, "dist_version": dist, "engine": engine, "from_tree": os.path.abspath(a.__file__).startswith(TREE + os.sep),
            "xshare_args": xshare, "arm": ARM}
ok = ok and identity["from_tree"]
print("\nINFO identity " + json.dumps(identity, sort_keys=True), flush=True)
print("\nINFO jvm_args " + json.dumps(args), flush=True)
res("heap_max_mib", heap_mib, "MiB")
res("cds_mapped", 1.0 if cds_mapped else 0.0, "bool")
res("cds_rss_mib", cds_rss, "MiB")
res("cds_pss_mib", cds_pss, "MiB")
res("import_s", t_imp - t0, "s")
res("open_s", t_open - t_o, "s")
for n in (1, 2, 5, 10, 20):
    res("first_query_s" if n == 1 else f"q{n:02d}_s" if n < 10 else f"q{n}_s", lat[n - 1], "s")
res("q_med_s", statistics.median(lat[20:]), "s")
res("ready_s", t_ready - t0, "s")
res("close_s", close_s, "s")
res("total_s", t_end - t0, "s")
for k, v in sorted(mem.items()):
    res(k, v, "MiB")
res("peak_rss_mib", peak, "MiB")
print(f"\nINFO unit={UNIT} arm={ARM} cds_mapped={int(cds_mapped)}", flush=True)
if ok:
    print(f"\nCHECK ok {UNIT}", flush=True)
sys.stdout.flush()
