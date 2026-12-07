#!/usr/bin/env python3
"""cell_driver.py: the comparator cells of ONE group, ONE repetition, inside the lane the Tower gave the claim.

THIS COPY is the SurrealDB lifecycle kit of humemai/mmdbbench#211. It is the driver of the comparator rerun kit b4 (humemai/mmdbbench#114), by way of
the CrateDB transaction kit (humemai/mmdbbench#202), with these changes:
  * the stage is the generator's own call of the issue (profile final-small, engines surrealdb, lanes lifecycle, sizes small): one stage,
    `surrealdb_lifecycle`, eight workloads at lc10k, lc100k, and lc1m;
  * THE STAGE ENVIRONMENT is applied to every cell (spec[7]: BENCH_LC_ITERS=5, BENCH_LC_WARMUP=2). The lane's own defaults are 3 and 1, so without it a
    cell would run another protocol under the same label. Lifecycle settings inherited from the unit are removed first;
  * a cell the cap rule leaves out in round 1 gets a rep-state line `censored`, so rounds 2 and 3 SKIP it as the stage's rep gate does, and never
    report a missing round 1;
  * a PASS also needs every new row to carry the cell's durability class, the engine version, the image, the iterations and warm-up groups.json
    names, and the declaration exactly on the workloads this engine cannot build.

Started by run_ab.sh (which the Worker starts as `bash ./run_ab.sh` with OUT=<phase><round>-<group> in the environment, for example s2-sdblife or
m1-sdbsmoke).
  * the CELL LIST is the generator's own (make_2611_stages.subset_specs + stage_cells) of the kit's frozen repo copy, cut to the EXACT backend keys of
    the group (groups.json);
  * every cell is one `runner.py` call with the flags the drafts' run_cell uses (--tier paper --workers 1 --timeout <cap> --only-reps <round> --reps 3
    --results-file <rows file>), the cap from runner.TIMEOUT_BY_SCALE cut by cap_rule_2610.json, and the stage environment;
  * the rep (round) comes from OUT, never from a baked-in PASS; the cores from HUMEM_HOST_CPUS (BENCH_CPUSET); the memory limit from the cgroup;
  * SUMMARY.txt has one PASS, FAIL, TIMEOUT or SKIP line per cell and is written as the cells finish. Exit status: 0 every cell PASS (SKIP only by a
    stated rule), 2 usage, a missing input or the plan and the generator disagree, 4 a precondition failed (guard, image, version pin), 5 REFUSED (not
    confined to the lane, lane not clean, another runner on the host), 6 a cell FAILED, 7 only censored timeouts (the rows are valid), 124 time limit
    (run_ab.sh), other: broke.

Local rehearsal (never a result): CMP_LOCAL=1 skips the lane checks, CMP_LOCAL_CPUS names the cores, CMP_FAKE_ENGINE=<script> replaces runner.py and
starts no container. `--list` prints the cells of a group and exits 0 (no lane check, no container).
"""
import argparse
import collections
import glob
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import image_check   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.join(HERE, "repo", "experiments")
ENGINES, LANES = "surrealdb", "lifecycle"   # make_2611_stages.py --engines surrealdb --lanes lifecycle
OUT_RE = re.compile(r"^([spm])([0-3])-([a-z0-9]+)$")   # round 0 is the images claim, and only that
GATE_MAX_C, GATE_WAIT_CAP_S, GATE_POLL_S = 70, 900, 10
FOREIGN_MAX_CORES = 0.25      # the plan's rule: foreign CPU on the lane at or under 0.25 cores
THROTTLE_SUSPECT_MS = 5000    # phases P and M only: more than 5 s of throttle inside one claim marks it SUSPECT. Phase S follows experiments/PROTOCOL.md
                              # section 2 (README, addendum of 2026-11-26): each cell starts at or below 70 C, its throttled time is recorded on the row, and it voids nothing
HOLD_US = "10"                # microseconds; any other value, or none, is refused before the first cell
PROFILE, SIZES = "final-small", "small"


# ------------------------------------------------------------------------------------------------ lane facts
def cpu_list(text):
    out = set()
    for part in str(text).split(","):
        part = part.strip()
        if part:
            a, _, b = part.partition("-")
            out.update(range(int(a), int(b or a) + 1))
    return sorted(out)


def read(path, default=""):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return default


def cgroup_memory_gb():
    """The memory limit of this process's cgroup (the unit the Worker started), the smallest numeric memory.max up the tree, in GB; None when none."""
    rel = ""
    for line in read("/proc/self/cgroup").splitlines():
        if line.startswith("0::"):
            rel = line[3:]
    best, parts = None, [p for p in rel.split("/") if p]
    for i in range(len(parts), -1, -1):
        v = read("/sys/fs/cgroup/" + "/".join(parts[:i]) + "/memory.max")
        if v.isdigit():
            best = int(v) if best is None else min(best, int(v))
    return None if best is None else round(best / 2**30, 1)


def pkg_temp_c():
    for h in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        if read(h + "/name") == "coretemp":
            v = read(h + "/temp1_input")
            if v.isdigit():
                return int(v) / 1000.0
    return None


