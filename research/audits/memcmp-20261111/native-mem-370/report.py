"""Generate every table and every number of the comment from the raw files in raw/ and the saved sources in src/. Writes tables/*.md and facts.json.

usage (needs the post2 wheel only to find the library for the binary string check):
  uv run --no-project --python 3.12 --with arcadedb==26.11.1.post2 python -I report.py
"""
import importlib.util
import json
import mmap
import os
import re
import statistics

D = "$BUILD_SCRATCH/native-mem-370"
PAGE_MIB = 4 / 1024
os.makedirs(D + "/tables", exist_ok=True)
facts = {}


def jl(p):
    return [json.loads(x) for x in open(p) if x.strip().startswith("{")]


def med(xs):
    return statistics.median(xs)


def rng(xs, nd=1):
    return "%.*f (%.*f to %.*f)" % (nd, round(med(xs), nd) + 0.0, nd, round(min(xs), nd) + 0.0, nd, round(max(xs), nd) + 0.0)


def table(path, header, rows, text=False):
    with open(path, "w") as f:
        f.write("| " + " | ".join(header) + " |\n|" + "|".join("---" if (i == 0 or text) else "---:" for i in range(len(header))) + "|\n")
        for r in rows:
            f.write("| " + " | ".join(str(c) for c in r) + " |\n")


mem = jl(D + "/raw/memcmp.jsonl")
sm = jl(D + "/raw/smaps.jsonl")
cum = [r for r in sm if r["mode"] == "cum"]
dlt = [r for r in sm if r["mode"] == "delta"]
facts["n_runs"] = {"memcmp": len(mem), "smaps_cum": len(cum), "smaps_delta": len(dlt)}

# ---------- process-level table (item 2) ----------
ARMS = [("python", "bare Python 3.12"), ("arcadedb-native-26.11.1.post2", "`arcadedb==26.11.1.post2` (native, control)"),
        ("arcadedb-native-26.11.1", "`arcadedb==26.11.1` (native, previous stable release)"),
        ("arcadedb-native-26.12.1.dev2", "`arcadedb==26.12.1.dev2` (native, dev release of 2026-11-07)"),
        ("arcadedb-jvm-26.11.1.post2", "`arcadedb-jvm==26.11.1.post2` (JVM through JPype)")]


def runs(arm, which=("r1", "r2", "r3")):
    return [r for r in mem if r["engine"] == arm and r["run"] in which]


base = med([r["after"]["VmHWM"] / 1024 for r in runs("python")])
rows, pf = [], {}
for arm, label in ARMS:
    rs = runs(arm)
    assert len(rs) == 3 and all(r["rows"] in (0, 1000) for r in rs), arm
    w0 = runs(arm, ("w0",))[0]["after"]["VmHWM"] / 1024
    peak = [r["after"]["VmHWM"] / 1024 for r in rs]
    over = [p - base for p in peak]
    an = [r["after"]["RssAnon"] / 1024 for r in rs]
    fb = [r["after"]["RssFile"] / 1024 for r in rs]
    ls = {l.split()[0]: int(l.split()[1]) for l in open(D + "/raw/libsizes.txt") if l.strip()}
    lib_mib = {"arcadedb-native-26.11.1.post2": ls["26.11.1.post2"], "arcadedb-native-26.11.1": ls["26.11.1"], "arcadedb-native-26.12.1.dev2": ls["26.12.1.dev2"]}.get(arm)
    rows.append((label, "%.1f" % (lib_mib / 1048576) if lib_mib else "", rng(peak), rng(over), rng(an), rng(fb), "%.1f" % w0))
    pf[arm] = {"peak_med": med(peak), "peak_min": min(peak), "peak_max": max(peak), "over_med": med(over), "anon_med": med(an), "file_med": med(fb), "w0": w0, "lib_mib": lib_mib / 1048576 if lib_mib else None}
table(D + "/tables/t_process.md", ["engine", "`libarcadedb.so` on disk, MiB", "peak resident, MiB (median, min to max of 3)", "over a bare Python process, MiB", "after the work: anonymous, MiB", "after the work: file-backed, MiB",
                                   "first (warm-up) run, peak MiB"], rows)
facts["proc"] = pf
facts["python_peak_med"] = base

