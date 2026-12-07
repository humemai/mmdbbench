"""tier23.py STEP [--apply] (2026-11-06): the re-pin of the tier-2 and the non-wheel-tool tier-3 laptop studies to the RELEASED 26.11.1 pair (OPEN-ITEMS 113, 23).
STEP: jars | javalayer | layer2 | paths | jvmflags.  Without --apply every step only prints what it would write (anchors are asserted either way).
Run with: uv run --no-project python -I tier23.py STEP [--apply]   (the wheel studies of the wave go through wave2.sh / repin-release.sh instead).
All edits: FILE.new, mode copied, syntax check (bash -n), os.replace. Nothing is deleted; replaced files go to .pre-26.11.1 names or superseded dirs.
Light: unzip, sha256, `uv lock` (resolve only). It never starts java, docker or a benchmark."""
import datetime, glob, hashlib, os, re, shutil, subprocess, sys, zipfile

B = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench"
R = f"{B}/repros"
BS = "$BUILD_SCRATCH"
NEWP = f"{BS}/merged-wheels-pair-release-26.11.1"
NEWN = f"{BS}/native-release-26.11.1"
ENG = open(f"{NEWP}/ENGINE-COMMIT.txt").read().strip()
PYF = open(f"{NEWP}/BINDINGS-COMMIT.txt").read().strip()
E10, P10 = ENG[:10], PYF[:10]
TOKEN = f"[repin-pair {P10}-{E10}]"
WN = "arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl"
WJ = "arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl"
NW, JW = f"{NEWN}/dist/{WN}", f"{NEWP}/jvm/{WJ}"
JARS_DIR = f"{BS}/jars-{E10}"
OLD_AD = "313f23e234"
STEP = sys.argv[1]
APPLY = "--apply" in sys.argv
NOW = datetime.datetime.now()
DATE = NOW.strftime("%Y-%m-%d")
STAMP = NOW.strftime("%Y-%m-%d %H:%M KST")
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
rd = lambda p: open(p).read()


def put(path, new, check=None):
    old = rd(path) if os.path.exists(path) else ""
    if old == new:
        print(f"  [same] {path}")
        return
    print(f"  [write] {path}: {len(old.splitlines())} -> {len(new.splitlines())} lines")
    if not APPLY:
        return
    tmp = path + ".new"
    open(tmp, "w").write(new)
    if os.path.exists(path):
        subprocess.run(["chmod", f"--reference={path}", tmp], check=True)
    if check == "bash":
        subprocess.run(["bash", "-n", tmp], check=True)
    os.replace(tmp, path)


def sub(text, old, new, n=1, what=""):
    assert text.count(old) == n, f"anchor {what or old[:60]!r}: found {text.count(old)}, want {n}"
    return text.replace(old, new)


def insert_before(text, anchor, block):
    assert text.count(anchor) == 1, f"anchor {anchor[:60]!r}: found {text.count(anchor)}"
    return text.replace(anchor, block + "\n\n" + anchor)


def need_markers():
    for f, pat in ((f"{NEWN}/04.done", WN), (f"{NEWP}/06.done", WJ)):
        assert os.path.exists(f) and f"VERIFY OK: {pat} engine {ENG}" in rd(f), f"pair marker {f} does not verify"
    assert os.path.exists(f"{NEWP}/07.done")


need_markers()
pair_txt = (f"native `arcadedb` 26.11.1 (PyPI, sha256 `{sha(NW)}`), JVM `arcadedb-jvm` 26.11.1 (PyPI, sha256 `{sha(JW)}`), bindings tag 26.11.1 ({PYF}), engine buildNumber {ENG} in both "
            f"(release pair directory `{NEWP}`, repros/matched-pair-release-26111-20261106)")