def busy_cores(cpus, seconds):
    """CPU used on `cpus` over `seconds`, in cores (a sum over the lane's cores), from /proc/stat. Nothing of ours runs yet, so it is all foreign."""
    def snap():
        out = {}
        for line in read("/proc/stat").splitlines():
            m = re.match(r"cpu(\d+) (.*)", line)
            if m and int(m.group(1)) in cpus:
                v = [int(x) for x in m.group(2).split()]
                out[int(m.group(1))] = (sum(v) - v[3] - (v[4] if len(v) > 4 else 0), sum(v))   # busy = total less idle and iowait
        return out
    a = snap()
    time.sleep(seconds)
    b = snap()
    return sum((b[c][0] - a[c][0]) / max(1, b[c][1] - a[c][1]) for c in a if c in b)


def evidence_problems(rec, phase, lanes_ok):
    """What a Worker lane-evidence record (docs/lanes.md, Evidence) says against a clean lane: list of (REFUSE|SUSPECT, sentence)."""
    p = []
    if rec.get("host_lane") not in lanes_ok:
        p.append(("REFUSE", f"host_lane {rec.get('host_lane')!r} is not one of {sorted(lanes_ok)}"))
    cs, ca = rec.get("cpuset"), rec.get("cpus_allowed")
    if ca is not None and cs is not None and cpu_list(ca) != cpu_list(cs):
        p.append(("REFUSE", f"cpus_allowed {ca} is not the lane's cores {cs}"))
    if phase == "s" and (rec.get("host_lane_mode") not in (None, "solo") or rec.get("host_co_runners")):
        p.append(("REFUSE", f"a solo claim had co-runners: mode {rec.get('host_lane_mode')}, {rec.get('host_co_runners')}"))
    for k in ("governor_ok", "turbo_ok", "latency_ok"):
        if rec.get(k) is False:
            p.append(("REFUSE", f"{k} is false"))
    if rec.get("gate_ok") is False or (rec.get("gate_temp_c") is not None and float(rec["gate_temp_c"]) > GATE_MAX_C):
        p.append(("REFUSE", f"thermal gate: gate_ok {rec.get('gate_ok')}, start {rec.get('gate_temp_c')} C (limit {GATE_MAX_C})"))
    if rec.get("foreign_cpu_max") is not None and float(rec["foreign_cpu_max"]) > FOREIGN_MAX_CORES:
        p.append(("SUSPECT", f"foreign_cpu_max {rec['foreign_cpu_max']} is over {FOREIGN_MAX_CORES} cores (the claim's own containers run outside its unit and may be what is counted)"))
    if phase != "s" and rec.get("throttle_ms") is not None and float(rec["throttle_ms"]) > THROTTLE_SUSPECT_MS:
        p.append(("SUSPECT", f"throttle_ms {rec['throttle_ms']} is over {THROTTLE_SUSPECT_MS}"))
    return p


