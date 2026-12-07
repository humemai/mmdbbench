#!/usr/bin/env python3
"""summarize.py MODE ...: evaluate the pre-registered rules of README.md (section 4) on the raw files of export-compression-pr11540-20261112 (2026-11-12).

  summarize.py rules                          print the case tables (README section 5)
  summarize.py smoke RAW                      the smoke: every raw file of the small cells (N = 2,000, one timed run), the probe, the stream differential and the edge smoke are
                                              present and complete and the controls hold; the verdict is printed, NOT used (exit 0 unless the HARNESS is broken)
  summarize.py run RAW --write RESULTS.md     the four cells, probes and stream differentials; X is PENDING when the edge line has not run
  summarize.py final RAW --write RESULTS.md   as run, the edge cell is required
  summarize.py selftest                       the verdict logic on synthetic rows (all-pass, then one injected fault per group)

Run as `uv run --no-project --python 3.12 python -I summarize.py ...` (stdlib only). Every number in RESULTS.md is computed here from the raw files; nothing is typed.
Exit: 0 when the evaluation is decided (even FAIL), 2 when it is HARNESS-FAIL, 3 on usage errors.
"""
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EARLIER_DEFAULT = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-compression-java-20261112/results"
CELL_ARMS = ["B", "H0", "HA", "H4", "H1", "H41", "HN"]
HEAD_ARMS = CELL_ARMS[1:]
ARM_DESC = {
    "B": "base, stock", "H0": "head, threads 0, level 6 (old path)", "HA": "head, default (automatic threads, level 6)", "H4": "head, threads 4, level 6",
    "H1": "head, level 1, threads 0", "H41": "head, level 1, threads 4", "HN": "head, level 0",
}
PROJ_MAP = {"H4": "par4-level6", "H1": "gzip-level1", "H41": "par4-level1", "HN": "none"}
PROJ_POINTS = 5.0
SIZE_RATIO_MAX = 1.01
H0_SIZE_SLACK = 4096
STREAM_MIN_FILES = 150
EDGE_COMBOS = [("edge-l1-t4-over", 1, 4, 4296028217), ("edge-l6-t4-over", 6, 4, 4296028217), ("edge-l1-t1-over", 1, 1, 4296028217), ("edge-l1-t4-exact", 1, 4, 4294967296)]
GROUPS = ["V", "I", "T", "R", "G", "X"]

# ---- the probe: id -> (group, expectation, substrings the error must carry (any case), gzip-valid expected with jsonl header, text)
#      expectation: ctl (ok on both engines), ok, refuse, info
PROBE_RULES = {
    "P00": ("ctl", [], "control: a plain export, no WITH clause"),
    "P00b": ("ctl", [], "control: WITH overwrite = true (exists in both engines)"),
    "P01": ("ok", [], "compressionLevel = 1"), "P02": ("ok", [], "compressionLevel = 0"), "P03": ("ok", [], "compressionLevel = 9"),
    "P04": ("ok", [], "compressionThreads = 0"), "P05": ("ok", [], "compressionThreads = 1"), "P06": ("ok", [], "compressionThreads = 4"),
    "P07": ("ok", [], "compressionThreads = -1"), "P08": ("ok", [], "compressionThreads = 256"), "P09": ("ok", [], "compressionLevel = 1, compressionThreads = 2"),
    "P11": ("refuse", ["did you mean", "compressionLevel"], "compresionLevel = 1 (misspelled name)"),
    "P12": ("refuse", ["did you mean", "compressionThreads"], "compresionThreads = 2 (misspelled name)"),
    "P13": ("refuse", ["compressionLevel"], "compressionLevel = 10"), "P14": ("refuse", ["compressionLevel"], "compressionLevel = -1"),
    "P15": ("refuse", ["compressionLevel"], "compressionLevel = 'abc'"), "P16": ("refuse", ["compressionThreads"], "compressionThreads = 257"),
    "P17": ("refuse", ["compressionThreads"], "compressionThreads = -2"), "P18": ("refuse", ["compressionLevel"], "compressionLevel = 'true'"),
    "P19": ("refuse", ["compressionLevel"], "compressionLevel = true"), "P20": ("refuse", ["compressionLevel"], "compressionLevel = '' (empty value)"),
    "P21": ("refuse", ["compressionThreads"], "compressionThreads = '' (empty value)"), "P22": ("refuse", ["compressionThreads"], "compressionThreads = 'abc'"),
    "P23": ("refuse", ["compressionLevel"], "compressionLevel = 1.5"),
    "P24": ("info", [], "compressionLevel = '6' (a string with a number)"), "P25": ("info", [], "compressionLevel = ' 6 ' (blanks)"),
    "P26": ("info", [], "COMPRESSIONLEVEL = 1 (name in capitals)"), "P27": ("info", [], "compressionLevel = 6.0"),
    "P28": ("ok", [], "format = 'graphml', compressionLevel = 1, compressionThreads = 4"), "P29": ("ok", [], "format = 'graphson', compressionLevel = 0, compressionThreads = 0"),
    "A01": ("refuse", ["compressionLevel"], "API setCompressionLevel(10)"), "A02": ("refuse", ["compressionLevel"], "API setCompressionLevel(-1)"),
    "A03": ("refuse", ["compressionThreads"], "API setCompressionThreads(257)"), "A04": ("refuse", ["compressionThreads"], "API setCompressionThreads(-2)"),
    "A05": ("ok", [], "API setCompressionLevel(1).setCompressionThreads(2)"), "A06": ("ok", [], "settings map {compressionLevel=9, compressionThreads=0, verboseLevel=1}"),
    "A07": ("refuse", ["did you mean", "compressionLevel"], "settings map {compresionLevel=1}"), "A08": ("refuse", ["compressionLevel"], "settings map {compressionLevel=abc}"),
    "C00": ("ctl", [], "command line control: -d <db> -f <file> -format jsonl -o"),
    "C01": ("ok", [], "command line -compressionLevel 1 -compressionThreads 2"), "C02": ("refuse", ["compressionLevel"], "command line -compressionLevel 10"),
    "C03": ("refuse", ["compressionThreads"], "command line -compressionThreads 257"), "C04": ("refuse", ["compressionLevel"], "command line -compressionLevel -o (a name is not a value)"),
    "C05": ("refuse", ["did you mean", "compressionLevel"], "command line -compresionLevel 1 (misspelled)"),
}
NON_JSONL = {"P28", "P29"}
# on the BASE: the head-only settings do not exist (control that the probe sees refusals): id -> substring of the error
BASE_REFUSES = {"P01": "unknown", "A06": "unknown"}
BASE_OK = ["P00", "P00b"]

STREAM_KINDS_OK = ("stream", "flush", "edge")


def jl(path):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return [json.loads(x) for x in f if x.strip()]


def pins(here=HERE):
    t = open(os.path.join(here, "common.sh")).read()
    g = lambda k: re.search(r"^%s=(\w+)" % k, t, re.M).group(1)
    return {"head10": g("HEAD10"), "base10": g("BASE10"), "head_full": g("HEAD_FULL"), "base_full": g("BASE_FULL")}


def fmt_s(x):
    return "%.2f" % x


def fmt_p(x):
    return "%.1f" % x


def fmt_r(x):
    return "%.3f" % x


def med(xs):
    return statistics.median(xs)


class Ev:
    """Collects checks, harness problems, tables."""

    def __init__(self, label):
        self.label = label
        self.checks = []     # (group, scope, name, ok, detail)
        self.harness = []    # strings
        self.info = []       # strings (not gated)
        self.cells = {}      # (n, jdk) -> dict
        self.proj = []       # rows
        self.notes = []

    def chk(self, group, scope, name, ok, detail=""):
        self.checks.append((group, scope, name, bool(ok), detail))

    def hf(self, msg):
        self.harness.append(msg)