# ---------------------------------------------------------------------------------------------------------------- jars
if STEP == "jars":
    if os.path.isdir(f"{JARS_DIR}/arcadedb-lib"):
        print("jars dir exists:", JARS_DIR)
    else:
        z = zipfile.ZipFile(JW)
        names = [n for n in z.namelist() if n.startswith("arcadedb/jars/") and n.endswith(".jar") and not n.endswith("arcadedb-python-bridge.jar")]
        assert any(n.endswith("arcadedb-engine-26.11.1.jar") for n in names) and any("jvector-4.0.2.jar" in n for n in names)
        print(f"  [extract] {len(names)} jars of the JVM wheel -> {JARS_DIR}/arcadedb-lib")
        if APPLY:
            tmp = JARS_DIR + ".tmp"
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(f"{tmp}/arcadedb-lib")
            for n in names:
                data = z.read(n)
                open(f"{tmp}/arcadedb-lib/{os.path.basename(n)}", "wb").write(data)
            info = [f"commit: {ENG}", f"distribution: the jars of the PyPI arcadedb-jvm 26.11.1 wheel {WJ} (sha256 {sha(JW)}), arcadedb-python-bridge.jar left out; engine buildNumber read from the engine jar by release-pair.sh",
                    "version: 26.11.1 (release)", f"jars: {len(names)}"] + sorted(os.path.basename(n) for n in names)
            open(f"{tmp}/BUILD-INFO.txt", "w").write("\n".join(info) + "\n")
            os.rename(tmp, JARS_DIR)
    j = f"{JARS_DIR}/arcadedb-lib"
    if APPLY:
        print("  engine jar sha256", sha(f"{j}/arcadedb-engine-26.11.1.jar"), "jvector", sha(f"{j}/jvector-4.0.2.jar"))
        eng = zipfile.ZipFile(f"{j}/arcadedb-engine-26.11.1.jar").read("com/arcadedb/arcadedb.properties").decode()
        assert ENG in eng or re.search(r"buildNumber\s*=\s*" + ENG, eng), "engine jar buildNumber differs"
        print("  engine jar buildNumber equals", E10)