# ---------- library by ELF section (item 1) ----------
CK = ["import", "isolate", "create", "work"]
elf = cum[0]["elf_sections"]
alloc = [s for s in elf if s["flags"] & 2 and s["size"] > 0]
alloc.sort(key=lambda s: (s["offset"], s["addr"]))
disk = {s["name"]: (0 if s["type"] == 8 else s["size"]) for s in alloc}
facts["lib_file_bytes"] = cum[0]["lib_bytes"]
facts["has_symtab"] = any(s["name"] == ".symtab" for s in elf)


def sec_pages(run, ck, kind="present"):
    sn = [s for s in run["snaps"] if s["label"] == ck][0]
    return {k: v[kind] for k, v in sn.get("lib_sections", {}).items()}


P = {ck: {} for ck in CK}
PA = {}
for ck in CK:
    names = set()
    for r in cum:
        names |= set(sec_pages(r, ck))
    for n in names:
        P[ck][n] = med([sec_pages(r, ck).get(n, 0) for r in cum])
for n in set().union(*[set(sec_pages(r, "work", "anon")) for r in cum]):
    PA[n] = med([sec_pages(r, "work", "anon").get(n, 0) for r in cum])
names_all = [s["name"] for s in alloc] + ["(gap)"]
shown, lump = [], []
for n in names_all:
    big = disk.get(n, 0) >= 65536 or any(P[ck].get(n, 0) >= 16 for ck in CK)
    (shown if big else lump).append(n)
rows = []


def rowfor(label, ns, dsk):
    vals = [sum(P[ck].get(n, 0) for n in ns) * PAGE_MIB for ck in CK]
    anon = sum(PA.get(n, 0) for n in ns) * PAGE_MIB
    return (label, "%.2f" % (dsk / 1048576), *["%.2f" % v for v in vals], "%.2f" % anon), vals


tot = [0.0] * 4
for n in shown:
    r, v = rowfor("`%s`" % n if n != "(gap)" else "alignment gaps between sections", [n], disk.get(n, 0))
    rows.append(r)
    tot = [a + b for a, b in zip(tot, v)]
if lump:
    r, v = rowfor("%d other small sections (%s)" % (len(lump), ", ".join(n for n in lump if n != "(gap)")), lump, sum(disk.get(n, 0) for n in lump))
    rows.append(r)
    tot = [a + b for a, b in zip(tot, v)]
rows.append(("**all pages of the library** (the file is %.1f MiB)" % (facts["lib_file_bytes"] / 1048576), "%.2f" % (facts["lib_file_bytes"] / 1048576), *["%.2f" % t for t in tot],
             "%.2f" % (sum(PA.values()) * PAGE_MIB)))
xs = []
for ck in CK:
    xs.append("%.2f" % (med([sum(m["Rss"] for m in [s for s in r["snaps"] if s["label"] == ck][0].get("lib_mappings", [])) for r in cum]) / 1024))
rows.append(("cross-check: `Rss` summed over the library's mappings in `smaps`", "", *xs, ""))
table(D + "/tables/t_sections.md", ["ELF section", "size on disk, MiB", "resident after `import arcadedb`, MiB", "after the library and isolate load, MiB", "after `create_database`, MiB",
                                    "after the workload, MiB", "of which private copies (copy-on-write) after the workload, MiB"], rows)
facts["lib_resident_work_mib"] = tot[3]
facts["sections_work_mib"] = {n: P["work"].get(n, 0) * PAGE_MIB for n in names_all}
facts["sections_create_mib"] = {n: P["create"].get(n, 0) * PAGE_MIB for n in names_all}
facts["sections_isolate_mib"] = {n: P["isolate"].get(n, 0) * PAGE_MIB for n in names_all}
facts["sections_disk_mib"] = {n: disk.get(n, 0) / 1048576 for n in names_all}
facts["lib_anon_work_mib"] = sum(PA.values()) * PAGE_MIB

# ---------- mappings at the end of the workload, windows ----------


def key(m):
    return (m["file_offset"] if m["file_offset"] is not None else -1, m["perms"], m["size_kb"])


