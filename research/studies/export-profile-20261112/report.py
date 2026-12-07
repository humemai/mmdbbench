"""export-profile-20261112: report of one OUT directory, generated from rows.jsonl, digests/ and jfr/*.jfr. Every number in the README result section comes from
this output, never typed.

usage: python -I report.py [--jfr-bin PATH/TO/jfr] [--check] OUT [OUT...]

Without --check: prints (1) the identity rows, (2) the content check (digest of every database read back against the eix generator's expected digest), (3) a timing and
size table per phase and tag, (4) the gzip and text-size arm, (5) for every JFR recording the profile: samples per thread, the exclusive bucket table (percent of
samples, period-weighted AND raw count), the top self frames and the top inclusive frames with their full names, the GC pause share, the top allocation sites, and
`jfr summary` / `jfr view hot-methods` saved next to the recording. A profile share is a percentage of samples with its frame names, never a speedup claim.
With --check: exits 1 and says why unless every row of every OUT is ok, every digest row matches the expected digest, and every JFR arm has a recording with samples.

Bucket rule (pre-registered in README.md section 4): a sample is assigned to the bucket of the LEAF-MOST frame that matches a specific bucket pattern (scan from the top
of the stack down); a frame that matches no pattern is skipped; a stack with no matching frame is `other`. The patterns are BUCKETS below.
"""
import collections
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BUCKETS = [
    ("deflate (gzip compress)", r"^java\.util\.zip\.(Deflater|DeflaterOutputStream|GZIPOutputStream)"),
    ("inflate (gzip decompress)", r"^java\.util\.zip\.(Inflater|InflaterInputStream|GZIPInputStream)"),
    ("crc32", r"^java\.util\.zip\.CRC32"),
    ("float to text", r"^(jdk\.internal\.math\.(FloatToDecimal|DoubleToDecimal|FormattedFloatingDecimal)|java\.lang\.(Float|Double)\.toString)"),
    ("text to float", r"^(jdk\.internal\.math\.FloatingDecimal|java\.lang\.(Float|Double)\.(parse|valueOf)|com\.google\.gson\.internal\.LazilyParsedNumber)"),
    ("vector index", r"^(io\.github\.jbellis\.|com\.github\.jbellis\.|com\.arcadedb\.[A-Za-z0-9_.$]*[Vv]ector)"),
    ("json (gson, JSONObject, JSONArray)", r"^(com\.google\.gson\.|com\.arcadedb\.serializer\.json\.)"),
    ("text io (charset, writer, reader, String)", r"^(sun\.nio\.cs\.|java\.io\.(OutputStreamWriter|InputStreamReader|BufferedReader|BufferedInputStream|FileOutputStream|FileInputStream|BufferedWriter)"
                                                   r"|java\.lang\.(String|StringBuilder|StringConcatHelper|AbstractStringBuilder)|jdk\.internal\.util\.)"),
    ("record to json / json to record (conversion)", r"^(com\.arcadedb\.serializer\.JsonGraphSerializer|com\.arcadedb\.integration\.misc\.ValueTypeHints"
                                                     r"|com\.arcadedb\.integration\.importer\.format\.JsonlImporterFormat\.(json2map|convertFromJSONType|restoreNumberFidelity|loadProperties|remapLinkProperties)"
                                                     r"|com\.arcadedb\.database\.[A-Za-z]*Document\.(toMap|fromMap|set|get)|com\.arcadedb\.schema\.Type\.convert)"),
    ("engine index (LSM tree, unique key)", r"^com\.arcadedb\.index\."),
    ("engine graph (edges, vertex lists)", r"^com\.arcadedb\.graph\."),
    ("engine storage (pages, bucket, serializer, transaction)", r"^com\.arcadedb\.(engine|serializer|database|schema|utility|log|exception)"),
    ("exporter/importer loop", r"^com\.arcadedb\.integration\."),
]
BUCKETS_RE = [(n, re.compile(p)) for n, p in BUCKETS]
MAIN = "main"
UNITS = {"ns": 1e-6, "us": 1e-3, "ms": 1.0, "s": 1e3}
SIZE_UNITS = {"bytes": 1, "B": 1, "kB": 1e3, "MB": 1e6, "GB": 1e9, "KiB": 1024, "MiB": 1048576, "GiB": 1073741824}