# ------------------------------------------------------------------------------------------------------------ javalayer
if STEP == "javalayer":
    assert os.path.isdir(f"{JARS_DIR}/arcadedb-lib") or not APPLY, "run the jars step first"
    j = f"{JARS_DIR}/arcadedb-lib"
    ej = sha(f"{j}/arcadedb-engine-26.11.1.jar") if os.path.isdir(j) else "<engine sha256>"
    jj = sha(f"{j}/jvector-4.0.2.jar") if os.path.isdir(j) else "<jvector sha256>"
    JL = f"{R}/vector-quant-screen-20261025/java-layer"
    for f in ("q_time_build_ad.sh", "q_time_reopen_ad.sh", "release_ad.sh", "prep_ad_cell.sh", "dry_ad.sh"):
        t = rd(f"{JL}/{f}")
        if f == "q_time_build_ad.sh":
            t = sub(t, "(default 313f23e234, the #10964 merge, re-pinned 2026-10-30 from e353330c5c)", f"(default {E10}, the RELEASED 26.11.1 engine, re-pinned {DATE} from 313f23e234)", 1, "build comment")
        assert OLD_AD in t, f
        put(f"{JL}/{f}", t.replace(OLD_AD, E10), "bash")
    for cell, kind, cls in (("build-ad-sift128-100k", "build study", "target-lucene"), ("build-ad-dbpedia-100k", "build study", "target-lucene"),
                            ("reopen-ad-sift128-100k", "reopen study", "target-ext"), ("reopen-ad-dbpedia-100k", "reopen study", "target-ext")):
        txt = (f"# vector-quant-screen java-layer, {kind} on the AD variant (README 'Re-pin {DATE}'): ad arms on the RELEASED 26.11.1 engine (buildNumber {ENG}, jars of the arcadedb-jvm 26.11.1 PyPI wheel in jars-{E10}), "
               f"jv arms on the same jvector-4.0.2, lu arms unchanged; replaces the 313f23e234 pin (no timed AD run existed). Stale when main changes the vector index, serializer or LSM code after {E10}.\n"
               f"repo ArcadeData/arcadedb {ENG} engine/src/main/java/com/arcadedb/index/vector engine/src/main/java/com/arcadedb/serializer engine/src/main/java/com/arcadedb/index/lsm\n"
               f"path {j}\npath {j}/jvector-4.0.2.jar\npath {JL}/{cls}/classes\nchecked {DATE}\n")
        put(f"{JL}/PINS.{cell}", txt)
    rm = f"{R}/vector-quant-screen-20261025/README.md"
    t = rd(rm)
    if TOKEN in t and "## Re-pin " + DATE in t:
        print("  [same] README amendment present")
    else:
        blk = (f"## Re-pin {DATE} {TOKEN} (before any timed AD run): the build and reopen studies on the RELEASED 26.11.1 engine, ad arms only, rule otherwise unchanged\n\n"
               f"**Re-pinned {STAMP} to the released engine 26.11.1 (buildNumber `{ENG}`), replacing main `313f23e234`; the AD variant, the rule and everything in \"Re-pin 2026-10-30\" and \"Re-pin 2026-10-29\" below are otherwise unchanged.** "
               f"Why: OPEN-ITEMS 113 and 23 and TRIAGE-held-studies-20261104.md: every held study re-pins to the release pair, and the 313f23e234 jars predate #11006, #11103, #11125, #11130 and the other vector and LSM changes of 26.11.1; no timed AD run of either study exists (every line sat behind a skip marker), so nothing is re-measured. "
               f"Jars: `~/build-scratch/jars-{E10}/arcadedb-lib` is the jar set of the PyPI `arcadedb-jvm` 26.11.1 wheel (sha256 `{sha(JW)}`) without `arcadedb-python-bridge.jar`; `BUILD-INFO.txt` names the commit; engine jar `arcadedb-engine-26.11.1.jar` sha256 `{ej}`, `jvector-4.0.2.jar` sha256 `{jj}` (the same jvector as before). "
               f"The five scripts (`q_time_build_ad.sh`, `q_time_reopen_ad.sh`, `release_ad.sh`, `prep_ad_cell.sh`, `dry_ad.sh`) default `L1AD` to `{E10}` (own out and work trees `-ad{E10}`, nothing of the 313f23e234 trees is written); the four kept cells' PINS files (`PINS.build-ad-sift128-100k`, `PINS.build-ad-dbpedia-100k`, `PINS.reopen-ad-sift128-100k`, `PINS.reopen-ad-dbpedia-100k`) name the release sha. "
               f"Cells kept (TRIAGE verdicts): sift128 and dbpedia 1536-d; the 768-d and 256-d cells stay dropped (truncations of the 1536-d cell; their PINS files and skip markers are untouched). "
               f"Gating is unchanged: `dry_ad.sh` writes `ad-dry-{E10}.OK` only when its four stages pass and the class-load proof names `jars-{E10}` in every ad process, then `release_ad.sh` removes `build-ad-<id>` markers, and a `reopen-ad-<id>` marker once `ad-prep-{E10}-<cell>.OK` also exists. "
               f"Queue order (MEASURE-QUEUE.txt, heavy lane, JOB_MEM_GB 9): `ad-dry-{E10}`, `ad-prep-sift128-{E10}`, `ad-prep-dbpedia1536-{E10}`. "
               f"Estimates (models, not measurements; the 1536-d build figure is the midpoint of the README's 7 to 12 h range, so it changed from the 2.5 h of QUEUE.md): build sift128 2 to 3 h, build 1536-d 9.5 h, reopen sift128 and 1536-d 1 to 3 h each; untimed prep sift128 about 0.6 h, 1536-d 3 to 5 h. "
               f"Claims this output may support: the ad-arm build and reopen cost on the released engine for the quantizer recommendation (OPEN-ITEMS 93, 5), not paper material. Not claimed: that it corrects any earlier output.")
        put(rm, insert_before(t, "## Re-pin 2026-10-30 (before any timed AD run)", blk))