def wins(m):
    sp = int(m["start"], 16) // 4096
    g = {}
    for i, b in enumerate(m["bits"]):
        e = g.setdefault((sp + i) // 16, [0, 0])
        e[1] += 1
        e[0] += b == "1"
    nw = sum(1 for a, n in g.values() if a)
    full = sum(1 for a, n in g.values() if n == 16 and a == 16)
    inf = sum(a for a, n in g.values() if n == 16 and a == 16)
    return nw, full, inf


def snap_of(run, ck):
    return [s for s in run["snaps"] if s["label"] == ck][0]


keys = [key(m) for m in snap_of(cum[0], "work")["lib_mappings"]]
lab = {}
for m in snap_of(cum[0], "work")["lib_mappings"]:
    top = sorted(m["sections"].items(), key=lambda kv: -kv[1])
    nm = top[0][0] if m["name"] == "lib" else ".bss (anonymous tail)"
    lab[key(m)] = "`%s` %s%s" % (m["perms"], nm, (" at %.1f MiB" % (m["file_offset"] / 1048576)) if m["file_offset"] else "")


def mget(run, ck, k):
    for m in snap_of(run, ck).get("lib_mappings", []):
        if key(m) == k:
            return m
    return None


rows = []
agg = {"text_full_share": None}
for k in keys:
    ms = [mget(r, "work", k) for r in cum]
    if med([m["Rss"] for m in ms]) == 0 and med([m["size_kb"] for m in ms]) < 1024:
        continue
    w = [wins(m) for m in ms]
    pres = med([m["pagemap_present"] for m in ms])
    rows.append((lab[k], "%.1f" % (ms[0]["size_kb"] / 1024), "%.2f" % (med([m["Rss"] for m in ms]) / 1024), "%.2f" % (med([m["Anonymous"] for m in ms]) / 1024),
                 "%.2f" % (med([m["Referenced"] for m in ms]) / 1024), "%d" % pres, "%d" % med([x[0] for x in w]), "%d" % med([x[1] for x in w]),
                 "%.0f%%" % (100 * med([x[2] for x in w]) / pres if pres else 0)))
    if ".text" in lab[k]:
        agg["text_pages"] = pres
        agg["text_windows"] = med([x[0] for x in w])
        agg["text_full_windows"] = med([x[1] for x in w])
        agg["text_pages_in_full"] = med([x[2] for x in w])
table(D + "/tables/t_mappings.md", ["mapping (permissions, ELF section, file offset)", "size, MiB", "`Rss`, MiB", "`Anonymous`, MiB", "`Referenced`, MiB",
                                    "present pages (pagemap)", "64 KiB windows with a present page", "windows fully present", "present pages inside fully present windows"], rows)
facts["text_windows"] = agg
facts["lib_ro_resident_mib"] = med([sum(m["Rss"] for m in snap_of(r, "work")["lib_mappings"] if m["perms"] in ("r--p", "r-xp")) for r in cum]) / 1024
facts["referenced_equals_rss_cum"] = all(m["Referenced"] == m["Rss"] for r in cum for ck in CK for m in snap_of(r, ck).get("lib_mappings", []))
# whole library: windows
tw = [[wins(m) for m in snap_of(r, "work")["lib_mappings"] if m["name"] == "lib"] for r in cum]
facts["lib_windows_present"] = med([sum(x[0] for x in w) for w in tw])
facts["lib_windows_full"] = med([sum(x[1] for x in w) for w in tw])
facts["lib_pages_present"] = med([sum(m["pagemap_present"] for m in snap_of(r, "work")["lib_mappings"]) for r in cum])
facts["lib_pages_in_full_windows"] = med([sum(x[2] for x in w) for w in tw])

# ---------- phases: Rss gained (cum) and Referenced in the phase (delta) ----------
PH = [("import", "isolate", "load"), ("isolate", "create", "create"), ("create", "work", "workload")]
rows = []
for k in keys:
    row = [lab[k]]
    anyv = 0
    for a, b, nm in PH:
        gain = med([(mget(r, b, k) or {"Rss": 0})["Rss"] - (mget(r, a, k) or {"Rss": 0})["Rss"] for r in cum])
        ref = med([(mget(r, b, k) or {"Referenced": 0})["Referenced"] for r in dlt])
        anyv += abs(gain) + ref
        row += ["%.2f" % (gain / 1024), "%.2f" % (ref / 1024)]
    if anyv:
        rows.append(tuple(row))
sums = ["**all mappings**"]
for a, b, nm in PH:
    sums += ["%.2f" % (med([sum(m["Rss"] for m in snap_of(r, b)["lib_mappings"]) - sum(m["Rss"] for m in snap_of(r, a).get("lib_mappings", [])) for r in cum]) / 1024),
             "%.2f" % (med([sum(m["Referenced"] for m in snap_of(r, b)["lib_mappings"]) for r in dlt]) / 1024)]
rows.append(tuple(sums))
facts["phase_sums"] = {PH[i][2]: (sums[1 + 2 * i], sums[2 + 2 * i]) for i in range(3)}
table(D + "/tables/t_phases.md", ["mapping", "load: resident gained, MiB", "load: referenced in the phase, MiB", "create: resident gained, MiB", "create: referenced in the phase, MiB",
                                  "workload: resident gained, MiB", "workload: referenced in the phase, MiB"], rows)

# ---------- process-level by checkpoint, and by mapping name ----------
rows = []
for ck in ["start", "import", "isolate", "create", "work"]:
    an = med([snap_of(r, ck)["status"]["RssAnon"] for r in cum]) / 1024
    fl = med([snap_of(r, ck)["status"]["RssFile"] for r in cum]) / 1024
    lp = med([sum(m["pagemap_present"] for m in snap_of(r, ck).get("lib_mappings", [])) for r in cum]) * PAGE_MIB
    rows.append(({"start": "interpreter started", "import": "after `import arcadedb`", "isolate": "after the library and isolate load", "create": "after `create_database`", "work": "after the workload"}[ck],
                 "%.1f" % (an + fl), "%.1f" % an, "%.1f" % fl, "%.1f" % lp))
    facts.setdefault("ck", {})[ck] = {"anon": an, "file": fl, "total": an + fl, "lib": lp}
table(D + "/tables/t_checkpoints.md", ["checkpoint (native `26.11.1.post2`, median of 3)", "resident total, MiB", "anonymous, MiB", "file-backed, MiB", "of which `libarcadedb.so` pages, MiB"], rows)
grp = {}
for r in cum:
    for g, v in snap_of(r, "work")["groups"].items():
        grp.setdefault(g, []).append(v["Rss"])
top = sorted(((med(v), g) for g, v in grp.items() if len(v) == len(cum)), reverse=True)[:8]
table(D + "/tables/t_groups.md", ["mapping (end of the workload)", "resident, MiB"], [("`%s`" % g if g != "anonymous" else "anonymous memory", "%.1f" % (m / 1024)) for m, g in top])
facts["groups_top"] = [(g, m / 1024) for m, g in top]
ta = []
for r in cum:
    ta.append([(a["size_kb"], a["Rss"]) for a in snap_of(r, "work")["top_anon"]])
facts["top_anon_run1_size_rss_kb"] = ta[0]
imp = snap_of(cum[0], "import")
facts["import_module_count"] = imp["module_count"]
facts["import_modules"] = imp["modules"]

# ---------- JVM options in effect ----------
j = json.load(open(D + "/raw/jvmprobe.json"))
home = re.compile(r"/home/[^/ =]+")
args = [home.sub("<home>", a) for a in j["input_arguments"]]
assert [home.sub("<home>", a) for a in j["jvm_config_python_side"]] == args, "python-side and JVM-side argument lists differ"
vo = j["vm_options"]
rows = [("JVM", "%s, %s (the JRE bundled in the wheel)" % (j["java_vm_name"], j["java_version"])),
        ("collector", "G1 (`UseG1GC=%s`, `UseSerialGC=%s`; MXBeans: %s)" % (vo["UseG1GC"], vo["UseSerialGC"], ", ".join(j["gc"]))),
        ("maximum heap", "`-XX:MaxRAMPercentage=50` added by the wheel; `MaxHeapSize` = %.0f MiB on this host (half of its %.0f GiB of RAM)" % (int(vo["MaxHeapSize"]) / 1048576, 2 * int(vo["MaxHeapSize"]) / 1073741824)),
        ("initial heap", "no `-Xms`; `InitialHeapSize` = %.0f MiB (JVM default, 1/64 of RAM); `Runtime.totalMemory()` = %.0f MiB when probed" % (int(vo["InitialHeapSize"]) / 1048576, j["total_memory_mib"])),
        ("object headers", "`-XX:+UseCompactObjectHeaders` added by the wheel (`UseCompactObjectHeaders=%s`)" % vo["UseCompactObjectHeaders"]),
        ("compressed oops / class pointers", "%s / %s" % (vo["UseCompressedOops"], vo["UseCompressedClassPointers"])),
        ("G1 region size", "%.0f MiB" % (int(vo["G1HeapRegionSize"]) / 1048576)),
        ("code cache, compiler threads", "`ReservedCodeCacheSize` = %.0f MiB, `CICompilerCount` = %s, tiered up to level %s" % (int(vo["ReservedCodeCacheSize"]) / 1048576, vo["CICompilerCount"], vo["TieredStopAtLevel"])),
        ("AOT cache", "off: `AOTCache` is empty in the running JVM (the wheel enables it only with `ARCADEDB_AOT` or `aot=True`, default off)"),
        ("class-data sharing", "the bundled JRE ships `%s` (%.1f MiB) in `lib/server`; the JVM uses its default archive unless `-Xshare:off` (not verified in this run)" % (open(D + "/raw/jre-cds.txt").read().split()[0], int(open(D + "/raw/jre-cds.txt").read().split()[1]) / 1048576)),
        ("JVM threads when probed", str(j["threads"])),
        ("cores seen", str(j["available_processors"]))]
table(D + "/tables/t_jvm_options.md", ["JVM setting in effect", "value"], rows, text=True)
open(D + "/tables/jvm_args.txt", "w").write("\n".join(args) + "\n")
facts["jvm"] = {"args": args, "max_heap_mib": int(vo["MaxHeapSize"]) / 1048576, "initial_heap_mib": int(vo["InitialHeapSize"]) / 1048576, "total_memory_mib": j["total_memory_mib"]}

# ---------- native build facts, each extracted from the saved sources ----------
S = {n: open(D + "/src/" + n).read() for n in ("build-image.sh", "native-image.properties", "pom.xml", "wheel-lib.py", "wheel-build-info.py", "select_native_matrix.py")}
meta = json.load(open(D + "/src/reachability-metadata.json"))
allsrc = "\n".join(S.values())


def grab(name, pat):
    m = re.search(pat, S[name], re.M)
    assert m, (name, pat)
    return m.group(1)


for absent in (r"--gc[= ]", r"-R:", r"MaxHeapSize", r"MinHeapSize", r"-Xmx64", r"-H:\+?(Spawn|Heap|Image)", r"quickBuild", r"enable-sbom", r"-pgo", r"--pgo"):
    assert not re.search(absent, allsrc.replace("MaximumHeapSizePercent", "")), absent  # none of these is set anywhere in the build or the loader
incl = sorted({m.group(1) for line in S["pom.xml"].splitlines() if "<exclusion>" not in line for m in [re.search(r"<artifactId>(arcadedb-[a-z-]+)</artifactId>", line)] if m} - {"arcadedb-native-lib"})
excl = sorted({m.group(1) + ":" + m.group(2) for line in S["pom.xml"].splitlines() if "<exclusion>" in line for m in [re.search(r"<groupId>([^<]+)</groupId><artifactId>([^<]+)</artifactId>", line)] if m})
init_b = re.findall(r"--initialize-at-build-time=([^<]+)<", S["pom.xml"])
ni_opts = grab("build-image.sh", r'^export NATIVE_IMAGE_OPTIONS="([^"]+)"')
rows = [
    ("optimization level", "`%s`" % grab("build-image.sh", r"-Dnative\.opt=(-O[0-3sb])"), "`build-image.sh` passes it; the `pom.xml` default is `%s`" % grab("pom.xml", r"<native\.opt>([^<]+)<")),
    ("target CPU", "`-march=%s`" % grab("build-image.sh", r'MARCH=\$\{MARCH:-(\w+)\}'), "`build-image.sh` (baseline x86-64); the wheel records `%s`" % grab("wheel-build-info.py", r"NATIVE_IMAGE = \"([^\"]+)\"")),
    ("garbage collector", "no `--gc=` option anywhere", "GraalVM CE then uses its default collector, the generational one (`GC(0) Pause Incremental GC` appears in the PrintGC log of the `-Xmx64m` run in section 1)"),
    ("heap limits at build time", "no `-R:` option, no `MaxHeapSize` or `MinHeapSize`", "searched `pom.xml`, `build-image.sh`, `native-image.properties`, the wheel loader"),
    ("maximum heap at run time", "`-XX:MaximumHeapSizePercent=%s`" % grab("wheel-lib.py", r"^HEAP_PERCENT = (\d+)"), "added by the wheel loader unless the user gives `-Xmx`, `-XX:MaximumHeapSizePercent=` or `-XX:MaxRAM=`"),
    ("other isolate arguments", "log directory and logging config only", "`ARCADEDB_NATIVE_ISOLATE_ARGS` is appended in front (`-Xmx64m` of the issue's last row came this way)"),
    ("image kind", "shared library (`<sharedLibrary>%s</sharedLibrary>`)" % grab("pom.xml", r"<sharedLibrary>(\w+)</sharedLibrary>"), "`native-maven-plugin` %s, `--no-fallback`" % grab("pom.xml", r"<native-maven-plugin\.version>([^<]+)<")),
    ("builder options (Linux x86-64 release build)", "`%s`" % ni_opts.replace("$XMX", grab("select_native_matrix.py", r'manylinux_2_28_x86_64",\s+"xmx": "(\w+)"')).replace("$MARCH", grab("build-image.sh", r'MARCH=\$\{MARCH:-(\w+)\}')).replace("${NI_EXTRA:+ $NI_EXTRA}", grab("select_native_matrix.py", r'manylinux_2_28_x86_64",\s+"xmx": "\w+",\s+"ni_extra": "([^"]*)"')),
     "`NATIVE_IMAGE_OPTIONS` in `build-image.sh` with the values of the Linux x86-64 entry of `select_native_matrix.py` (`NI_EXTRA` is empty there); `-J-Xmx` is the builder's heap, not the library's"),
    ("vector API", "`--add-modules=%s`, `-H:-VectorAPISupport`" % grab("pom.xml", r"--add-modules=([\w.]+)"), "jvector scalar provider; Highway library shipped beside the image"),
    ("initialized at build time", "`%s`" % "`, `".join(x.replace(",", ", ") for x in init_b), "`pom.xml`; everything else follows the GraalVM default"),
    ("initialized at run time", "`%s`" % grab("pom.xml", r"--initialize-at-run-time=([^<]+)<"), "`pom.xml`"),
    ("force-inlined methods", "%d jvector methods (`-H:PriorityForceInline`)" % len(grab("native-image.properties", r"-H:PriorityForceInline=(\S+)").split(",")), "`native-image.properties`; resource bundle `XMLMessages` included"),
    ("reachability metadata", "%d reflection entries, %d resource entries, %d bundles" % (len(meta.get("reflection", [])), len(meta.get("resources", [])), len(meta.get("bundles", []))), "`reachability-metadata.json` (%d bytes); `-H:IncludeResources=.*` is not used" % os.path.getsize(D + "/src/reachability-metadata.json")),
    ("URL protocols", "`%s`" % grab("pom.xml", r"--enable-url-protocols=([\w,]+)"), "`pom.xml`"),
    ("engine modules in the image", "%d: %s" % (len(incl), ", ".join("`%s`" % x for x in incl)), "`pom.xml` dependencies (plus jvector 4.0.2, jboss-threads, smallrye-common, slf4j-jdk14)"),
    ("engine modules left out", "%d artifacts excluded: %s" % (len(excl), ", ".join("`%s`" % x for x in excl if x != "*")[:0] or "see list"), "`pom.xml` exclusions on every engine module"),
    ("symbols", "no `.symtab` section in the shipped library" if not facts["has_symtab"] else "`.symtab` present", "section headers of the shipped `libarcadedb.so`"),
]
excl_named = sorted(set(excl))
rows[-2] = ("engine modules left out", "%s" % ", ".join("`%s`" % x for x in excl_named), "`pom.xml` exclusions on every engine module (artifact ids; `*` = whole group)")
table(D + "/tables/t_build.md", ["option", "set today to", "where"], rows, text=True)
facts["build"] = {"included_modules": incl, "excluded": excl_named, "init_build": init_b, "reflection_entries": len(meta.get("reflection", [])), "resources": len(meta.get("resources", [])), "bundles": len(meta.get("bundles", []))}

# ---------- the previous native release, same probe ----------
prev = jl(D + "/raw/smaps-26.11.1.jsonl")
assert len(prev) == 3 and all(r["rows"] == 1000 for r in prev)
pel = {s["name"]: s for s in prev[0]["elf_sections"]}
rows = []
fp = {}
for n in shown:
    a = med([sec_pages(r, "work").get(n, 0) for r in prev]) * PAGE_MIB
    b = P["work"].get(n, 0) * PAGE_MIB
    d_prev = (0 if pel[n]["type"] == 8 else pel[n]["size"]) if n in pel else 0
    rows.append(("`%s`" % n if n != "(gap)" else "alignment gaps", "%.2f" % (d_prev / 1048576), "%.2f" % a, "%.2f" % (disk.get(n, 0) / 1048576), "%.2f" % b, "%+.2f" % (b - a)))
    fp[n] = (a, b)
ta_ = sum(sum(sec_pages(r, "work").values()) for r in prev) / len(prev) * PAGE_MIB
rows.append(("**all pages of the library**", "%.2f" % (prev[0]["lib_bytes"] / 1048576), "%.2f" % med([sum(sec_pages(r, "work").values()) * PAGE_MIB for r in prev]), "%.2f" % (facts["lib_file_bytes"] / 1048576), "%.2f" % tot[3],
             "%+.2f" % (tot[3] - med([sum(sec_pages(r, "work").values()) * PAGE_MIB for r in prev]))))
table(D + "/tables/t_prev.md", ["ELF section", "`26.11.1`: size on disk, MiB", "`26.11.1`: resident after the workload, MiB", "`26.11.1.post2`: size on disk, MiB", "`26.11.1.post2`: resident after the workload, MiB", "difference, MiB"], rows)
facts["prev_vs_post2"] = fp
facts["prev_lib_resident_mib"] = med([sum(sec_pages(r, "work").values()) * PAGE_MIB for r in prev])
facts["prev_ck"] = {ck: (med([snap_of(r, ck)["status"]["RssAnon"] for r in prev]) / 1024, med([snap_of(r, ck)["status"]["RssFile"] for r in prev]) / 1024) for ck in ["import", "isolate", "create", "work"]}

# ---------- anonymous mappings by checkpoint, GC log runs ----------
rows = []
for ck in ["isolate", "create", "work"]:
    t3 = [snap_of(r, ck)["top_anon"][:3] for r in cum]
    rows.append((ck, ", ".join("%.1f (%.1f)" % (med([t[i]["size_kb"] for t in t3]) / 1024, med([t[i]["Rss"] for t in t3]) / 1024) for i in range(3))))
table(D + "/tables/t_anon.md", ["checkpoint", "three largest anonymous mappings: size (resident), MiB"], rows, text=True)
facts["gc_default_stderr"] = open(D + "/raw/printgc.err").read().strip()
facts["gc_xmx64m_stderr"] = open(D + "/raw/printgc-xmx64m.err").read().strip()
g1, g2 = json.loads(open(D + "/raw/printgc.json").read()), json.loads(open(D + "/raw/printgc-xmx64m.json").read())
facts["gc_runs"] = {"default_anon_mib": g1["after"]["RssAnon"] / 1024, "xmx64m_anon_mib": g2["after"]["RssAnon"] / 1024, "default_peak_mib": g1["after"]["VmHWM"] / 1024, "xmx64m_peak_mib": g2["after"]["VmHWM"] / 1024}

# ---------- what is inside the binary: collector and runtime options ----------
spec = importlib.util.find_spec("arcadedb")
libp = os.path.join(spec.submodule_search_locations[0], "_native", "libarcadedb.so")
with open(libp, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
    cnt = {}
    for needle in (b"com.oracle.svm.core.genscavenge", b"genscavenge.", b"EpsilonGC", b"epsilon", b"MaximumHeapSizePercent", b"MaximumYoungGenerationSizePercent", b"MinHeapSize", b"ParallelGC", b"UseSerialGC", b"G1"):
        cnt[needle.decode()] = mm.find(needle) >= 0
facts["binary_strings"] = cnt
json.dump(facts, open(D + "/facts.json", "w"), indent=1, default=str)
print(json.dumps(facts, indent=1, default=str))