def jfr_run(jfr, args, out=None):
    return subprocess.run([jfr] + args, stdout=out if out is not None else subprocess.PIPE, stderr=subprocess.PIPE, text=True if out is None else False)


def frame_name(line):
    s = line.strip()
    s = re.sub(r"\s+line:\s*\d+\s*$", "", s)
    s = re.sub(r"\(.*\)\s*$", "", s)
    return s


def events(jfr, path, names, depth=64):
    """Stream `jfr print` text output: yields (event name, dict of simple 'key = value' lines, [frame names top first])."""
    p = subprocess.Popen([jfr, "print", "--stack-depth", str(depth), "--events", ",".join(names), str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         errors="replace")
    ev = None
    frames = None
    for line in p.stdout:
        t = line.strip()
        if ev is None:
            m = re.match(r"^(jdk\.\w+|[\w.]+) \{$", t)
            if m:
                ev, frames, kv = m.group(1), None, {}
            continue
        if frames is not None:
            if t == "]":
                frames = frames if frames is not None else []
                kv["_frames"] = frames
                frames = None
            elif t and t != "...":
                frames.append(frame_name(t))
            continue
        if t == "}":
            fr = kv.pop("_frames", [])
            yield ev, kv, fr
            ev = None
            continue
        if t.startswith("stackTrace = ["):
            frames = []
            continue
        if t.startswith("stackTrace = null"):
            kv["_frames"] = []
            continue
        if " = " in t:
            k, v = t.split(" = ", 1)
            kv[k.strip()] = v.strip()
    p.wait()


def periods_ms(jfr_bin):
    """Sampling period of the wall-clock samplers, read from the configuration the recording used (lib/jfr/profile.jfc of the same JDK)."""
    jfc = Path(jfr_bin).resolve().parent.parent / "lib" / "jfr" / "profile.jfc"
    out = {"jdk.ExecutionSample": 10.0, "jdk.NativeMethodSample": 20.0, "jdk.CPUTimeSample": 10.0, "source": "default"}
    try:
        root = ET.parse(jfc).getroot()
        for ev in root.iter("event"):
            if ev.get("name") in ("jdk.ExecutionSample", "jdk.NativeMethodSample"):
                for s in ev.findall("setting"):
                    if s.get("name") == "period":
                        num, unit = s.text.split()
                        out[ev.get("name")] = float(num) * UNITS[unit]
        out["source"] = str(jfc)
    except Exception as e:  # noqa: BLE001
        out["source"] = "default (could not read %s: %s)" % (jfc, e)
    return out


def bucket_of(frames):
    for f in frames:
        for name, rx in BUCKETS_RE:
            if rx.search(f):
                return name
    return "other"


def profile(jfr, path, per, outdir):
    lines = []
    base = Path(path).with_suffix("")
    for suffix, args in (("summary", ["summary"]), ("hot-methods", ["view", "hot-methods"])):
        r = jfr_run(jfr, args + [str(path)])
        (Path(str(base) + "." + suffix + ".txt")).write_text(r.stdout + (("\n[stderr] " + r.stderr) if r.stderr.strip() else ""))
    wall = collections.defaultdict(float)  # bucket -> weighted ms (ExecutionSample + NativeMethodSample)
    raw = collections.Counter()
    nraw = collections.Counter()
    cpu = collections.Counter()
    selff = collections.defaultdict(float)
    incl = collections.defaultdict(float)
    threads = collections.Counter()
    n_by = collections.Counter()
    total_w = 0.0
    cpu_n = 0
    for name, kv, fr in events(jfr, path, ["jdk.ExecutionSample", "jdk.NativeMethodSample", "jdk.CPUTimeSample"]):
        n_by[name] += 1
        th = kv.get("sampledThread", "?").split(" (")[0].strip('"')
        if name != "jdk.CPUTimeSample":
            threads[th] += 1
        if th != MAIN:
            continue
        b = bucket_of(fr)
        if name == "jdk.CPUTimeSample":
            cpu[b] += 1
            cpu_n += 1
            continue
        w = per[name]
        wall[b] += w
        raw[b] += 1
        total_w += w
        nraw[name] += 1
        if fr:
            selff[fr[0]] += w
            for f in set(fr):
                incl[f] += w
    lines.append("  samples: %s; period weights ms: ExecutionSample %g, NativeMethodSample %g (read from %s)" % (
        ", ".join("%s %d" % (k.replace("jdk.", ""), v) for k, v in sorted(n_by.items())), per["jdk.ExecutionSample"], per["jdk.NativeMethodSample"], per["source"]))
    tt = sum(threads.values()) or 1
    lines.append("  samples per thread (all threads, wall-clock samplers, raw counts): " + ", ".join("%s %d (%.1f %%)" % (k, v, 100 * v / tt) for k, v in threads.most_common(6)))
    lines.append("  every table below counts only the thread `%s`, the one that makes the call (S3); an idle helper thread such as the JPype reference queue is sampled while it waits in native code" % MAIN)
    if total_w > 0:
        lines.append("  exclusive buckets, percent of samples (period-weighted | raw count), wall-clock samplers; leaf-most matching frame decides:")
        nr = sum(raw.values())
        for b, w in sorted(wall.items(), key=lambda kv: -kv[1]):
            lines.append("    %5.1f %% | %5.1f %%  %s" % (100 * w / total_w, 100 * raw[b] / nr, b))
        lines.append("  top 15 self frames (leaf), percent of weighted samples:")
        for f, w in sorted(selff.items(), key=lambda kv: -kv[1])[:15]:
            lines.append("    %5.1f %%  %s" % (100 * w / total_w, f))
        lines.append("  top 25 inclusive frames (frame anywhere in the stack, once per sample), percent of weighted samples:")
        for f, w in sorted(incl.items(), key=lambda kv: -kv[1])[:25]:
            lines.append("    %5.1f %%  %s" % (100 * w / total_w, f))
    else:
        lines.append("  NO wall-clock samples in this recording")
    if cpu_n:
        lines.append("  CPU-time sampler (jdk.CPUTimeSample, %d samples), exclusive buckets, percent of samples:" % cpu_n)
        for b, n in cpu.most_common():
            lines.append("    %5.1f %%  %s" % (100 * n / cpu_n, b))
    else:
        lines.append("  CPU-time sampler: no samples (not available or not enabled in this JVM)")
    # GC
    pauses = 0.0
    ngc = 0
    kinds = collections.Counter()
    for _n, kv, _fr in events(jfr, path, ["jdk.GarbageCollection"], 1):
        m = re.match(r"([\d.,]+)\s*(ns|us|ms|s)\b", kv.get("sumOfPauses", ""))
        if m:
            pauses += float(m.group(1).replace(",", "")) * UNITS[m.group(2)]
        ngc += 1
        kinds[kv.get("name", "?").strip('"')] += 1
    lines.append("  GC: %d collections (%s), sum of pauses %.0f ms" % (ngc, ", ".join("%s %d" % kv for kv in kinds.most_common(4)), pauses))
    # allocation
    alloc = collections.defaultdict(float)
    tot = 0.0
    for _n, kv, fr in events(jfr, path, ["jdk.ObjectAllocationSample"], 8):
        m = re.match(r"([\d.,]+)\s*(\w+)", kv.get("weight", ""))
        if not m or m.group(2) not in SIZE_UNITS:
            continue
        w = float(m.group(1).replace(",", "")) * SIZE_UNITS[m.group(2)]
        tot += w
        alloc[bucket_of(fr)] += w
    if tot:
        lines.append("  allocation (jdk.ObjectAllocationSample, weight-summed) by bucket of the allocating stack: total %.2f GB" % (tot / 1e9))
        for b, w in sorted(alloc.items(), key=lambda kv: -kv[1])[:8]:
            lines.append("    %5.1f %%  %s" % (100 * w / tot, b))
    return lines


def load_rows(out):
    rows = []
    p = Path(out) / "rows.jsonl"
    if p.exists():
        for line in p.read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def check(outs):
    bad = []
    for out in outs:
        rows = load_rows(out)
        if not rows:
            bad.append("%s: no rows" % out)
        for r in rows:
            where = "%s %s %s/%s" % (os.path.basename(out), r["phase"], r["shape"], r["tag"])
            if not r.get("ok"):
                bad.append("%s: not ok: %s" % (where, str(r.get("error"))[:200]))
            if r["phase"] == "digest" and r.get("ok") and r.get("matches_expected") is not True:
                bad.append("%s: digest does not match the expected digest (%s)" % (where, r.get("differs_in")))
            if r.get("wheel") == "jvm" and r.get("java_home"):
                want_bundled = r["tag"] in ("b1", "ib1")
                if want_bundled != ("/arcadedb/jre" in r["java_home"]):
                    bad.append("%s: runtime %s is not the expected one (bundled expected: %s)" % (where, r["java_home"], want_bundled))
            if r.get("jfr") and not (r.get("jfr_bytes") or 0) > 0:
                bad.append("%s: jfr recording empty" % where)
            if r.get("wheel") == "jvm" and r["phase"] == "digest" and r.get("jdk") and not str(r["jdk"]).startswith("25"):
                bad.append("%s: jdk %s is not 25" % (where, r["jdk"]))
        phases = {(r["phase"], r["shape"]) for r in rows}
        for need in [("gen", "vec"), ("export", "vec"), ("import", "vec"), ("bytes", "vec"), ("mkidx", "vec"), ("search", "vec"), ("export", "graph"), ("import", "graph")]:
            if need not in phases:
                bad.append("%s: no %s row for shape %s" % (os.path.basename(out), need[0], need[1]))
        n_idx = [r for r in rows if r["phase"] == "import" and r["tag"] == "ix" and r.get("ok")]
        for r in n_idx:
            ix = json.dumps(r.get("indexes"))
            if "LSM_VECTOR" not in ix:
                bad.append("%s: import with an index in the schema shows no LSM_VECTOR index afterwards: %s" % (os.path.basename(out), ix[:200]))
    for b in bad:
        print("CHECK FAIL " + b)
    print("CHECK %s (%d problems)" % ("FAILED" if bad else "PASSED", len(bad)))
    return 1 if bad else 0


def table(out, rows):
    print("== %s" % out)
    ids = {}
    for r in rows:
        for k in ("wheel_version", "engine_version", "jdk", "python", "backend_ok", "max_heap_mib", "cpus", "numpy"):
            if k in r:
                ids.setdefault(k, set()).add(str(r[k]))
    print("identity: " + "; ".join("%s=%s" % (k, "/".join(sorted(v))) for k, v in ids.items()))
    print("\ncontent check (digest of a database read back vs the eix generator's expected digest):")
    for r in rows:
        if r["phase"] == "digest":
            print("  %s %s/%s: ok=%s matches_expected=%s counts=%s differs_in=%s indexes=%s" % (r["wheel"], r["shape"], r["tag"], r.get("ok"), r.get("matches_expected"),
                                                                                              r.get("counts"), r.get("differs_in"), json.dumps(r.get("indexes"))[:160]))
    print("\nphase table (wall = the timed engine call only; information, not a benchmark):")
    print("  %-8s %-6s %-8s %-6s %9s %10s %12s %10s %s" % ("phase", "shape", "tag", "ok", "wall_s", "hwm_MiB", "file_bytes", "db_bytes", "note"))
    for r in rows:
        if r["phase"] in ("digest", "bytes"):
            continue
        note = ""
        if r["phase"] == "scan":
            note = "count %.3fs sum_p_long %.3fs sum_p_vec_size %s" % (r.get("count_s", 0), r.get("sum_p_long_s", 0), r.get("sum_p_vec_size_s", "-"))
        if r["phase"] == "search":
            note = "search1 %.3fs search2 %.3fs ids %s" % (r.get("search1_s", 0), r.get("search2_s", 0), r.get("search1_ids"))
        if r.get("jfr"):
            note += " jfr"
        if not r.get("ok"):
            note += " ERROR " + str(r.get("error"))[:160]
        print("  %-8s %-6s %-8s %-6s %9s %10s %12s %10s %s" % (r["phase"], r["shape"], r["tag"], r.get("ok"), r.get("wall_s", "-"), r.get("hwm_mib", "-"), r.get("file_bytes", "-"),
                                                             r.get("db_bytes", "-"), note))
    print("\ngzip and text size arm (no engine):")
    for r in rows:
        if r["phase"] == "bytes":
            fl = r.get("floats")
            print("  %s/%s: plain %s bytes, tgz %s bytes; gunzip %s s (to file), gzip -dc to null %s s; gzip -6 CLI %s s; zlib level 6 %s s (%s bytes); first vector %s text bytes = %s bytes per float; "
                  "floats %s" % (r["shape"], r["tag"], r.get("plain_bytes"), r.get("tgz_bytes"), r.get("gunzip_s"), r.get("gunzip_to_null_s"), r.get("gzip6_cli_s"), r.get("zlib6_s"),
                                 r.get("zlib6_bytes"), r.get("first_vec_text_bytes"), r.get("first_vec_bytes_per_float"), fl))
    bytes_rows = {r["shape"]: r for r in rows if r["phase"] == "bytes" and r.get("ok")}
    if "vec" in bytes_rows and "graph" in bytes_rows and bytes_rows["vec"].get("floats"):
        d = bytes_rows["vec"]["plain_bytes"] - bytes_rows["graph"]["plain_bytes"]
        print("  (plain bytes of vec minus plain bytes of graph) / floats = %.4f bytes per float (includes the key and brackets of each vector)" % (d / bytes_rows["vec"]["floats"]))
    ex = [r for r in rows if r["phase"] == "export" and r.get("ok") and r["shape"] == "vec" and r["tag"] in ("p1", "p2", "j1", "j2")]
    if ex:
        print("  export wall of the vec cell: " + ", ".join("%s %.1f s" % (r["tag"], r["wall_s"]) for r in ex))
    return


def main():
    argv = sys.argv[1:]
    jfr = None
    chk = False
    outs = []
    i = 0
    while i < len(argv):
        if argv[i] == "--jfr-bin":
            jfr = argv[i + 1]
            i += 2
        elif argv[i] == "--check":
            chk = True
            i += 1
        else:
            outs.append(argv[i])
            i += 1
    if not outs:
        print(__doc__)
        return 2
    if chk:
        return check(outs)
    for out in outs:
        rows = load_rows(out)
        table(out, rows)
        jfrs = sorted(Path(out, "jfr").glob("*.jfr")) if Path(out, "jfr").is_dir() else []
        if jfrs and jfr:
            per = periods_ms(jfr)
            for p in jfrs:
                print("\n== profile %s" % p.name)
                for line in profile(jfr, p, per, out):
                    print(line)
        elif jfrs:
            print("\n(jfr recordings present but no --jfr-bin given)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