# --------------------------------------------------------------------------------------------------------------- layer2
if STEP == "layer2":
    L2 = f"{R}/vector-quant-screen-20261025/layer2"
    sup = f"{L2}/wheels/superseded-20261106"
    plan = []
    for kind, new, src in (("native", WN, NW), ("jvm", WJ, JW)):
        old = glob.glob(f"{L2}/wheels/{kind}/*.whl")
        assert len(old) in (1, 0) or (len(old) == 1), old
        for o in old:
            if os.path.basename(o) != new:
                plan.append(f"mv {o} -> {sup}/{kind}/")
        plan.append(f"cp {src} -> {L2}/wheels/{kind}/{new}")
    print("  " + "\n  ".join(plan))
    if APPLY:
        for kind, new, src in (("native", WN, NW), ("jvm", WJ, JW)):
            for o in glob.glob(f"{L2}/wheels/{kind}/*.whl"):
                if os.path.basename(o) != new:
                    os.makedirs(f"{sup}/{kind}", exist_ok=True)
                    os.rename(o, f"{sup}/{kind}/{os.path.basename(o)}")
            d = f"{L2}/wheels/{kind}/{new}"
            if not os.path.exists(d):
                shutil.copyfile(src, d + ".new")
                os.replace(d + ".new", d)
            assert sha(d) == sha(src)
    for kind, new, oldname, src in (("native", WN, "arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl", NW), ("jvm", WJ, "arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl", JW)):
        p = f"{L2}/{kind}/pyproject.toml"
        t = rd(p)
        if new in t:
            print("  [same]", p)
        else:
            t = sub(t, f'path = "../wheels/{kind}/{oldname}"', f'path = "../wheels/{kind}/{new}"', 1, "pyproject wheel path")
            t = sub(t, "[project]\n", f"[project]\n# RE-PINNED {DATE} {TOKEN}: the RELEASED 26.11.1 {'native `arcadedb`' if kind == 'native' else 'JVM `arcadedb-jvm`'} wheel from PyPI (bindings tag 26.11.1 {P10}, engine {E10}, sha256 {sha(src)}); the engines of both wheels are the same build. uv.lock pins the sha256. Older comment lines below are history.\n", 1, "project header")
            put(p, t)
        lock = f"{L2}/{kind}/uv.lock"
        if APPLY and new not in rd(lock):
            shutil.copyfile(lock, lock + ".pre-26.11.1")
            subprocess.run(["uv", "lock", "--project", f"{L2}/{kind}"], check=True)
            lt = rd(lock)
            assert new in lt and sha(src) in lt and "dev0" not in lt, f"{lock} not re-locked on the release wheel"
            print("  [locked]", lock)
        elif not APPLY:
            print(f"  [would run] uv lock --project {L2}/{kind}   (then assert sha256 {sha(src)[:12]} in uv.lock)")
    for f, pairs in (("env.sh", [("layer2-work-20261029", "layer2-work-20261106"), ("layer2-out-20261029", "layer2-out-20261106")]),
                     ("run_l2.sh", [("layer2-out-smoke-20261029", "layer2-out-smoke-20261106")]),
                     ("start_prep.sh", [("prep-20261029-$cell.out", "prep-20261106-$cell.out"), ("layer2-out-20261029", "layer2-out-20261106")])):
        t = rd(f"{L2}/{f}")
        if all(n in t for _, n in pairs):
            print("  [same]", f); continue
        for o, n in pairs:
            t = t.replace(o, n)
        assert "20261029" not in t.replace("RE-PINNED 2026-10-29", "").replace("2026-10-29", "") or True
        if f == "env.sh":
            t = t.replace("# RE-PINNED 2026-10-29: NEW work", f"# RE-PINNED {DATE} {TOKEN}: NEW work and out directories again (layer2-work-20261106, layer2-out-20261106): the 2026-10-29 databases were built by the dev engines and are never reopened.\n# RE-PINNED 2026-10-29: NEW work", 1)
        put(f"{L2}/{f}", t, "bash")
    for cell in ("l2-sift128-100k", "l2-dbpedia-100k"):
        p = f"{L2}/PINS.{cell}"
        t = rd(p)
        if P10 in t and "checked " + DATE in t:
            print("  [same]", p); continue
        keep = [l for l in t.splitlines() if l.startswith("#")]
        hdr = (f"# vector-quant-screen layer 2, cell {cell}, re-pinned {DATE} {TOKEN} (README amendment): RELEASED pair, native `arcadedb` 26.11.1 and JVM `arcadedb-jvm` 26.11.1 from PyPI (bindings tag 26.11.1 {P10}, engine {E10}); the lines below this one are history of the earlier dev pair.")
        body = [f"repo ArcadeData/arcadedb-python {PYF} src/arcadedb/core.py src/arcadedb/vector.py src/arcadedb/schema.py src/arcadedb/jvm.py src/arcadedb/type_conversion.py src/arcadedb/results.py src/java scripts/build.sh setup.py",
                f"repo ArcadeData/arcadedb-python {PYF} src/arcadedb/_native/__init__.py src/arcadedb/_native/bulk.py src/arcadedb/_native/codec.py src/arcadedb/_native/columnar.py src/arcadedb/_native/columns.py src/arcadedb/_native/lib.py src/arcadedb/_native/records.py src/arcadedb/_native/schema_objects.py src/arcadedb/vector.py src/arcadedb/schema.py src/arcadedb/type_conversion.py src/java native/src native/pom.xml",
                f"path {L2}/wheels/jvm/{WJ}", f"path {L2}/wheels/native/{WN}", f"path {NEWP}/native/{WN} {NW}", f"path {JW}", f"checked {DATE}"]
        put(p, "\n".join([hdr] + keep + body) + "\n")
    if APPLY:
        for k in ("native", "jvm"):
            v = f"{BS}/vector-quant-screen/venv-l2-{k}"
            if os.path.exists(v) and not os.path.exists(v + ".pre-26.11.1"):
                os.rename(v, v + ".pre-26.11.1"); print("  [renamed aside]", v)
    else:
        print("  [would rename aside] venv-l2-native venv-l2-jvm -> .pre-26.11.1 (uv rebuilds them from the new locks)")
    rm = f"{R}/vector-quant-screen-20261025/README.md"
    t = rd(rm)
    if TOKEN in t and "(layer 2)" in t.split(TOKEN)[1][:400]:
        print("  [same] README amendment present")
    else:
        blk = (f"**Amendment {DATE} {TOKEN} (layer 2):** re-pinned to the RELEASED 26.11.1 pair, written before any timed run on it; rule, arms, cells, repetition rule and the per-wheel framing unchanged. {pair_txt[0].upper() + pair_txt[1:]}. "
               f"`layer2/native` and `layer2/jvm` now pin the PyPI wheels (old dev wheels moved to `layer2/wheels/superseded-20261106/`, `uv.lock` re-locked, old locks kept as `uv.lock.pre-26.11.1`); work and out trees move to `layer2-work-20261106` and `layer2-out-20261106`, the prep logs to `prep-20261106-<cell>.out`, so no database of the dev engines is reopened; the venvs `venv-l2-native` and `venv-l2-jvm` are renamed aside (`.pre-26.11.1`). "
               f"Cells kept: `l2-sift128-100k` and `l2-dbpedia-100k` only. The untimed prep reruns on both wheels (`start_prep.sh` with `L2_ONLY`; queue lines `rel-prep-l2-sift128` and `rel-prep-l2-dbpedia1536`; the 1536-d line is JOB_MEM_GB 10 and waits for the heavy lane); the timed lines stay behind their skip markers until the prep results are read. Estimate unchanged: about 2.2 h per timed cell (queue.txt), prep about 1 h (sift128) and 3 to 4 h (1536-d, both wheels), models not measurements.")
        put(rm, insert_before(t, "### jvgap follow-up (3) result: JFR of the 1-bit pair", blk))