# ---------------------------------------------------------------- one cell

def eval_cell(ev, raw, n, jdk, pn, earlier, reps):
    scope = "JDK %s, N=%s" % (jdk, format(n, ","))
    base = jl(os.path.join(raw, "cell-n%d-jdk%s-base.jsonl" % (n, jdk)))
    head = jl(os.path.join(raw, "cell-n%d-jdk%s-head.jsonl" % (n, jdk)))
    vrows = jl(os.path.join(raw, "cell-n%d-jdk%s.verify.jsonl" % (n, jdk)))
    if base is None or head is None or vrows is None:
        ev.hf("%s: raw file missing (base %s, head %s, verify %s)" % (scope, base is not None, head is not None, vrows is not None))
        return
    ver = {r["id"]: r for r in vrows}
    cell = {"scope": scope, "arms": {}, "n": n, "jdk": jdk}
    ev.cells[(n, jdk)] = cell
    for who, rows, want in (("base", base, pn["base_full"]), ("head", head, pn["head_full"])):
        if not rows or rows[-1].get("phase") != "done":
            ev.hf("%s: the %s JVM has no done row" % (scope, who))
        env = [r for r in rows if r.get("phase") == "env"]
        if not env:
            ev.hf("%s: the %s JVM has no env row" % (scope, who))
            continue
        if want not in env[0].get("engine_build", ""):
            ev.hf("%s: the %s JVM ran engine build %s, not %s" % (scope, who, env[0].get("engine_build"), want))
        if not env[0].get("java_version", "").startswith(jdk + "."):
            ev.hf("%s: the %s JVM ran java %s" % (scope, who, env[0].get("java_version")))
        cell["cpus"] = env[0].get("cpus")
        if who == "head":
            cell["auto_formula"] = env[0].get("auto_threads_formula")
            cell["java_version"] = env[0].get("java_version")
        gen = [r for r in rows if r.get("phase") == "gen"]
        if not gen:
            ev.hf("%s: the %s JVM has no gen row" % (scope, who))
        else:
            want_sum = earlier_sum(earlier, n, jdk)
            if want_sum is None:
                ev.hf("%s: the earlier study has no gen row for this cell" % scope)
            elif gen[0]["sum_p_long"] != want_sum:
                ev.hf("%s: the database of the %s JVM has sum(p_long) %s, the earlier study's %s" % (scope, who, gen[0]["sum_p_long"], want_sum))
    # timings
    exp_rows = {}
    for who, rows in (("base", base), ("head", head)):
        for r in rows:
            if r.get("phase") == "export":
                exp_rows.setdefault(r["arm"], []).append(r)
    ver_java = {}
    imports = {}
    for rows in (base, head):
        for r in rows:
            if r.get("phase") == "verify":
                ver_java[r["arm"]] = r
            if r.get("phase") == "import":
                imports[r["arm"]] = r
    for arm in CELL_ARMS:
        rs = exp_rows.get(arm, [])
        timed = [r["wall_s"] for r in rs if not r["warmup"]]
        if len(timed) != reps:
            ev.hf("%s: arm %s has %d timed runs, not %d" % (scope, arm, len(timed), reps))
            continue
        warm = [r for r in rs if r["warmup"]]
        cell["arms"][arm] = {"median": med(timed), "min": min(timed), "max": max(timed), "timed": timed, "bytes": rs[-1]["bytes"] if rs else None,
                             "peak": warm[0]["peak_gzip_threads"] if warm else None}
    if set(cell["arms"]) != set(CELL_ARMS):
        return
    A = cell["arms"]
    vid = lambda a: ("base-" if a == "B" else "head-") + a
    for a in CELL_ARMS:
        if vid(a) not in ver or a not in ver_java:
            ev.hf("%s: no verification row for arm %s" % (scope, a))
            return
    Bv = ver[vid("B")]
    ref = Bv["sys"]["records_sha256"]
    # the control of the readers: the three readings of B's file agree and are valid
    if not (Bv["gzip_t_rc"] == 0 and Bv["py"]["records_sha256"] == ref and ver_java["B"]["java_records_sha256"] == ref and not Bv["py"]["error"]):
        ev.hf("%s: the readers disagree on the base's own file (gzip -t %s, python %s, java %s, system %s)" % (scope, Bv["gzip_t_rc"], Bv["py"]["records_sha256"][:10], ver_java["B"]["java_records_sha256"][:10], ref[:10]))
    if not ver_java["B"]["recompress_equals_file"]:
        ev.hf("%s: control of rule I failed: the base's file is not what new GZIPOutputStream writes for its own bytes" % scope)
    for a in CELL_ARMS:
        v = ver[vid(a)]
        j = ver_java[a]
        sc = v["scan"]
        imp = imports.get(a)
        if imp and "same_file_as" in imp:
            imp = imports.get(imp["same_file_as"], imp)
        cell["arms"][a]["verify"] = {"records_ok": v["sys"]["records_sha256"] == ref}
        ev.chk("V", scope, "%s gzip -t" % a, v["gzip_t_rc"] == 0, v["gzip_t_err"])
        ev.chk("V", scope, "%s records sha, system gzip, equals the base's" % a, v["sys"]["records_sha256"] == ref and v["gzip_dc_rc"] == 0)
        ev.chk("V", scope, "%s records sha, Java, equals the base's" % a, j["java_records_sha256"] == ref)
        ev.chk("V", scope, "%s records sha, Python gzip, equals the base's" % a, v["py"]["records_sha256"] == ref and not v["py"]["error"], v["py"]["error"])
        ev.chk("V", scope, "%s one member, trailer CRC and size match" % a, sc["valid"] and sc["members"] == 1 and sc["trailing"] == 0 and sc["flg"] == 0, sc["error"])
        ev.chk("V", scope, "%s header equals the base's" % a, sc["header_hex"] == Bv["scan"]["header_hex"], sc["header_hex"])
        ev.chk("V", scope, "%s the engine's importer reads it back (counts and sum)" % a, bool(imp and imp.get("ok")), (imp or {}).get("error", "no import row"))
        if j.get("schema_line_sha256") != ver_java["B"].get("schema_line_sha256"):
            ev.info.append("%s: the schema line of %s differs from the base's (information)" % (scope, a))
    for a, ref_arm in (("HA", "H0"), ("H4", "H0"), ("H41", "H1")):
        r = A[a]["bytes"] / A[ref_arm]["bytes"]
        A[a]["ratio_single"] = r
        ev.chk("V", scope, "%s file size at most %.2f of %s" % (a, SIZE_RATIO_MAX, ref_arm), r <= SIZE_RATIO_MAX, fmt_r(r))
    for a in HEAD_ARMS:
        A[a]["ratio_B"] = A[a]["bytes"] / A["B"]["bytes"]
        A[a]["ratio_H0"] = A[a]["bytes"] / A["H0"]["bytes"]
    A["B"]["ratio_B"] = 1.0
    if ver[vid("HA")]["file_sha256"] != ver[vid("H4")]["file_sha256"]:
        ev.info.append("%s: HA and H4 files differ (information: the chunking should not depend on the thread count)" % scope)
        cell["ha_equals_h4"] = False
    else:
        cell["ha_equals_h4"] = True
    # I
    ev.chk("I", scope, "H0 file equals new GZIPOutputStream over its own bytes", ver_java["H0"]["recompress_equals_file"])
    ev.chk("I", scope, "H0 header equals the base's", ver["head-H0"]["scan"]["header_hex"] == Bv["scan"]["header_hex"])
    ev.chk("I", scope, "H0 records sha equals the base's", ver["head-H0"]["sys"]["records_sha256"] == ref)
    ev.chk("I", scope, "H0 file size within %d bytes of the base's" % H0_SIZE_SLACK, abs(A["H0"]["bytes"] - A["B"]["bytes"]) <= H0_SIZE_SLACK, str(A["H0"]["bytes"] - A["B"]["bytes"]))
    # T
    Bm, Bmin, Brng = A["B"]["median"], A["B"]["min"], A["B"]["max"] - A["B"]["min"]
    for a in ("HA", "H4"):
        ev.chk("T", scope, "%s median below the base's and its slowest run below the base's fastest" % a, A[a]["median"] < Bm and A[a]["max"] < Bmin, "%s vs %s" % (fmt_s(A[a]["median"]), fmt_s(Bm)))
    allow = max(0.05 * Bm, Brng, A["H0"]["max"] - A["H0"]["min"])
    ev.chk("T", scope, "H0 median not above the base's by more than the allowance", A["H0"]["median"] - Bm <= allow, "%s vs %s, allowance %s" % (fmt_s(A["H0"]["median"]), fmt_s(Bm), fmt_s(allow)))
    for a in HEAD_ARMS:
        A[a]["saving"] = 100.0 * (1.0 - A[a]["median"] / Bm)
    # R-auto: the thread counts the sampler saw
    formula = cell.get("auto_formula")
    want = {"HA": formula, "H4": 4, "H41": 4, "H0": 0, "H1": 0}
    for a, w in want.items():
        ev.chk("R", scope, "%s gzip worker threads seen on the warm-up run equal %s" % (a, w), A[a]["peak"] == w, "seen %s" % A[a]["peak"])
    if formula is not None and cell.get("cpus") is not None:
        ev.chk("R", scope, "automatic = max(1, min(cpus/2, 8)) with %s cpus" % cell["cpus"], formula == max(1, min(cell["cpus"] // 2, 8)))
    # P
    for a, pv in PROJ_MAP.items():
        pr = projection(earlier, n, jdk, pv)
        if pr is None:
            ev.hf("%s: no projection input for %s" % (scope, a))
            continue
        d = A[a]["saving"] - pr
        ev.proj.append({"scope": scope, "n": n, "jdk": jdk, "arm": a, "measured": A[a]["saving"], "projected": pr, "diff": d, "confirmed": abs(d) <= PROJ_POINTS})


def earlier_rows(earlier, n, jdk):
    return jl(os.path.join(earlier, "n%d-jdk%s.jsonl" % (n, jdk)))


def earlier_sum(earlier, n, jdk):
    rows = earlier_rows(earlier, n, jdk)
    if not rows:
        return None
    for r in rows:
        if r.get("phase") == "gen":
            return r["sum_p_long"]
    return None


def projection(earlier, n, jdk, variant):
    rows = earlier_rows(earlier, n, jdk)
    if not rows:
        return None
    stock = [r["wall_s"] for r in rows if r.get("phase") == "export" and r.get("variant") == "stock" and not r.get("warmup")]
    comp = lambda v: [r["wall_s"] for r in rows if r.get("phase") == "compress" and r.get("variant") == v and not r.get("warmup")]
    if not stock or not comp("gzip-default") or not comp(variant):
        return None
    s = med(stock)
    proj_wall = s - med(comp("gzip-default")) + med(comp(variant))
    return 100.0 * (1.0 - proj_wall / s)


# ---------------------------------------------------------------- probe

def eval_probe(ev, raw, jdk, base_expected=True):
    scope = "JDK %s" % jdk
    rows = {}
    ver = {}
    for who in ("base", "head"):
        r = jl(os.path.join(raw, "probe-jdk%s-%s.jsonl" % (jdk, who)))
        if r is None or not r or r[-1].get("phase") != "done":
            ev.hf("%s: the %s probe output is missing or has no done row" % (scope, who))
            rows[who] = {}
            continue
        rows[who] = {x["id"]: x for x in r if x.get("phase") == "case"}
    v = jl(os.path.join(raw, "probe-jdk%s.verify.jsonl" % jdk))
    if v is None:
        ev.hf("%s: probe verification file missing" % scope)
        v = []
    ver = {x["id"]: x for x in v}
    if not rows["head"] or not rows["base"]:
        return
    # controls on the base and on the head
    for who in ("base", "head"):
        for cid in BASE_OK:
            c = rows[who].get(cid)
            if not c or c["result"] != "ok":
                ev.hf("%s: probe control %s did not export on the %s: %s" % (scope, cid, who, (c or {}).get("error")))
    for cid, sub in BASE_REFUSES.items():
        c = rows["base"].get(cid)
        if not c or c["result"] != "refused" or sub not in c["error"].lower():
            ev.hf("%s: probe control %s should be refused as unknown on the base: %s" % (scope, cid, (c or {}).get("error", "no row")))
    cli_ok = all(rows[w].get("C00", {}).get("result") == "ok" for w in ("base", "head"))
    ctl_sha = rows["head"].get("P00", {}).get("records_sha256")
    ctl_cli = rows["head"].get("C00", {}).get("records_sha256")
    for cid, (exp, subs, text) in PROBE_RULES.items():
        c = rows["head"].get(cid)
        if c is None:
            ev.hf("%s: no probe row for %s on the head" % (scope, cid))
            continue
        if cid.startswith("C") and cid != "C00" and not cli_ok:
            ev.notes.append("%s: command-line case %s not exercised (the control C00 did not export on both engines)" % (scope, cid))
            continue
        if exp == "info":
            ev.info.append("%s: %s (%s) -> %s%s" % (scope, cid, text, c["result"], (": " + c["error"][:100]) if c["error"] else ""))
            continue
        if exp == "ctl":
            continue
        if exp == "ok":
            vv = ver.get("probe-head-" + cid)
            ok = c["result"] == "ok" and len(c["dir"]) == 1 and c["dir"][0].startswith("p-%s.jsonl.tgz:" % cid) and c.get("gz_ok") is True
            if cid not in NON_JSONL:
                ok = ok and c.get("header_ok") is True and c.get("records_sha256") == (ctl_cli if cid.startswith("C") else ctl_sha)
            ok = ok and vv is not None and vv["gzip_t_rc"] == 0 and vv["scan"]["valid"] and vv["scan"]["members"] == 1
            ev.chk("R", scope, "%s accepted: %s, one valid gzip member%s" % (cid, text, "" if cid in NON_JSONL else ", the control's records"), ok, c.get("error", "") or str(c.get("dir")))
        elif exp == "refuse":
            err = c["error"].lower()
            ok = c["result"] == "refused" and c["dir"] == [] and all(s.lower() in err for s in subs)
            ev.chk("R", scope, "%s refused%s, nothing left in the directory: %s" % (cid, " (message has: %s)" % ", ".join(subs) if subs else "", text), ok, c["error"][:160] + " dir=" + str(c["dir"]))


# ---------------------------------------------------------------- stream differential

def le_hex(h8):
    """The trailer hex (16 chars): crc32 hex of the stored little-endian value, and the size."""
    b = bytes.fromhex(h8)
    return "%08x" % int.from_bytes(b[:4], "little"), int.from_bytes(b[4:], "little")


def check_stream_file(v, java, expect_ok):
    """Returns (ok, why) for one verified file against its expectation (known by construction)."""
    sc, py = v["scan"], v["py"]
    if expect_ok:
        th = sc.get("trailer_hex") or v.get("trailer_hex") or ""
        tcrc, tsize = le_hex(th) if len(th) == 16 else ("", -1)
        explen = int(v["exp_len"])
        # the expected sha256 is the one the generator side computed and wrote to the Java row; the manifest's exp_sha is the digest of an empty input for every non-empty
        # input of StreamDiff (Fed.shaHex() is read a second time after MessageDigest.digest() reset it): README, corrections of 2026-11-12. n-base has no such row: manifest.
        exp_sha = (java or {}).get("exp_sha256") or v["exp_sha"]
        problems = []
        if v["gzip_t_rc"] != 0:
            problems.append("gzip -t")
        if (v["sys"]["len"], v["sys"]["crc32"], v["sys"]["sha256"]) != (explen, v["exp_crc"], exp_sha):
            problems.append("system gzip content")
        if (py["len"], py["crc32"], py["sha256"]) != (explen, v["exp_crc"], exp_sha) or py["error"]:
            problems.append("python gzip content")
        if java is None or (java.get("java_len") != explen or java.get("java_crc") != v["exp_crc"] or java.get("java_sha256") != exp_sha or java.get("java_error")):
            problems.append("java content")
        if not (sc["valid"] and sc["members"] == 1 and sc["trailing"] == 0):
            problems.append("member scan")
        if tcrc != v["exp_crc"] or tsize != explen & 0xFFFFFFFF:
            problems.append("trailer (crc %s size %s, expected %s and %s)" % (tcrc, tsize, v["exp_crc"], explen & 0xFFFFFFFF))
        return (not problems), ", ".join(problems)
    seen = []
    if v["gzip_t_rc"] != 0:
        seen.append("gzip -t")
    if v["gzip_dc_rc"] != 0:
        seen.append("gzip -dc")
    if py["error"]:
        seen.append("python")
    if not sc["valid"]:
        seen.append("scan")
    if java is not None and java.get("java_error"):
        seen.append("java")
    return seen, ""


def eval_stream(ev, raw, jdk):
    scope = "JDK %s" % jdk
    rows = jl(os.path.join(raw, "stream-jdk%s.jsonl" % jdk))
    vrows = jl(os.path.join(raw, "stream-jdk%s.verify.jsonl" % jdk))
    if rows is None or vrows is None or not rows or rows[-1].get("phase") != "done":
        ev.hf("%s: the stream differential output is missing or incomplete" % scope)
        return
    ver = {x["id"]: x for x in vrows}
    java = {}
    for r in rows:
        if r.get("phase") in ("stream", "flush_progress", "fail_case", "neg_control", "neg_base") and "id" in r:
            java[r["id"]] = r
        if r.get("phase") == "stream" and "write_error" in r:
            ev.chk("G", scope, "%s wrote without error" % r["id"], False, r["write_error"])
    if len(ver) < STREAM_MIN_FILES:
        ev.hf("%s: only %d files were verified (at least %d expected)" % (scope, len(ver), STREAM_MIN_FILES))
    n_ok = n_all = 0
    fails = []
    for rid, v in sorted(ver.items()):
        if v.get("missing"):
            ev.hf("%s: file of %s missing" % (scope, rid))
            continue
        kind = v["kind"]
        if v["expect"] == "ok":
            ok, why = check_stream_file(v, java.get(rid), True)
            n_all += 1
            n_ok += ok
            if not ok:
                fails.append("%s: %s" % (rid, why))
        elif kind == "neg":
            seen, _ = check_stream_file(v, java.get(rid), False)
            for rd in ("gzip -t", "gzip -dc", "python", "scan", "java"):
                if rd not in seen:
                    ev.hf("%s: the reader '%s' did not detect the negative control %s" % (scope, rd, rid))
        else:   # kind fail: the PR's claim, no valid trailer
            seen, _ = check_stream_file(v, java.get(rid), False)
            missing = [rd for rd in ("gzip -t", "gzip -dc", "python", "scan", "java") if rd not in seen]
            n_all += 1
            ok = not missing
            n_ok += ok
            if not ok:
                fails.append("%s: a reader accepted the file after the failure (%s)" % (rid, ", ".join(missing)))
    ev.chk("G", scope, "every written file passes all readers with the expected content, one member and the right trailer (%d files)" % n_all, n_ok == n_all and n_all > 0, "; ".join(fails[:6]))
    if fails:
        ev.notes.append("%s stream failures: %s" % (scope, "; ".join(fails[:12])))
    incomp = [v for v in ver.values() if v.get("kind") == "incomp" and not v.get("missing")]
    ev.chk("G", scope, "inputs that expand (random bytes far past the chunks in flight, levels 0, 1, 9) read back and are larger than the input (%d files)" % len(incomp),
           bool(incomp) and all(v["bytes"] > int(v["exp_len"]) for v in incomp))
    ref0 = [r for r in rows if r.get("phase") == "ref0"]
    ev.chk("G", scope, "open(out, level, 0) equals GZIPOutputStream byte for byte (%d inputs)" % len(ref0), bool(ref0) and all(r["equal"] for r in ref0))
    fp = [r for r in rows if r.get("phase") == "flush_progress"]
    if not fp:
        ev.hf("%s: no flush_progress rows" % scope)
    for r in fp:
        if not r["precondition_header_only"]:
            ev.hf("%s: flush progress %s: the underlying stream held more than the header before flush()" % (scope, r["id"]))
        ev.chk("G", scope, "flush() writes completed chunks (%s: %s bytes before, %s after, %s ms)" % (r["id"], r["bytes_before_flush"], r["bytes_after_flush"], r["waited_ms"]), r["progress"])
    fc = [r for r in rows if r.get("phase") == "fail_case"]
    if not fc:
        ev.hf("%s: no fail_case rows" % scope)
    for r in fc:
        ev.chk("G", scope, "%s: the failing call threw, later write() and flush() throw" % r["id"], r["first_call_threw"] and r["write_after_threw"] and r["flush_after_threw"], r.get("first_error", ""))
        if r.get("close_threw"):
            ev.info.append("%s: close() after the injected failure threw (%s)" % (scope, r["id"]))
    diff = [r["id"] for r in rows if r.get("phase") == "stream" and r.get("same_bytes_as_first_thread_count") is False]
    if diff:
        ev.info.append("%s: files of different thread counts differ at the same input, chunk, level and schedule: %d of them" % (scope, len(diff)))
    ev.cells.setdefault(("stream", jdk), {})["thread_independent"] = not diff
    ev.cells[("stream", jdk)]["files"] = n_all


# ---------------------------------------------------------------- edge

def eval_edge(ev, raw, jdk, require, smoke=False):
    scope = "JDK %s, stream above 4 GiB" % jdk
    rows = jl(os.path.join(raw, "edge-jdk%s.jsonl" % jdk))
    vrows = jl(os.path.join(raw, "edge-jdk%s.verify.jsonl" % jdk))
    if rows is None or vrows is None:
        if require:
            ev.hf("%s: raw files missing" % scope)
        return False
    ver = {x["id"]: x for x in vrows}
    java = {r["id"]: r for r in rows if r.get("phase") == "edge"}
    want = [("edge-smoke", 1, 4, 0)] if smoke else EDGE_COMBOS
    complete = True
    for eid, level, threads, total in want:
        v, j = ver.get(eid), java.get(eid)
        if v is None or j is None:
            complete = False
            if require:
                ev.hf("%s: stream %s is missing" % (scope, eid))
            continue
        ok, why = check_stream_file(v, j, True)
        ev.chk("X", scope, "%s (level %d, threads %d, %s bytes): all readers, one member, trailer size = length mod 2^32 (%s)" % (eid, level, threads, format(int(j["exp_len"]), ","), j["exp_isize"]), ok, why)
        if not smoke:
            ev.chk("X", scope, "%s is above 4 GiB or exactly 4 GiB" % eid, j["total"] == total and j["exp_len"] == total and j["total"] >= (1 << 32))
    return complete


# ---------------------------------------------------------------- the whole evaluation

def evaluate(raw, mode, earlier=EARLIER_DEFAULT, here=HERE):
    pn = pins(here)
    ev = Ev(mode)
    if mode == "smoke":
        cells, reps, jdks = [2000], 1, ["25", "21"]
    else:
        cells, reps, jdks = [20000, 100000], 3, ["25", "21"]
    ev.pins = pn
    ev.reps = reps
    for jdk in jdks:
        for n in cells:
            eval_cell(ev, raw, n, jdk, pn, earlier, reps)
        eval_probe(ev, raw, jdk)
        eval_stream(ev, raw, jdk)
    edge_complete = True
    for jdk in jdks:
        c = eval_edge(ev, raw, jdk, require=(mode == "final"), smoke=(mode == "smoke"))
        edge_complete = edge_complete and c
    ev.edge_complete = edge_complete
    ev.verdict = verdict(ev, mode)
    return ev


def group_state(ev, g):
    cs = [c for c in ev.checks if c[0] == g]
    if g == "X" and not ev.edge_complete:
        return "PENDING"
    if not cs:
        return "FAIL"
    return "PASS" if all(c[3] for c in cs) else "FAIL"


def verdict(ev, mode):
    if ev.harness:
        return "HARNESS-FAIL"
    return "-".join("%s-%s" % (g, group_state(ev, g)) for g in GROUPS)


# ---------------------------------------------------------------- RESULTS.md

def projection_table(ev):
    lines = ["| arm | cell | measured saving % | projected saving % (J5) | difference, points | within " + fmt_p(PROJ_POINTS) + " |", "|---|---|---|---|---|---|"]
    for p in ev.proj:
        lines.append("| %s | %s | %s | %s | %s | %s |" % (p["arm"], p["scope"], fmt_p(p["measured"]), fmt_p(p["projected"]), "%+.1f" % p["diff"], "yes" if p["confirmed"] else "NO"))
    return "\n".join(lines)


def proj_summary(ev):
    out = {}
    for a in PROJ_MAP:
        ps = [p for p in ev.proj if p["arm"] == a]
        k = sum(p["confirmed"] for p in ps)
        out[a] = ("confirmed" if k == len(ps) and ps else "not confirmed" if k == 0 else "mixed", k, len(ps))
    return out


def cell_table(ev, n, jdk):
    c = ev.cells.get((n, jdk))
    if not c or "arms" not in c or set(c["arms"]) != set(CELL_ARMS) or "saving" not in c["arms"]["H0"]:
        return "(cell incomplete)"
    lines = ["| arm | median s | min to max s | saving vs B % | file bytes | vs B | vs H0 | gzip threads seen |", "|---|---|---|---|---|---|---|---|"]
    for a in CELL_ARMS:
        x = c["arms"][a]
        lines.append("| %s (%s) | %s | %s to %s | %s | %s | %s | %s | %s |" % (a, ARM_DESC[a], fmt_s(x["median"]), fmt_s(x["min"]), fmt_s(x["max"]), "-" if a == "B" else fmt_p(x["saving"]),
                                                                             format(x["bytes"], ","), fmt_r(x["ratio_B"]), "-" if a == "B" else fmt_r(x["ratio_H0"]), x["peak"]))
    return "\n".join(lines)


def machine(ev):
    m = {"verdict": ev.verdict, "head": ev.pins["head10"], "base": ev.pins["base10"], "groups": {g: group_state(ev, g) for g in GROUPS}, "cells": {}, "proj": proj_summary(ev),
         "counts": {}, "cpus": None, "auto": None}
    for (n, jdk), c in ev.cells.items():
        if isinstance(n, str) or "arms" not in c or "saving" not in c["arms"].get("H0", {}):
            continue
        key = "%s-%d" % (jdk, n)
        m["cells"][key] = {a: {"median": fmt_s(x["median"]), "saving": ("" if a == "B" else fmt_p(x["saving"])), "bytes_vs_B": fmt_r(x["ratio_B"]), "bytes_vs_H0": fmt_r(x["ratio_H0"]) if a != "B" else "", "peak": x["peak"]}
                           for a, x in c["arms"].items()}
        m["cpus"], m["auto"] = c.get("cpus"), c.get("auto_formula")
    for g in GROUPS:
        cs = [c for c in ev.checks if c[0] == g]
        m["counts"][g] = [sum(c[3] for c in cs), len(cs)]
    m["stream_files_per_jdk"] = [c["files"] for k, c in ev.cells.items() if k[0] == "stream" and "files" in c]
    m["edge_streams_checked"] = sum(1 for c in ev.checks if c[0] == "X" and "all readers" in c[2])
    m["proj_rows"] = [{"arm": p["arm"], "cell": p["scope"], "measured": fmt_p(p["measured"]), "projected": fmt_p(p["projected"]), "diff": "%+.1f" % p["diff"], "confirmed": p["confirmed"]} for p in ev.proj]
    m["failed"] = ["%s | %s | %s | %s" % (c[0], c[1], c[2], c[4]) for c in ev.checks if not c[3]][:40]
    m["info"] = ev.info[:40]
    m["notes"] = ev.notes[:20]
    return m


def render(ev):
    pn = ev.pins
    L = []
    L.append("# RESULTS: end-to-end verification of ArcadeData/arcadedb PR 11540, head `%s`, base `%s`" % (pn["head10"], pn["base10"]))
    L.append("")
    L.append("Generated by `summarize.py %s` from `raw/` (every number below is computed from the raw files). Rules: README.md section 4, written before any run." % ev.label)
    L.append("")
    L.append("**Verdict: %s**" % ev.verdict)
    L.append("")
    if ev.harness:
        L.append("HARNESS-FAIL: this says nothing about the PR. Reasons:")
        L.extend("- " + h for h in ev.harness[:60])
        L.append("")
    L.append("## Groups")
    L.append("")
    for g in GROUPS:
        cs = [c for c in ev.checks if c[0] == g]
        L.append("- %s: %s (%d of %d checks pass)" % (g, group_state(ev, g), sum(c[3] for c in cs), len(cs)))
    scopes = []
    for g in GROUPS:
        for c in ev.checks:
            if c[0] == g and (g, c[1]) not in scopes:
                scopes.append((g, c[1]))
    L.append("")
    for g, s in scopes:
        cs = [c for c in ev.checks if c[0] == g and c[1] == s]
        L.append("- %s, %s: %d of %d pass" % (g, s, sum(c[3] for c in cs), len(cs)))
    failed = [c for c in ev.checks if not c[3]]
    L.append("")
    L.append("## Failed checks (%d)" % len(failed))
    L.append("")
    if not failed:
        L.append("None.")
    for c in failed[:80]:
        L.append("- %s | %s | %s | %s" % (c[0], c[1], c[2], c[4]))
    L.append("")
    L.append("## Timings and sizes per cell (3 timed runs after 1 warm-up; B in its own JVM on the base engine)")
    L.append("")
    for jdk in ("25", "21"):
        for n in (20000, 100000):
            if (n, jdk) in ev.cells:
                L.append("### JDK %s, N=%s" % (jdk, format(n, ",")))
                L.append("")
                L.append(cell_table(ev, n, jdk))
                L.append("")
    L.append("## Our projection (J5 of export-compression-java-20261112) against the measurement")
    L.append("")
    L.append(projection_table(ev))
    L.append("")
    ps = proj_summary(ev)
    for a, (state, k, t) in ps.items():
        L.append("- %s: projection %s (%d of %d cells within %.1f points)" % (a, state, k, t, PROJ_POINTS))
    L.append("")
    L.append("## Information (not gated) and notes")
    L.append("")
    for i in ev.info[:60]:
        L.append("- " + i)
    for i in ev.notes[:30]:
        L.append("- " + i)
    L.append("")
    L.append("## Machine-readable summary (read by make_comment.py)")
    L.append("")
    L.append("<!-- MACHINE-BEGIN (an HTML comment, not a code fence: numcheck.py ignores the inside of code fences)")
    L.append(json.dumps(machine(ev), indent=1, sort_keys=True))
    L.append("MACHINE-END -->")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- rules (README section 5)

def rules_md():
    L = ["Settings probe (SettingsProbe.java; one JVM per JDK and engine; gating cases on the head; the controls on the base: P00 and P00b export, P01 and A06 are refused as unknown):", "",
         "| case | group | what | pass rule on the head |", "|---|---|---|---|"]
    for cid, (exp, subs, text) in PROBE_RULES.items():
        rule = {"ctl": "control: exports on both engines", "ok": "accepted: exactly one file `p-<case>.jsonl.tgz`, a valid gzip member (gzip -t, member scan), the control's records",
                "refuse": "refused%s; nothing left in the directory" % ((" with the words: " + ", ".join(subs)) if subs else ""), "info": "information only, not gated"}[exp]
        if exp == "ok" and cid in NON_JSONL:
            rule = "accepted: exactly one file, a valid gzip member"
        if cid.startswith("C") and cid != "C00":
            rule += " (gated only when C00 exports on both engines)"
        L.append("| %s | %s | %s | %s |" % (cid, exp, text, rule))
    L += ["", "Stream differential (StreamDiff.java, head classes; per JDK): inputs of 0, 1, c-1, c, c+1, 2c, 5c bytes, random 2.5c+17, repeating pattern 3c+5, text 4c+123 (c = 1024 through the 4-argument constructor, and 1 MiB through `open`), levels 1 and 6, threads 1, 2, 4, 8, write schedules 8 KiB, mixed 1..70000, single bytes (tiny inputs); the flush cases (inputs 0, 1, c, 2.5c+17, 4c+123; flush in the middle, after every write, before the first write and twice after it, right before close); `open(out, level, 0)` against `GZIPOutputStream` (levels 1 and 6; empty, 3 MiB + 5, 700,000 bytes); flush progress (3 MiB + 1000 bytes written at threads 4 and 8, the underlying stream holds only the 10-byte header, then `flush()` is polled for up to 10 s until compressed bytes appear); failed flush and failed write (threads 1 and 4, levels 1 and 6: the failing call throws, later `write()` and `flush()` throw, the file is rejected by every reader); inputs that expand (random bytes, 40 chunks of 1 KiB and 10 chunks of 1 MiB, levels 0, 1 and 9, threads 1, 2 and 8: read back, one member, the file larger than the input); negative controls (a changed byte, a changed trailer CRC, the last 8 bytes cut: rejected by every reader, else HARNESS-FAIL). Each good file: `gzip -t`, system gzip, Java and Python content equal the generator's length, CRC-32 and sha256, one member, trailer CRC and size equal the generator's (size modulo 2^32).", "",
          "Edge streams (`run.sh edge`, StreamDiff `--mode edge`, seeded text in mixed-size writes):", "", "| id | level | threads | bytes |", "|---|---|---|---|"]
    for eid, level, threads, total in EDGE_COMBOS:
        L.append("| %s | %d | %d | %s |" % (eid, level, threads, format(total, ",")))
    L += ["", "The three `over` streams are 2^32 + 1,060,921 bytes (the size field holds 1,060,921); `edge-l1-t4-exact` is exactly 2^32 bytes (the size field holds 0).", ""]
    return "\n".join(L)


# ---------------------------------------------------------------- selftest (synthetic raw files)

def selftest():
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix="pr11540-selftest-")
    try:
        here = os.path.join(tmp, "here")
        os.makedirs(here)
        open(os.path.join(here, "common.sh"), "w").write("HEAD10=aaaaaaaaaa\nBASE10=bbbbbbbbbb\nHEAD_FULL=%s\nBASE_FULL=%s\n" % ("a" * 40, "b" * 40))
        earlier = os.path.join(tmp, "earlier")
        os.makedirs(earlier)
        for n in (2000, 20000, 100000):
            for jdk in ("25", "21"):
                rows = [{"phase": "gen", "sum_p_long": n * 7}]
                for rep in range(4):
                    rows.append({"phase": "export", "variant": "stock", "rep": rep, "warmup": rep == 0, "wall_s": 100.0})
                    for v, w in (("gzip-default", 90.0), ("gzip-level1", 10.0), ("par4-level6", 22.0), ("par4-level1", 2.5), ("none", 0.5)):
                        rows.append({"phase": "compress", "variant": v, "rep": rep, "warmup": rep == 0, "wall_s": w})
                open(os.path.join(earlier, "n%d-jdk%s.jsonl" % (n, jdk)), "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        tests = []

        def build(raw, mutate=None, modes=("run",)):
            os.makedirs(raw, exist_ok=True)
            fake_raw(raw, mutate or (lambda *a: None), smoke="smoke" in modes)

        # 1. all pass (run mode, edge pending), then final with edge
        raw = os.path.join(tmp, "raw1")
        build(raw)
        for fn in os.listdir(raw):
            if fn.startswith("edge-"):
                os.remove(os.path.join(raw, fn))
        ev = evaluate(raw, "run", earlier, here)
        tests.append(("all pass, edge pending", ev.verdict == "V-PASS-I-PASS-T-PASS-R-PASS-G-PASS-X-PENDING", ev.verdict + " " + str(ev.harness[:3]) + str([c for c in ev.checks if not c[3]][:3])))
        build(raw)
        ev = evaluate(raw, "final", earlier, here)
        tests.append(("all pass, final", ev.verdict == "V-PASS-I-PASS-T-PASS-R-PASS-G-PASS-X-PASS", ev.verdict + " " + str(ev.harness[:3])))
        md = render(ev)
        tests.append(("render has the machine block", "MACHINE-BEGIN" in md and "Verdict: V-PASS" in md, ""))
        # 2. one fault per group
        faults = [
            ("V fault: gzip -t fails on H4", "V", lambda kind, d: d.update({"gzip_t_rc": 1}) if kind == "cellver" and d["id"] == "head-H4" else None),
            ("I fault: H0 recompression differs", "I", lambda kind, d: d.update({"recompress_equals_file": False}) if kind == "celljava" and d["arm"] == "H0" else None),
            ("T fault: HA slower than B", "T", lambda kind, d: d.update({"wall_s": 200.0}) if kind == "cellexp" and d["arm"] == "HA" and d["engine"] == "head" else None),
            ("R fault: P13 accepted", "R", lambda kind, d: d.update({"result": "ok", "error": "", "dir": ["p-P13.jsonl.tgz:5"]}) if kind == "probe" and d["id"] == "P13" and d["engine"] == "head" else None),
            ("G fault: flush progress false", "G", lambda kind, d: d.update({"progress": False}) if kind == "flushprog" else None),
            ("X fault: edge crc", "X", lambda kind, d: d.update({"exp_crc": "00000000"}) if kind == "edgever" else None),
        ]
        for name, g, mut in faults:
            raw = os.path.join(tmp, "raw-" + g)
            build(raw, mut)
            ev = evaluate(raw, "final", earlier, here)
            want = "-".join("%s-%s" % (x, "FAIL" if x == g else "PASS") for x in GROUPS)
            tests.append((name, ev.verdict == want, ev.verdict))
        # 3. harness faults
        for name, mut in (("harness: a reader is blind to a negative control", lambda kind, d: d.update({"gzip_t_rc": 0}) if kind == "streamver" and d["id"] == "n-flipbyte" else None),
                          ("harness: B recompression control fails", lambda kind, d: d.update({"recompress_equals_file": False}) if kind == "celljava" and d["arm"] == "B" else None),
                          ("harness: wrong gen sum", lambda kind, d: d.update({"sum_p_long": 5}) if kind == "cellgen" else None),
                          ("harness: a missing timed run", lambda kind, d: d.update({"_drop": True}) if kind == "cellexp" and d["arm"] == "H4" and d["rep"] == 3 and d["engine"] == "head" else None)):
            raw = os.path.join(tmp, "raw-h")
            shutil.rmtree(raw, ignore_errors=True)
            build(raw, mut)
            ev = evaluate(raw, "final", earlier, here)
            tests.append((name, ev.verdict == "HARNESS-FAIL", ev.verdict))
        # 4. smoke mode on small cells
        raw = os.path.join(tmp, "raw-smoke")
        build(raw, None, ("smoke",))
        ev = evaluate(raw, "smoke", earlier, here)
        tests.append(("smoke mode decides", ev.verdict != "HARNESS-FAIL", ev.verdict + str(ev.harness[:3])))
        bad = [t for t in tests if not t[1]]
        for name, ok, detail in tests:
            print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  " + detail[:300]))
        print("selftest: %d tests, %d failed" % (len(tests), len(bad)))
        return 1 if bad else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def fake_raw(raw, mutate, smoke=False):
    """Writes a consistent synthetic raw directory (all rules pass); mutate(kind, dict) may change a row in place; a row with _drop is not written."""
    def w(path, rows):
        with open(os.path.join(raw, path), "w") as f:
            for r in rows:
                if r.get("_drop"):
                    continue
                f.write(json.dumps(r, sort_keys=True) + "\n")

    empty_sha = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

    def mut(kind, d):
        if "trailer_hex" in d:                      # real verify rows carry it inside scan (verify_gz.py)
            d["scan"]["trailer_hex"] = d.pop("trailer_hex")
        if kind in ("streamver", "edgever") and d.get("kind") in ("stream", "flush", "incomp", "edge") and d.get("exp_sha") not in (None, "-"):
            d["exp_sha"] = empty_sha                # what StreamDiff's manifest really holds for these (the smoke of 2026-11-12)
        mutate(kind, d)
        return d

    cells = [2000] if smoke else [20000, 100000]
    reps = 1 if smoke else 3
    pn_head, pn_base = "a" * 40, "b" * 40
    for jdk in ("25", "21"):
        jv = jdk + ".0.5"
        for n in cells:
            ref = "r" * 64
            walls = {"B": 100.0, "H0": 100.0, "HA": 50.0, "H4": 31.0, "H1": 20.0, "H41": 12.0, "HN": 9.0}
            sizes = {"B": 1000000, "H0": 1000000, "HA": 1000500, "H4": 1000500, "H1": 1108000, "H41": 1108500, "HN": 2479000}
            peaks = {"B": 0, "H0": 0, "HA": 2, "H4": 4, "H1": 0, "H41": 4, "HN": 2}
            for who, arms in (("base", ["B"]), ("head", HEAD_ARMS)):
                rows = [{"engine": who, "jdk": jv, "n": n, "phase": "env", "java_version": jv, "engine_build": (pn_base if who == "base" else pn_head), "cpus": 4, "auto_threads_formula": 2, "reps": reps},
                        mut("cellgen", {"engine": who, "jdk": jv, "n": n, "phase": "gen", "sum_p_long": n * 7})]
                for rep in range(reps + 1):
                    for a in arms:
                        rows.append(mut("cellexp", {"engine": who, "jdk": jv, "n": n, "phase": "export", "arm": a, "rep": rep, "warmup": rep == 0, "wall_s": walls[a] + rep * 0.1, "bytes": sizes[a],
                                                    "file_sha256": "f" + a, "records": 600000, "peak_gzip_threads": peaks[a] if rep == 0 else -1}))
                for a in arms:
                    rows.append(mut("celljava", {"engine": who, "jdk": jv, "n": n, "phase": "verify", "arm": a, "bytes": sizes[a], "file_sha256": "f" + a, "java_records_sha256": ref, "java_len": 5, "java_lines": 9,
                                                 "schema_line_sha256": "s", "recompress_old_path_sha256": "x", "recompress_equals_file": a in ("B", "H0")}))
                    rows.append({"engine": who, "jdk": jv, "n": n, "phase": "import", "arm": a, "ok": True, "error": ""})
                rows.append({"engine": who, "jdk": jv, "n": n, "phase": "done", "ok": True})
                w("cell-n%d-jdk%s-%s.jsonl" % (n, jdk, who), rows)
            vr = []
            for a in CELL_ARMS:
                d = {"id": ("base-" if a == "B" else "head-") + a, "arm": a, "kind": "cell", "expect": "ok", "missing": False, "bytes": sizes[a], "file_sha256": "f" + a, "gzip_t_rc": 0, "gzip_t_err": "", "gzip_dc_rc": 0,
                     "sys": {"records_sha256": ref, "len": 5, "crc32": "00000000", "sha256": "z"}, "py": {"records_sha256": ref, "error": "", "len": 5, "crc32": "00000000", "sha256": "z"},
                     "scan": {"valid": True, "members": 1, "trailing": 0, "flg": 0, "error": "", "header_hex": "1f8b08000000000000ff", "trailer_hex": "0" * 16}}
                if a in ("HA", "H4"):
                    d["file_sha256"] = "same"
                vr.append(mut("cellver", d))
            w("cell-n%d-jdk%s.verify.jsonl" % (n, jdk), vr)
        # probe
        for who in ("base", "head"):
            rows = [{"engine": who, "jdk": jv, "phase": "env"}]
            for cid, (exp, subs, text) in PROBE_RULES.items():
                if who == "base":
                    if cid in BASE_OK or cid in ("C00",):
                        r = {"result": "ok", "error": "", "dir": ["p-" + cid + ".jsonl.tgz:9"], "gz_ok": True, "header_ok": True, "records_sha256": "ctl"}
                    else:
                        r = {"result": "refused", "error": "Unknown export setting 'x'", "dir": []}
                elif exp in ("ctl", "ok") or (exp == "info"):
                    r = {"result": "ok", "error": "", "dir": ["p-" + cid + ".jsonl.tgz:9"], "gz_ok": True, "header_ok": cid not in NON_JSONL, "records_sha256": "ctl"}
                else:
                    r = {"result": "refused", "error": "Invalid value. Did you mean " + " ".join(subs), "dir": []}
                if cid.startswith("C") and "records_sha256" in r:
                    r["records_sha256"] = "ctlC"      # the command line exports the second database
                r.update({"phase": "case", "id": cid, "group": exp, "kind": "sql", "desc": text, "exc": "", "engine": who})
                rows.append(mut("probe", r))
            rows.append({"engine": who, "phase": "done"})
            w("probe-jdk%s-%s.jsonl" % (jdk, who), rows)
        pv = []
        for who in ("base", "head"):
            for cid, (exp, subs, text) in PROBE_RULES.items():
                pv.append({"id": "probe-%s-%s" % (who, cid), "gzip_t_rc": 0, "scan": {"valid": True, "members": 1}, "missing": False})
        w("probe-jdk%s.verify.jsonl" % jdk, pv)
        # stream
        rows = [{"phase": "env", "jdk": jv}]
        vr = []
        for i in range(STREAM_MIN_FILES + 10):
            rid = "s%04d" % i
            rows.append({"phase": "stream", "id": rid, "exp_sha256": "q", "java_len": 7, "java_crc": "0000000a", "java_sha256": "q", "java_error": "", "same_bytes_as_first_thread_count": True})
            vr.append(mut("streamver", {"id": rid, "kind": "stream", "expect": "ok", "missing": False, "exp_len": "7", "exp_crc": "0000000a", "exp_sha": "q", "gzip_t_rc": 0, "gzip_dc_rc": 0,
                                        "sys": {"len": 7, "crc32": "0000000a", "sha256": "q"}, "py": {"len": 7, "crc32": "0000000a", "sha256": "q", "error": ""},
                                        "scan": {"valid": True, "members": 1, "trailing": 0}, "trailer_hex": "0a000000" + "07000000"}))
        rows.append({"phase": "neg_base", "id": "n-base", "java_len": 7, "java_crc": "0000000a", "java_sha256": "q", "java_error": ""})
        vr.append(mut("streamver", {"id": "n-base", "kind": "neg", "expect": "ok", "missing": False, "exp_len": "7", "exp_crc": "0000000a", "exp_sha": "q", "gzip_t_rc": 0, "gzip_dc_rc": 0,
                                    "sys": {"len": 7, "crc32": "0000000a", "sha256": "q"}, "py": {"len": 7, "crc32": "0000000a", "sha256": "q", "error": ""},
                                    "scan": {"valid": True, "members": 1, "trailing": 0}, "trailer_hex": "0a000000" + "07000000"}))
        for nid in ("n-flipbyte", "n-badcrc", "n-trunc"):
            rows.append({"phase": "neg_control", "id": nid, "java_error": "ZipException", "java_detected": True})
            vr.append(mut("streamver", {"id": nid, "kind": "neg", "expect": "fail", "missing": False, "gzip_t_rc": 1, "gzip_dc_rc": 1, "sys": {"len": 0, "crc32": "", "sha256": ""},
                                        "py": {"len": 0, "crc32": "", "sha256": "", "error": "BadGzipFile"}, "scan": {"valid": False, "members": 0, "trailing": 0}, "trailer_hex": ""}))
        for fid in ("x-flush-fail-l1-t1", "x-write-fail-l1-t4"):
            rows.append({"phase": "fail_case", "id": fid, "mode": "flush", "first_call_threw": True, "write_after_threw": True, "flush_after_threw": True, "close_threw": False, "java_error": "EOFException"})
            vr.append(mut("streamver", {"id": fid, "kind": "fail", "expect": "fail", "missing": False, "gzip_t_rc": 1, "gzip_dc_rc": 1, "sys": {"len": 0, "crc32": "", "sha256": ""},
                                        "py": {"len": 0, "crc32": "", "sha256": "", "error": "EOFError"}, "scan": {"valid": False, "members": 0, "trailing": 0}, "trailer_hex": ""}))
        for k in range(2):
            rid = "i%04d" % k
            rows.append({"phase": "stream", "id": rid, "exp_sha256": "q", "java_len": 7, "java_crc": "0000000a", "java_sha256": "q", "java_error": "", "same_bytes_as_first_thread_count": True})
            vr.append(mut("streamver", {"id": rid, "kind": "incomp", "expect": "ok", "missing": False, "bytes": 99, "exp_len": "7", "exp_crc": "0000000a", "exp_sha": "q", "gzip_t_rc": 0, "gzip_dc_rc": 0,
                                        "sys": {"len": 7, "crc32": "0000000a", "sha256": "q"}, "py": {"len": 7, "crc32": "0000000a", "sha256": "q", "error": ""},
                                        "scan": {"valid": True, "members": 1, "trailing": 0}, "trailer_hex": "0a000000" + "07000000"}))
        rows.append(mut("flushprog", {"phase": "flush_progress", "id": "fp-t4", "exp_sha256": "q", "precondition_header_only": True, "progress": True, "bytes_before_flush": 10, "bytes_after_flush": 999, "waited_ms": 30}))
        rows.append({"phase": "ref0", "equal": True, "level": 1, "input": "x", "bytes": 1})
        rows.append({"phase": "done", "ok": True})
        for r in rows:
            r.setdefault("jdk", jv)
        w("stream-jdk%s.jsonl" % jdk, rows)
        w("stream-jdk%s.verify.jsonl" % jdk, vr)
        # edge
        ed = [{"phase": "env"}]
        ev_ = []
        combos = [("edge-smoke", 1, 4, 0)] if smoke else EDGE_COMBOS
        for eid, level, threads, total in combos:
            t = total if total else 1 << 26
            crc = "0000000b"
            ed.append({"phase": "edge", "id": eid, "level": level, "threads": threads, "total": t, "above_4gib": t >= 1 << 32, "exp_len": t, "exp_crc": crc, "exp_sha256": "e", "exp_isize": t & 0xFFFFFFFF,
                       "java_len": t, "java_crc": crc, "java_sha256": "e", "java_error": ""})
            ev_.append(mut("edgever", {"id": eid, "kind": "edge", "expect": "ok", "missing": False, "exp_len": str(t), "exp_crc": crc, "exp_sha": "e", "gzip_t_rc": 0, "gzip_dc_rc": 0,
                                       "sys": {"len": t, "crc32": crc, "sha256": "e"}, "py": {"len": t, "crc32": crc, "sha256": "e", "error": ""}, "scan": {"valid": True, "members": 1, "trailing": 0},
                                       "trailer_hex": "0b000000" + (t & 0xFFFFFFFF).to_bytes(4, "little").hex()}))
        ed.append({"phase": "done"})
        w("edge-jdk%s.jsonl" % jdk, ed)
        w("edge-jdk%s.verify.jsonl" % jdk, ev_)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 3
    mode = argv[1]
    if mode == "rules":
        print(rules_md())
        return 0
    if mode == "selftest":
        return selftest()
    if mode in ("smoke", "run", "final"):
        if len(argv) < 3:
            print(__doc__)
            return 3
        raw = argv[2]
        write = argv[argv.index("--write") + 1] if "--write" in argv else None
        earlier = argv[argv.index("--earlier") + 1] if "--earlier" in argv else EARLIER_DEFAULT
        ev = evaluate(raw, mode, earlier)
        md = render(ev)
        if write:
            tmp = write + ".new"
            with open(tmp, "w") as f:
                f.write(md)
            os.replace(tmp, write)
        print("verdict: %s" % ev.verdict)
        for h in ev.harness[:40]:
            print("HARNESS: " + h)
        for g in GROUPS:
            cs = [c for c in ev.checks if c[0] == g]
            print("%s %s %d of %d" % (g, group_state(ev, g), sum(c[3] for c in cs), len(cs)))
        for c in [c for c in ev.checks if not c[3]][:30]:
            print("FAILED %s | %s | %s | %s" % (c[0], c[1], c[2], c[4]))
        return 2 if ev.harness else 0
    print(__doc__)
    return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv))