def lane_facts(local):
    allowed = [x.split(":", 1)[1].strip() for x in read("/proc/self/status").splitlines() if x.startswith("Cpus_allowed_list")]
    f = {"lane": os.environ.get("HUMEM_HOST_LANE", ""), "cpus": os.environ.get("HUMEM_HOST_CPUS", ""), "allowed": allowed[0] if allowed else "",
         "nproc": len(os.sched_getaffinity(0)), "lane_class": os.environ.get("HUMEM_HOST_LANE_CLASS", ""),
         "cell_class": os.environ.get("HUMEM_HOST_CELL_CLASS", ""), "temp_c": pkg_temp_c(), "local": local}
    if local:
        f["cpus"] = os.environ.get("CMP_LOCAL_CPUS", "12-15")
        f["lane"] = f["lane"] or "local"
    f["mem_gb"], f["mem_source"] = cgroup_memory_gb(), "cgroup"
    if f["mem_gb"] is None and os.environ.get("CMP_LANE_MEM_GB"):
        f["mem_gb"], f["mem_source"] = float(os.environ["CMP_LANE_MEM_GB"]), "config.env (no cgroup limit readable)"
    govs = {read(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_governor", "unknown") for c in (cpu_list(f["cpus"]) if f["cpus"] else [])}
    f["governor"] = ",".join(sorted(govs)) or "unknown"
    return f


def hold_problems(local):
    """The CPU idle hold of the published rows (humemai/mmdbbench#114). The runner takes BENCH_CPU_DMA_LATENCY_US and reads an unset value as 0."""
    out, got = [], os.environ.get("BENCH_CPU_DMA_LATENCY_US")
    if got != HOLD_US:
        out.append(f"idle hold: BENCH_CPU_DMA_LATENCY_US is {got!r}, not {HOLD_US!r}")
    if not local and not os.access("/dev/cpu_dma_latency", os.W_OK):
        out.append("idle hold: /dev/cpu_dma_latency is not writable, so the rows would say held false")
    return out


def refusals(f, phase, lanes_ok):
    r = hold_problems(f["local"])
    if f["local"]:
        return r
    if not f["cpus"] or cpu_list(f["allowed"]) != cpu_list(f["cpus"]) or f["nproc"] != len(cpu_list(f["cpus"])):
        r.append(f"not confined: Cpus_allowed_list={f['allowed']} HUMEM_HOST_CPUS={f['cpus']} nproc={f['nproc']}")
    if f["lane"] not in lanes_ok:
        r.append(f"HUMEM_HOST_LANE={f['lane']!r} is not a lane this kit is for ({', '.join(sorted(lanes_ok))})")
    exp = os.environ.get("EXPECT_GOVERNOR", "powersave")
    if f["governor"] not in (exp, "unknown"):
        r.append(f"governor {f['governor']} is not {exp}")
    if f["mem_gb"] is None:
        r.append("no memory limit readable (no cgroup memory.max up the tree and no CMP_LANE_MEM_GB)")
    ev = os.environ.get("HUMEM_LANE_EVIDENCE", "")
    if ev and os.path.exists(ev):
        r += [t for sev, t in evidence_problems(json.loads(read(ev)), phase, lanes_ok) if sev == "REFUSE"]
    return r


# ------------------------------------------------------------------------------------------------ the cell list
def load_generator():
    sys.path.insert(0, EXP)
    os.chdir(EXP)
    import make_2611_stages as M   # noqa: E402
    import runner                  # noqa: E402
    import cap_rule                # noqa: E402
    return M, runner, cap_rule


def row_problems(rows, cell, group):
    """What is wrong with the new rows of one cell beside an error: a list of sentences, empty when they are what the page needs (#211)."""
    out = []
    cls = "strict" if cell.cls == "strict" else "relaxed"
    declared = cell.workload in group["unexpressible"]
    for r in rows:
        checks = [("durability_class", cls, r.get("durability_class") or "relaxed"), ("engine_version", group["engine_version"], r.get("engine_version")),
                  ("image", group["image"], r.get("image")), ("lc_iters", group["lc_iters"], r.get("lc_iters")),
                  ("lc_warmup", group["lc_warmup"], r.get("lc_warmup"))]
        for field, want, got in checks:
            if got != want:
                out.append(f"{field} is {got!r}, not {want!r}")
        if bool(r.get("lifecycle_situation_unexpressible")) != declared:
            out.append(f"lifecycle_situation_unexpressible is {'set' if not declared else 'absent'} on workload {cell.workload}")
        if not declared and r.get("clean_session_ms") is None:
            out.append("no clean_session_ms")
    return out


def select_cells(M, group, only_arms=None):
    """(spec, Cell) for the cells of the group: the generator's cells, cut to the group's EXACT backend keys and to the plan's (backend, lane, scale)."""
    arms = set(group["arms"]) if not only_arms else set(only_arms)
    if only_arms and not arms <= set(group["arms"]):
        raise SystemExit(f"--arms {sorted(arms - set(group['arms']))} is not an arm of this group")
    want = {(c["backend"], c["lane"], c["scale"]): c for c in group["cells"] if c["backend"] in arms}
    specs = M.subset_specs(M.parse_engines(ENGINES, "comparators"), M.parse_lanes(LANES, True, PROFILE), "biggest-last", M.profile_skip(PROFILE), False,
                           M.resolve_sizes(PROFILE, SIZES))
    chosen, seen, staged = [], set(), set()
    for spec in specs:
        for c in M.stage_cells(spec):
            if (c.backend, c.lane, c.scale) in want and c.workload not in want[(c.backend, c.lane, c.scale)].get("workloads", [c.workload]):
                continue
            staged.add((c.backend, c.lane, c.scale))
            if (c.backend, c.lane, c.scale) in want and (c.label, c.backend) not in seen:
                seen.add((c.label, c.backend))
                chosen.append((spec, c))
    missing = sorted(set(want) - staged)
    if missing:
        raise SystemExit(f"the plan has cells the generator does not stage at {PROFILE}/{SIZES}: {missing}")
    labels = sorted(c.label for _, c in chosen)
    if not only_arms and labels != sorted(group["expect_labels"]):
        print(f"the generator selects {labels}, groups.json expects {sorted(group['expect_labels'])}", file=sys.stderr)
        raise SystemExit(2)
    return chosen, want


def stage_env(spec):
    """The stage's own environment (spec[7]), less REPS=k, which is the generator's repetition count and not a variable of a cell."""
    return [e for e in ((spec[7] if len(spec) > 7 else None) or []) if not e.startswith("REPS=")]


# ------------------------------------------------------------------------------------------------ the run
class Summary:
    def __init__(self, out):
        self.path = os.path.join(out, "SUMMARY.txt")
        self.fh = open(self.path, "w", encoding="utf-8")
        self.counts = collections.Counter()

    def line(self, text):
        self.fh.write(" | ".join(text.splitlines()) + "\n")   # one record per line, whatever a tool printed
        self.fh.flush()
        os.fsync(self.fh.fileno())

    def cell(self, verdict, label, note="", count=True):
        if count:
            self.counts[verdict] += 1
        self.line(f"{verdict} {label}" + (f" {note}" if note else ""))


def temp_gate(env):
    """Wait for the package at or below GATE_MAX_C (cap GATE_WAIT_CAP_S), then go on either way; stamps the runner's row fields."""
    t0, tc, ok = time.time(), None, False
    while True:
        tc = pkg_temp_c()
        if tc is None or tc <= GATE_MAX_C:
            ok = True
            break
        if time.time() - t0 >= GATE_WAIT_CAP_S or os.environ.get("CMP_LOCAL") == "1":   # a laptop rehearsal never waits
            break
        time.sleep(GATE_POLL_S)
    env.update(BENCH_PRECELL_GATE_TEMP_C="" if tc is None else f"{tc:.1f}", BENCH_PRECELL_GATE_WAIT_S=str(int(time.time() - t0)),
               BENCH_PRECELL_GATE_OK="true" if ok else "false", BENCH_PRECELL_GATE_MAX_C=str(GATE_MAX_C))
    return tc, int(time.time() - t0), ok


def rep_state_path():
    return os.path.join(HERE, "rep-state.tsv")


def rep_lines():
    return {tuple(x.split("\t")[:3]) for x in read(rep_state_path()).splitlines() if x.count("\t") >= 2}


def rows_of(path):
    out = []
    try:
        for line in open(path, encoding="utf-8"):
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def run_logged(cmd, out, name, env):
    logp = os.path.join(out, "logs", re.sub(r"[^A-Za-z0-9._-]+", "-", name)[:70] + ".log")
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    with open(logp, "w") as lg:
        return subprocess.run(cmd, cwd=EXP, env=env, stdout=lg, stderr=subprocess.STDOUT).returncode


def verify_images(summ, out, env, targets, pulled):
    """Read-only: every image present, `version_pin_check.py --runtime` clean, image_check for the Dockerfile-built ones. Records the image ids."""
    refs = ["dbbench:" + t for t in targets] + sorted(set(pulled) | set(image_check.stage_refs(EXP, targets)))
    ids = {r: image_check.image_id(r) for r in refs}
    json.dump(ids, open(os.path.join(out, "image-ids.json"), "w"), indent=1)
    ok = True
    for r, i in ids.items():
        if i is None:
            summ.cell("FAIL", "pre/image " + r[:100], "absent on this host: run the images claim first", count=False)
            ok = False
    want = json.loads(read(os.path.join(HERE, "expected-image-ids.json")) or "{}")   # the images of the rows at 0 us; no file: every ref fails
    for ref, i in ids.items():
        if i is not None and want.get(ref) != i:
            summ.cell("FAIL", "pre/image " + ref[:100], f"id {i[:19]} is not that of the rows at 0 us ({str(want.get(ref))[:19]})", count=False)
            ok = False
    if not ok:
        return False
    rc = run_logged(["python3", "version_pin_check.py", "--runtime"], out, "pre-version-pin-check-runtime", env)
    summ.cell("PASS" if rc == 0 else "FAIL", "pre/version_pin_check.py --runtime", f"rc={rc}" + ("" if rc == 0 else ": see its log, then the images claim"), count=False)
    ok = rc == 0
    for good, text in image_check.check(EXP, targets):
        summ.cell("PASS" if good else "FAIL", "pre/image_check", text, count=False)
        ok = ok and good
    return ok


def other_worker_jobs():
    """The other active job units of the Worker; None when they cannot be listed."""
    r = subprocess.run(["systemctl", "--user", "list-units", "humem-job-*", "--state=active", "--no-legend", "--plain"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    own = read("/proc/self/cgroup")
    return [x.split()[0] for x in r.stdout.splitlines() if x.split() and x.split()[0] not in own]


def images_claim(a, label, phase):
    """<phase>0-images: pull and build every image of the plan from this kit's frozen tree, then verify them. Untimed. It builds on the Docker daemon, on
    any core, so it runs only when no other Worker job runs (lane solo excludes compare and bulk) and holds the runner's host lock while it does."""
    out = a.out or os.path.join(HERE, label)
    os.makedirs(out, exist_ok=True)
    local = os.environ.get("CMP_LOCAL") == "1"
    lanes_ok = set(os.environ.get("IMAGE_LANES", "").split()) or {"solo"}
    M, runner, _ = load_generator()
    arms = json.load(open(os.path.join(HERE, "images-arms.json"), encoding="utf-8"))["arms"]
    targets = sorted(M._images_for(arms), key=lambda t: (t != "client", t))   # client first: other images may be built on it
    pulled = sorted(set(M._pulled_images_for(arms)) | set(image_check.stage_refs(EXP, targets)))
    summ = Summary(out)
    summ.line(f"# SurrealDB lifecycle cells (humemai/mmdbbench#211), claim {label}: images of the plan, phase {phase}, kit {os.path.basename(HERE)}, "
              "untimed, never a result")
    summ.line(f"# harness commit {os.environ.get('COMMIT', '?')} started {time.strftime('%Y-%m-%dT%H:%M:%S%z')} build {' '.join(targets)} pinned images {len(pulled)}")
    if a.dry:
        for t in targets:
            summ.line(f"SKIP images/build {t} dry: ./build_images.sh {t}")
        for p in pulled:
            summ.line(f"SKIP images/pull dry: {p}")
        return 0
    f = lane_facts(local)
    summ.line(f"# lane {f['lane']} cpus {f['cpus']} allowed {f['allowed']} governor {f['governor']} package {f['temp_c']} C")
    json.dump(f, open(os.path.join(out, "lane-check.json"), "w"), indent=1)
    bad = refusals(f, phase, lanes_ok)
    if not local:
        others = other_worker_jobs()
        if others:
            bad.append(f"another Worker job runs ({', '.join(others)}): an image build never runs beside one")
        elif others is None:
            summ.line("# the Worker's job units could not be listed: the solo lane's exclusion is what keeps other jobs away")
    held = None
    if not bad:
        try:
            held = runner.acquire_host_lock()   # kept to the end: no comparator cell starts on half-built images
        except SystemExit as e:
            bad.append(str(e))
    if bad:
        for b in bad:
            summ.line(f"REFUSED {b}")
        open(os.path.join(out, "REFUSED.txt"), "w").write("\n".join(bad) + "\n")
        return 5
    env = dict(os.environ, BENCH_ALLOW_DEV="0", PATH=os.path.expanduser("~/.local/bin") + os.pathsep + os.environ.get("PATH", ""))
    env.pop("ARCADEDB_WHEEL", None)   # the comparator images carry no ArcadeDB wheel
    failed = 0
    for t in targets:
        old = image_check.image_id("dbbench:" + t)
        if old:   # the image that was there keeps a name, so nothing is lost by the new tag
            keep = f"dbbench-prev:{t}-{old.split(':')[-1][:12]}"
            image_check.docker("tag", "dbbench:" + t, keep)
            summ.line(f"# kept the old dbbench:{t} as {keep}")
    for p in pulled:
        if image_check.image_id(p) is None:
            t0 = time.time()
            rc = run_logged(["docker", "pull", "-q", p], out, "pull-" + p.split("@")[0], env)
            summ.cell("PASS" if rc == 0 else "FAIL", "images/pull " + p[:100], f"rc={rc} t={time.time() - t0:.0f}s")
            failed += rc != 0
    for t in targets:
        if failed:
            break
        t0 = time.time()
        rc = run_logged(["./build_images.sh", t], out, "build-" + t, env)
        summ.cell("PASS" if rc == 0 else "FAIL", f"images/build {t}", f"rc={rc} t={time.time() - t0:.0f}s id={image_check.image_id('dbbench:' + t)}")
        failed += rc != 0
    ok = not failed and verify_images(summ, out, env, targets, pulled)
    summ.line(f"RESULT {'PASS' if ok else 'FAIL'} images={len(targets)} built_or_pulled_ok={summ.counts['PASS']} fail={summ.counts['FAIL']}")
    summ.fh.close()
    open(os.path.join(out, "analysis.txt"), "w").write(read(summ.path) + "\n")
    for fh in held:
        fh.close()
    return 0 if ok else 4


def release_pair_env(local):
    """(env, ok, sentence) for the ArcadeDB release pair the comparator chain is stamped with. No ArcadeDB arm runs here, but the repo's rules need all three:
    the landing keeps a row only at a pin (size_classes.row_at_pin: "a row with no commit is at no pin"), runner.py refuses a commit without a server image
    (_require_local_server_image) and a wheel without a server image or the reverse (at import), and the earlier comparator chain's rows carry the installed
    pair's commit the same way. So: the installed pair of a stable release, the wheel file held to its sha256 and the server image present."""
    name, sha, image = os.environ.get("CMP_ARCADEDB_WHEEL_NAME", ""), os.environ.get("CMP_ARCADEDB_WHEEL_SHA256", ""), os.environ.get("CMP_ARCADEDB_SERVER_IMAGE", "")
    commit = os.environ.get("CMP_CHAIN_PIN", "")
    cands = [os.path.join(os.path.expanduser(d), name) for d in os.environ.get("CMP_ARCADEDB_WHEEL_DIRS", "").split()]
    if not (name and sha and image and cands and re.fullmatch(r"[0-9a-f]{40}", commit)):
        return {}, False, "config.env does not name the release pair (CMP_ARCADEDB_*, CMP_CHAIN_PIN)"
    wheel = None
    for c in cands:
        if os.path.isfile(c):
            h = hashlib.sha256()
            with open(c, "rb") as fh:
                for block in iter(lambda: fh.read(1 << 20), b""):
                    h.update(block)
            if h.hexdigest() == sha:
                wheel = c
                break
    if local:   # a rehearsal: the name is enough, runner.py reads only the name
        said = "sha256 ok" if wheel else "rehearsal, file not verified"
        wheel, image_ok, there = wheel or cands[0], True, "rehearsal, not verified"
    else:
        said = "sha256 ok" if wheel else "NOT FOUND with the pinned sha256"
        image_ok = image_check.image_id(image) is not None
        there = "present" if image_ok else "ABSENT"
    text = f"commit {commit} wheel {name} ({said}) server image {image} ({there})"
    env = {"ARCADEDB_WHEEL": wheel or "", "ARCADEDB_SERVER_IMAGE": image, "ARCADEDB_ENGINE_COMMIT": commit}
    return env, bool(wheel and image_ok), text


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="the out folder (default $HERE/$OUT)")
    ap.add_argument("--list", action="store_true", help="print the cells of the group and exit 0")
    ap.add_argument("--dry", action="store_true", help="print the runner calls, run nothing (no docker); lane checks still apply")
    ap.add_argument("--arms", help="exact backend keys, a subset of the group's arms")
    a = ap.parse_args(argv)
    label = os.environ.get("OUT", "")
    m = OUT_RE.match(label)
    phase_cfg = os.environ.get("PHASE", "")
    if not m or m.group(1) != phase_cfg:
        print(f"OUT must be <{phase_cfg}><round 1-3>-<group> or <{phase_cfg}>0-images (got {label!r})", file=sys.stderr)
        return 2
    phase, rnd, gname = m.group(1), int(m.group(2)), m.group(3)
    if (rnd == 0) != (gname == "images"):
        print(f"round 0 is the images claim and nothing else (got {label!r})", file=sys.stderr)
        return 2
    if rnd == 0:
        return images_claim(a, label, phase)
    plan = json.load(open(os.path.join(HERE, "groups.json"), encoding="utf-8"))
    if gname not in plan["groups"] or plan.get("phase") != phase:
        print(f"group {gname!r} is not in groups.json of phase {plan.get('phase')!r}", file=sys.stderr)
        return 2
    group = plan["groups"][gname]
    kept = set(plan.get("kept", []))
    if kept & set(group["arms"]):
        print(f"the group names a KEPT arm: {sorted(kept & set(group['arms']))}", file=sys.stderr)
        return 2
    local = os.environ.get("CMP_LOCAL") == "1"
    lanes_ok = set(os.environ.get("ALLOWED_LANES", "").split()) or {"compare2"}
    M, runner, cap_rule = load_generator()
    only = [x for x in (a.arms or "").split(",") if x] or None
    cells, want = select_cells(M, group, only)
    if not cells:
        print("no cell selected", file=sys.stderr)
        return 2
    if a.list:
        data = cap_rule.load()
        for spec, c in cells:   # the cap a claim gives the runner (the cap rule's when lower), and the cells the rule leaves out
            cls = "strict" if c.cls == "strict" else ""
            full, cut = runner.TIMEOUT_BY_SCALE[c.scale], cap_rule.rule_cap(c.lane, c.scale, c.workload, cls, data)
            at = cap_rule.censored_before(c.lane, c.scale, c.backend, c.workload, cls, data)
            print(f"{c.label}\tcap={cut if cut is not None and cut < full else full}\tmem_gb={want[(c.backend, c.lane, c.scale)]['mem_gb']}\t{c.kind}"
                  + (f"\tleft out: censored at {at} (cap rule)" if at else ""))
        return 0

    out = a.out or os.path.join(HERE, label)
    os.makedirs(out, exist_ok=True)
    f = lane_facts(local)
    summ = Summary(out)
    summ.line(f"# SurrealDB lifecycle cells (humemai/mmdbbench#211), claim {label}: group {gname}, rep {rnd} of {M.TARGET_REPS}, phase {phase}, "
              f"kit {os.path.basename(HERE)}")
    summ.line(f"# harness commit {os.environ.get('COMMIT', '?')} chain pin {os.environ.get('CMP_CHAIN_PIN', '?')} started {time.strftime('%Y-%m-%dT%H:%M:%S%z')}")
    summ.line(f"# lane {f['lane']} class {f['lane_class']}/{f['cell_class']} cpus {f['cpus']} allowed {f['allowed']} nproc {f['nproc']} governor {f['governor']} "
              f"mem {f['mem_gb']} GB ({f['mem_source']}) package {f['temp_c']} C local {local}")
    json.dump(f, open(os.path.join(out, "lane-check.json"), "w"), indent=1)
    summ.line(f"# idle hold BENCH_CPU_DMA_LATENCY_US={os.environ.get('BENCH_CPU_DMA_LATENCY_US')}")
    bad = refusals(f, phase, lanes_ok)
    if not bad and not local and not a.dry:
        try:
            held = runner.acquire_host_lock()
            for fh in held:
                fh.close()
        except SystemExit as e:
            bad.append(str(e))
    if not bad and not local:
        fc = busy_cores(set(cpu_list(f["cpus"])), 5)
        summ.line(f"# foreign CPU on the lane's cores before the start: {fc:.2f} cores (limit {FOREIGN_MAX_CORES})")
        if fc > FOREIGN_MAX_CORES:
            bad.append(f"the lane is not clean: {fc:.2f} cores of foreign CPU before the start (limit {FOREIGN_MAX_CORES})")
    if bad:
        for b in bad:
            summ.line(f"REFUSED {b}")
        open(os.path.join(out, "REFUSED.txt"), "w").write("\n".join(bad) + "\n")
        return 5

    cpuset = f["cpus"]
    pin9 = os.environ.get("CMP_CHAIN_PIN", "0" * 9)[:9]
    rf = f"runs_page_{pin9}{M.ROWS_SUFFIX}_{label}.jsonl"
    env = dict(os.environ, BENCH_INSTRUMENT=M.INSTRUMENT, BENCH_DATA=os.path.expanduser("~/bench-data"),
               BENCH_HOST=os.environ.get("BENCH_HOST", "mini"), BENCH_CPUSET=cpuset, BENCH_GRAPH_SOURCE="ldbc", BENCH_ALLOW_DEV="0",
               PATH=os.path.expanduser("~/.local/bin") + os.pathsep + os.environ.get("PATH", ""))
    for k in ("ARCADEDB_WHEEL", "ARCADEDB_SERVER_IMAGE", "ARCADEDB_ENGINE_COMMIT", "ARCADEDB_NATIVE_SERVER_IMAGE", "BENCH_SERVER_BUILD"):
        env.pop(k, None)   # the pair comes from config.env alone, never from what the unit inherited
    for k in [x for x in env if x.startswith("BENCH_LC_")]:
        env.pop(k)         # the lane's protocol comes from the generator's stage environment alone
    pair, pair_ok, pair_text = release_pair_env(local)
    env.update(pair)
    summ.line(f"# comparator chain pin: {pair_text}")
    fake = os.environ.get("CMP_FAKE_ENGINE") if local else None
    runner_cmd = shlex.split(fake) if fake else [sys.executable, os.path.join(HERE, "lane_runner.py")]
    shim_needed = False
    try:
        runner.split_cpuset("4,6", 1)
    except ValueError:
        shim_needed = True
    summ.line(f"# rows file results/{rf}; runner {'FAKE ' + fake if fake else 'lane_runner.py'}; split_cpuset list support in the tree: {not shim_needed} "
              f"({'shim patches it, humemai/mmdbbench#184' if shim_needed else 'no shim needed'})")
    results = os.path.join(EXP, "results")

    # preconditions of the stage: the generator's guards (bash), images, version pins
    pre_failed = not pair_ok
    if pre_failed:
        summ.cell("FAIL", "pre/release pair", pair_text, count=False)
    if not a.dry and not fake:
        backends = sorted({c.backend for _, c in cells})
        guards = []
        for spec, _ in cells:
            for g in spec[5]:
                if g not in guards:
                    guards.append(g)
        script = "say() { echo \"$*\"; }\nID=" + label + "\n" + "\n".join(guards)
        g = subprocess.run(["bash", "-c", script], cwd=EXP, env=env, capture_output=True, text=True)
        summ.cell("PASS" if g.returncode == 0 else "FAIL", "pre/guards", (g.stdout + g.stderr).strip().replace("\n", " | ")[:300], count=False)
        pre_failed |= g.returncode != 0
        if not pre_failed:   # VERIFY ONLY: a cell claim builds and pulls nothing; <phase>0-images does that, alone and untimed
            pre_failed = not verify_images(summ, out, env, M._images_for(backends), M._pulled_images_for(backends))
    if pre_failed:
        summ.line("RESULT FAIL precondition failed, no cell ran")
        return 4

    reps = M.TARGET_REPS
    cdata = cap_rule.load()
    censored = {}
    before_manifests = set(glob.glob(os.path.join(results, "manifest-*.json")))
    for spec, c in cells:
        lab = f"{c.label}"
        strict = c.cls == "strict"
        key = (c.backend, c.workload, "strict" if strict else "")
        cap = runner.TIMEOUT_BY_SCALE[c.scale]
        rc_cap = cap_rule.rule_cap(c.lane, c.scale, c.workload, "strict" if strict else "", cdata)
        if rc_cap is not None and rc_cap < cap:
            cap = rc_cap
        at = censored.get(key) or cap_rule.censored_before(c.lane, c.scale, c.backend, c.workload, "strict" if strict else "", cdata)
        if at and c.kind == "lane":
            summ.cell("SKIP", lab, f"rep={rnd} censored at {at} so censored here too (cap rule, DECISIONS #188)")
            if rnd == 1:
                open(rep_state_path(), "a").write(f"{lab}\t{rnd}\tcensored\n")
            continue
        mem_need = want[(c.backend, c.lane, c.scale)]["mem_gb"]
        if f["mem_gb"] is not None and mem_need > f["mem_gb"] and not local:
            summ.cell("SKIP", lab, f"rep={rnd} mem-over-lane need {mem_need} GB, lane has {f['mem_gb']} GB (not a result of this lane)")
            continue
        if rnd > 1 and (lab, "1", "ok") not in rep_lines():
            fail1 = (lab, "1", "fail") in rep_lines() or (lab, "1", "censored") in rep_lines()
            summ.cell("SKIP" if fail1 else "FAIL", lab, f"rep={rnd} " + ("rep 1 failed, rep 1 first (the drafts' rep gate)" if fail1 else "no record of a clean rep 1: run round 1 of this group first"))
            continue
        cenv = dict(env)
        for e in M.SCALE_ENV.get((c.lane, c.scale), []):
            k, _, v = e.partition("=")
            cenv[k] = v
        for e in stage_env(spec):   # the generator exports it at the head of the stage (BENCH_LC_ITERS, BENCH_LC_WARMUP)
            k, _, v = e.partition("=")
            cenv[k] = v
        for e, arm in M.ARM_OF_ENV.items():
            if arm and arm == c.arm:
                k, _, v = e.partition("=")
                cenv[k] = v
        base = ["--lanes", c.lane, "--scale", c.scale, "--backends", c.backend, "--workloads", c.workload, "--tier", "paper", "--workers", "1", "--timeout", str(cap)]
        if c.kind == "overlay":
            drv, oreps_t, dirs = M.OVERLAY[c.lane]
            oreps = reps if oreps_t == "$REPS" else int(oreps_t)
            if rnd > oreps:
                continue
            outdir, orf = (M.rows_name(x).replace("${PIN}", pin9) for x in dirs[c.scale])
            orf = orf[:-len(".jsonl")] + "_" + label + ".jsonl"
            cenv.update({k: v for k, _, v in (x.partition("=") for x in M.overlay_env(c.lane).split())} if M.overlay_env(c.lane) else {})
            argv = base + (["--only-reps", str(rnd)] if oreps >= 2 else []) + ["--reps", str(oreps), "--driver", drv, "--driver-out-dir", outdir, "--results-file", orf]
            rows_file = orf
        else:
            argv = base + (["--durability", "strict"] if strict else []) + ["--only-reps", str(rnd), "--reps", str(reps), "--results-file", rf]
            rows_file = rf
        cmd = runner_cmd + argv
        if a.dry:
            summ.cell("SKIP", lab, "dry: " + " ".join(shlex.quote(x) for x in cmd), count=False)
            continue
        tc, waited, ok = temp_gate(cenv)
        n_before = len(rows_of(os.path.join(results, rows_file)))   # only rows this call appended count: a PASS needs a new row, never an old one
        t0 = time.time()
        logp = os.path.join(out, "logs", re.sub(r"[^A-Za-z0-9._-]+", "_", f"{lab}_r{rnd}") + ".log")
        os.makedirs(os.path.dirname(logp), exist_ok=True)
        with open(logp, "w") as lg:
            lg.write("$ " + " ".join(shlex.quote(x) for x in cmd) + "\n")
            lg.flush()
            rc = subprocess.run(cmd, cwd=EXP, env=cenv, stdout=lg, stderr=subprocess.STDOUT).returncode
        tail = read(logp)[-4000:]
        allrows = rows_of(os.path.join(results, rows_file))[n_before:]
        if c.kind == "overlay":   # the driver's own rows and files: rc 0 and something written is what can be said here
            mine = allrows or ([1] if os.path.isdir(os.path.join(results, outdir)) and os.listdir(os.path.join(results, outdir)) else [])
        else:
            mine = [r for r in allrows if r.get("backend") == c.backend and r.get("scale") == c.scale and r.get("workload", c.workload) == c.workload and r.get("rep") == rnd]
        note = f"rep={rnd} rc={rc} t={time.time() - t0:.0f}s gate={'ok' if ok else 'NOT-OK'}@{tc if tc is None else round(tc)}C+{waited}s rows={len(mine)}"
        twin_only = rc == getattr(runner, "EXIT_PGWIRE_TWIN_ONLY", 3)
        wrong = row_problems(mine, c, group) if rc == 0 and c.kind == "lane" else []
        if wrong:
            summ.cell("FAIL", lab, note + " " + "; ".join(sorted(set(wrong)))[:300])
            open(rep_state_path(), "a").write(f"{lab}\t{rnd}\tfail\n")
        elif (rc == 0 or twin_only) and mine and not any(isinstance(r, dict) and r.get("error") for r in mine):
            summ.cell("PASS", lab, note + (" (only the PostgreSQL-wire twin failed, as the drafts treat it)" if twin_only else ""))
            open(rep_state_path(), "a").write(f"{lab}\t{rnd}\tok\n")
        elif rc != 0 and "-> timeout_after_" in tail:
            summ.cell("TIMEOUT", lab, note + " censored: a valid result, never rescued (fixed caps)")
            open(rep_state_path(), "a").write(f"{lab}\t{rnd}\tfail\n")
            if rnd == 1:
                censored[key] = c.scale
        else:
            why = "rc 0 but no clean row for this cell in the rows file" if rc == 0 else tail.strip().splitlines()[-1][:160] if tail.strip() else "no output"
            summ.cell("FAIL", lab, note + " " + why)
            open(rep_state_path(), "a").write(f"{lab}\t{rnd}\tfail\n")
            if rnd == 1 and "-> timeout_after_" in tail:
                censored[key] = c.scale

    # what this claim wrote: copied into the out folder with hashes, the table readers get the files unchanged
    keep = os.path.join(out, "results")
    os.makedirs(keep, exist_ok=True)
    names = [rf] + [n for n in os.listdir(results) if n.endswith(f"_{label}.jsonl")]
    for man in sorted(set(glob.glob(os.path.join(results, "manifest-*.json"))) - before_manifests):
        try:
            if json.load(open(man)).get("cpuset") == cpuset:
                names.append(os.path.basename(man))
        except ValueError:
            pass
    for n in sorted(set(names)):
        src = os.path.join(results, n)
        if os.path.exists(src):
            subprocess.run(["cp", "-p", src, keep + "/"], check=True)
    if os.path.isdir(keep) and os.listdir(keep):
        subprocess.run("sha256sum * > ../results.sha256", shell=True, cwd=keep, check=True)
    c_ = summ.counts
    verdict = "PASS" if not (c_["FAIL"] or c_["TIMEOUT"]) and c_["PASS"] else "FAIL"
    summ.line(f"RESULT {verdict} pass={c_['PASS']} fail={c_['FAIL']} timeout={c_['TIMEOUT']} skip={c_['SKIP']}")
    summ.fh.close()
    open(os.path.join(out, "analysis.txt"), "w").write(read(summ.path) + "\n")
    if a.dry:
        return 0
    if c_["FAIL"]:
        return 6
    if c_["TIMEOUT"]:
        return 7
    return 0 if c_["PASS"] else 2


if __name__ == "__main__":
    sys.exit(main())