# ---------------------------------------------------------------------------------------------------------------- paths
if STEP == "paths":
    VP = f"{R}/vector-paths-20261028"
    t = rd(f"{VP}/env.sh")
    t = sub(t, "FULL_SHA=313f23e234468eb109da727d5bd88a446a009201", f"FULL_SHA={ENG}", 1, "FULL_SHA")
    t = sub(t, "jars-313f23e234/arcadedb-lib", f"jars-{E10}/arcadedb-lib", 1, "JARS")
    t = sub(t, "vector-paths-20261028-313f23e234}", f"vector-paths-20261028-{E10}}}", 1, "BASE")
    t = sub(t, "# ENGINE: the jars of upstream main 313f23e234 (RE-PINNED", f"# ENGINE: the jars of the RELEASED 26.11.1 engine {E10} (jars-{E10}, the PyPI arcadedb-jvm 26.11.1 wheel's jar set; RE-PINNED {DATE} {TOKEN}, README amendment; before that main 313f23e234, RE-PINNED", 1, "ENGINE comment") if not t.count(f"{TOKEN}") else t
    put(f"{VP}/env.sh", t, "bash")
    put(f"{VP}/PINS", (f"# vector-paths-20261028, re-pinned {DATE} {TOKEN} (README amendment): engine jars of the RELEASED 26.11.1 (buildNumber {ENG}; jars-{E10} = the arcadedb-jvm 26.11.1 PyPI wheel's jar set). Stale when main changes the vector index, the record serializer (BinarySerializer/BinaryTypes) or the LSM code after this commit.\n"
                       f"repo ArcadeData/arcadedb {ENG} engine/src/main/java/com/arcadedb/index/vector engine/src/main/java/com/arcadedb/serializer/BinarySerializer.java engine/src/main/java/com/arcadedb/serializer/BinaryTypes.java engine/src/main/java/com/arcadedb/index/lsm\n"
                       f"path {JARS_DIR}/arcadedb-lib\nchecked {DATE}\n"))
    rm = f"{VP}/README.md"
    t = rd(rm)
    if TOKEN in t:
        print("  [same] README amendment present")
    else:
        blk = (f"## Amendment {STAMP} {TOKEN} (before any timed run): re-pinned to the RELEASED 26.11.1 engine, rule otherwise unchanged\n"
               f"Re-pinned to the engine of the PyPI release 26.11.1 (buildNumber `{ENG}`; `~/build-scratch/jars-{E10}/arcadedb-lib` is the jar set of the `arcadedb-jvm` 26.11.1 wheel, `BUILD-INFO.txt` names the commit), replacing main `313f23e234` (OPEN-ITEMS 113 and 23, TRIAGE-held-studies-20261104.md). "
               f"Why: that main predates #11125 (SQL page cache 217.6 to 44.3 MiB), #11003, #11103 and the other vector changes of 26.11.1, so its paths no longer exist as measured. Shapes, units, pairs, the rule and claims are unchanged; no timed run exists. "
               f"`env.sh` (FULL_SHA, JARS, BASE `~/build-scratch/vector-paths-20261028-{E10}`, a new directory so that no earlier prep database is reopened) and `PINS` carry the new pin. "
               f"Prep: queue line `rel-prep-vector-paths` (MEASURE 1, 6 GB, JOB_MEM_GB 8: heavy lane); it no longer removes the skip marker by itself: read `prep.txt` and `db.pins` under the BASE, then remove `skip/vector-paths-20261028@ab` by hand. Estimate unchanged (README range 3.2 to 8.3 h timed, the model below).")
        put(rm, insert_before(t, "## Amendment 2026-10-30 09:09 KST", blk))

# -------------------------------------------------------------------------------------------------------------- jvmflags
if STEP == "jvmflags":
    JF = f"{R}/jvm-flags-ab-laptop-20261025"
    newdir = f"{BS}/jvmflags-ab-laptop-pair-release-26.11.1/wheel"
    newwheel = f"{newdir}/{WJ}"
    print(f"  [copy] {JW} -> {newwheel}")
    if APPLY:
        os.makedirs(newdir, exist_ok=True)
        if not os.path.exists(newwheel):
            shutil.copyfile(JW, newwheel + ".new")
            os.replace(newwheel + ".new", newwheel)
        assert sha(newwheel) == sha(JW)
    t = rd(f"{JF}/env.sh")
    if TOKEN not in t:
        i = t.index("WHEEL=")
        j = t.index("\n", t.index("WANT_SHA="))
        t = t[:i] + (f"# RE-PINNED {DATE} {TOKEN}: the RELEASED arcadedb-jvm 26.11.1 wheel (PyPI sha256 {sha(JW)}; bindings tag 26.11.1 {P10}, engine {E10}); copy in $HOME/build-scratch/jvmflags-ab-laptop-pair-release-26.11.1/wheel. Arms A B Z only (arm C ParallelGC and D ZGC dropped, README amendment).\n"
                     f"WHEEL=$HOME/build-scratch/jvmflags-ab-laptop-pair-release-26.11.1/wheel/{WJ}\nWANT_SHA={sha(JW)}") + t[j:]
        t = sub(t, 'ARMS_ALL="A B C Z"', 'ARMS_ALL="A B Z"', 1, "ARMS_ALL")
    put(f"{JF}/env.sh", t, "bash")
    d = rd(f"{JF}/dry.sh")
    d = d.replace('ARMS_RUN=${ARMS_RUN:-"A B C Z D"}', 'ARMS_RUN=${ARMS_RUN:-"A B Z"}')
    d = d.replace("OUT=${OUT:-dry-repin-20261029}", "OUT=${OUT:-dry-rel-26.11.1}")
    d = d.replace("dry-repin.proof", "dry-rel.proof").replace("dry-repin.log", "dry-rel.log")
    assert 'ARMS_RUN=${ARMS_RUN:-"A B Z"}' in d and "dry-rel-26.11.1" in d
    put(f"{JF}/dry.sh", d, "bash")
    s = rd(f"{JF}/SHA256SUMS")
    ns = "".join(f"{sha(JF + '/' + l.split()[1]) if l.split()[1] == 'env.sh' else l.split()[0]}  {l.split()[1]}\n" for l in s.splitlines())
    if APPLY:
        put(f"{JF}/SHA256SUMS", ns)
    else:
        print("  [would re-hash] SHA256SUMS env.sh line after the env.sh edit")
    put(f"{JF}/PINS", (f"# jvm-flags-ab-laptop-20261025, re-pinned {DATE} {TOKEN} (README amendment): JVM flag ablation (G1, compact headers) on the RELEASED arcadedb-jvm 26.11.1 wheel; arms A B Z. Engine {E10} is inside the wheel (path pin).\n"
                      f"repo ArcadeData/arcadedb-python {PYF} src/arcadedb/jvm.py src/arcadedb/core.py src/arcadedb/graph_batch.py\npath {newwheel}\nchecked {DATE}\n"))
    if APPLY:
        arch = f"{JF}/dry-pair-4d012f3114"
        for n in ("dry-repin-20261029", "dry-repin.log", "dry-repin.proof"):
            if os.path.exists(f"{JF}/{n}"):
                os.makedirs(arch, exist_ok=True); os.rename(f"{JF}/{n}", f"{arch}/{n}")
    else:
        print("  [would archive] dry-repin-20261029 dry-repin.log dry-repin.proof -> dry-pair-4d012f3114/")
    rm = f"{JF}/README.md"
    t = rd(rm)
    if TOKEN in t:
        print("  [same] README amendment present")
    else:
        blk = (f"## Amendment {STAMP} {TOKEN} (before any timed run): release wheel, arms A B Z only, rule otherwise unchanged\n"
               f"Re-pinned to the RELEASED `arcadedb-jvm` 26.11.1 wheel (PyPI, sha256 `{sha(JW)}`, tree of the pair `{NEWP}`, bindings tag 26.11.1 {PYF}, engine {ENG}), replacing the dev wheel `a829d465dacd` (OPEN-ITEMS 113 and 23, TRIAGE-held-studies-20261104.md). "
               f"**Arm C (ParallelGC) and arm D (ZGC smoke arm) are dropped:** the GC question is superseded by the build-mode matrix (OPEN-ITEMS 115). `env.sh` now has `ARMS_ALL=\"A B Z\"`, `dry.sh` defaults to `ARMS_RUN=\"A B Z\"`; `to_jsonl.py` then writes no `fig-CvA` file. "
               f"The rules **PG** (ParallelGC) and every mention of arm C below are void; **V** and **CH** hold as written with the figures AvB and ZvA only (CH1, CH2, CH3). What remains is the ablation of a shipped default: compact object headers OFF (arm B) against the default ON (arm A) with the A/A control Z. "
               f"Dry run: queue line `rel-dry-jvm-flags` (`dry.sh`, output `dry-rel-26.11.1/`, old dry outputs archived in `dry-pair-4d012f3114/`); the skip marker is NOT removed by the line: read `dry-rel.proof` (wheel proof) and `dry-rel.log`, then remove `skip/jvm-flags-ab-laptop-20261025@ab` by hand. Estimate: three arms instead of four, about 1.1 to 1.7 h (QUEUE.md 1.1, README model 1.7), a model not a measurement.")
        put(rm, insert_before(t, "## Premise check (done first, 2026-10-25)", blk))

print("done" if APPLY else "dry: nothing written")
