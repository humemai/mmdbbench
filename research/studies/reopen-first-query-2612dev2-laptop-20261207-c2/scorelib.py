"""scorelib.py: what the scorers of the bindings study kits share (the same file in every such kit); score.py holds the study's figures.

A run is one process: <outdir>/ab/<unit>.<arm>.<round>.<rep>.txt (RESULT, CHECK and INFO lines) with its .meta. Only finished unit-rounds
count. The value of a figure for an arm in a round is the median of the arm's processes of that round, all of which must have passed their
checks. Every ratio comes from ab.py (round 0 dropped, throttle and start-temperature pair rules, the laptop interference log, the median
of the per-round ratios with its 95% bootstrap interval); reported ratios are native / JVM, the A/A control is native Z / native A.
"""
import glob
import json
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = "ABZ"
BAND = (0.97, 1.03)
DRY = os.environ.get("KIT_DRYRUN") == "1"
FINAL = os.environ.get("KIT_FINAL") != "0"
MIN_PAIRS = int(os.environ["KIT_MIN_PAIRS"])
MAX_WIDTH = float(os.environ["KIT_MAX_WIDTH"])


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def engine_of(text):
    """Version and build commit of "26.1.1 (build <commit>/<time>/<branch>)": the time stamp may differ between the two wheels."""
    m = re.match(r"(\S+) \(build ([0-9a-f]+)/", text)
    return f"{m.group(1)} (build {m.group(2)})" if m else text


class Study:
    def __init__(self, study, outdir, units, reps):
        self.study, self.outdir, self.smoke = study, os.path.abspath(outdir), study == "smoke"
        self.units, self.reps = units, reps
        self.not_run = load_json(os.path.join(self.outdir, "not-run.json"), [])
        self.stopped = load_json(os.path.join(self.outdir, "stopped.json"), {})
        self.abtext = []
        self.records = []
        for f in sorted(glob.glob(os.path.join(self.outdir, "ab", "*.meta"))):
            unit, arm, k, rep = os.path.basename(f)[:-5].split(".")
            done = os.path.exists(os.path.join(self.outdir, "units", f"{unit}.r{int(k):02d}.done"))
            self.records.append(self._read(f, unit, arm, int(k), int(rep), done))
        self.failed = [f"{r['unit']} {r['arm']} round {r['round']} rep {r['rep']}: {r['why']}" for r in self.records if not r["ok"]]
        self.good = [r for r in self.records if r["ok"] and r["done"]]
        self.cells = {}  # (unit, arm, round) -> {"values", "meta", "records"}
        groups = {}
        for r in self.good:
            groups.setdefault((r["unit"], r["arm"], r["round"]), []).append(r)
        for key, rs in groups.items():
            if len(rs) < reps(key[0]):
                continue
            names = set.intersection(*[set(r["values"]) for r in rs])
            first = min(rs, key=lambda r: r["meta"]["t0"])
            self.cells[key] = {"values": {n: statistics.median([r["values"][n] for r in rs]) for n in names}, "records": rs,
                               "meta": {"t0": first["meta"]["t0"], "t1": max(r["meta"]["t1"] for r in rs), "pkg_c": first["meta"]["pkg_c"],
                                        "throttle_ms": sum(r["meta"]["throttle_ms"] for r in rs), "ncores": first["meta"]["ncores"]}}
        self.noise_path, self.samples = os.path.join(self.outdir, "noise.jsonl"), []
        if not DRY and self.good:
            lo = min(r["meta"]["t0"] for r in self.good) - 60
            hi = max(r["meta"]["t1"] for r in self.good) + 60
            with open(os.path.expanduser(os.environ["KIT_NOISE"])) as f:
                for line in f:
                    try:
                        x = json.loads(line)
                    except ValueError:
                        continue
                    if lo <= x.get("ts", 0) <= hi:
                        self.samples.append(x)
            with open(self.noise_path, "w") as f:
                f.write("".join(json.dumps(x) + "\n" for x in self.samples))
        os.makedirs(os.path.join(self.outdir, "fig"), exist_ok=True)

    def _read(self, meta_path, unit, arm, k, rep, done):
        meta = load_json(meta_path, {})
        try:
            with open(meta_path[:-5] + ".txt", errors="replace") as f:
                text = f.read()
        except OSError:
            text = ""
        ok = meta.get("rc") == 0 and re.search(rf"^CHECK ok {unit}\s*$", text, re.M) is not None
        ident = re.search(r"^INFO identity (\{.*\})\s*$", text, re.M)
        problems = re.findall(r"^(?:INFO problem .*|Traceback.*|[A-Za-z_.]*(?:Error|Exception).*)$", text, re.M)
        return {"unit": unit, "arm": arm, "round": k, "rep": rep, "done": done, "meta": meta, "ok": ok,
                "values": {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", text, re.M)},
                "identity": json.loads(ident.group(1)) if ident else None,
                "digests": dict(re.findall(r"^INFO digest (\w+) (\w+)", text, re.M)),
                "errors": re.findall(r"^INFO error (\w+) (\w+)", text, re.M),
                "why": "; ".join(problems[:3]) or f"no CHECK ok, exit {meta.get('rc')}"}

    # ------------------------------------------------------------ checks that decide whether anything may be read
    def checks(self, unit):
        recs = [r for r in self.good if r["unit"] == unit]
        if not recs:
            return ["no finished run"]
        bad = []
        if any(r["identity"] is None for r in recs):
            return ["identity: a run reported no identity"]
        for r in recs:
            who, i = f"{r['arm']} round {r['round']}", r["identity"]
            want = "jvm" if r["arm"] == "B" else "native"
            if i["backend"] != want or not i["from_tree"]:
                bad.append(f"identity: {who} did not run the pinned {want} wheel: {i['backend']} from_tree={i['from_tree']}")
            if i["version"] != os.environ["KIT_VERSION"]:
                bad.append(f"identity: {who} has wheel version {i['version']}, pinned {os.environ['KIT_VERSION']}")
            if want == "native" and i.get("source_commit") != os.environ["KIT_SOURCE_COMMIT"]:
                bad.append(f"identity: {who} was built from {i.get('source_commit')}, pinned {os.environ['KIT_SOURCE_COMMIT']}")
            if not DRY and not r["meta"].get("throttle_read"):
                bad.append(f"{who}: the throttle counters cannot be read")
        engines = sorted({engine_of(r["identity"]["engine"]) for r in recs})
        if not DRY and (len(engines) != 1 or not re.match(re.escape(os.environ["KIT_ENGINE_PREFIX"]) + r"(-SNAPSHOT)? ", engines[0])):
            bad.append(f"identity: the engine is not one {os.environ['KIT_ENGINE_PREFIX']} version and build commit in every run: {engines}")
        if len({tuple(r["meta"]["cpus"]) for r in recs}) != 1:
            bad.append("the runs did not all have the same cpus")
        for wheel, arms in (("native", "AZ"), ("JVM", "B")):
            heaps = sorted({round(r["values"].get("heap_max_mib", 0)) for r in recs if r["arm"] in arms})
            if len(heaps) > 1 or 0 in heaps:
                bad.append(f"the {wheel} runs did not all report one maximum heap: {heaps}")
            digests = {}
            for r in recs:
                if r["arm"] in arms:
                    for path, h in r["digests"].items():
                        digests.setdefault(path, set()).add(h)
            bad += [f"the decoded rows of {p} differ between runs of the {wheel} wheel: {sorted(h)}" for p, h in digests.items() if len(h) > 1]
        return sorted(set(bad))[:8]

    def smoke_checks(self, unit):
        bad = self.checks(unit)
        want = 3 * self.reps(unit) * int(os.environ["KIT_SMOKE_ROUNDS"])
        have = sum(r["unit"] == unit for r in self.good)
        if have != want:
            bad.append(f"{have} good runs of {want}")
        if not DRY:
            bare = [r for r in self.good if r["unit"] == unit and not any(r["meta"]["t0"] - 5 <= s["ts"] <= r["meta"]["t1"] + 5 for s in self.samples)]
            if bare:
                bad.append(f"{len(bare)} runs have no interference sample")
        return bad

    # ------------------------------------------------------------ one pair of arms of one figure
    def ab(self, unit, name, other):
        """ab.py on arm A against arm `other`: its own ratio is other / A. None when one side has no value."""
        rows = []
        for (u, arm, k), c in sorted(self.cells.items(), key=lambda kv: (kv[0][2], kv[0][1])):
            if u == unit and arm in ("A", other) and name in c["values"]:
                rows.append({"round": k, "arm": "A" if arm == "A" else "B", "value": c["values"][name], **c["meta"]})
        if not any(r["arm"] == "A" for r in rows) or not any(r["arm"] == "B" for r in rows):
            return None
        path = os.path.join(self.outdir, "fig", f"{unit}-{other}vA-{name}.jsonl")
        with open(path, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
        cmd = [sys.executable, "-I", "-B", os.path.join(HERE, "ab.py"), path]
        if not DRY:
            cmd += ["--noise", self.noise_path]
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
        self.abtext.append(f"== {unit} {other} vs A {name}\n{out}")
        pairs = re.search(r"clean pairs (\d+)", out)
        m = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", out)
        med, lo, hi = (float(x) for x in m.groups()) if m else (None, None, None)
        return {"pairs": int(pairs.group(1)) if pairs else 0, "med": med, "lo": lo, "hi": hi, "collision": "COLLISION:" in out}

    def level(self, unit, name, arms):
        """Median over the rounds after 0 of one figure for some arms, or None."""
        v = [c["values"][name] for (u, a, k), c in self.cells.items() if u == unit and a in arms and k >= 1 and name in c["values"]]
        return statistics.median(v) if v else None

    def names(self, unit):
        return sorted({n for (u, a, k), c in self.cells.items() if u == unit for n in c["values"]})

    # ------------------------------------------------------------ the end
    def finish(self, figures, weak_units, extra=None):
        """figures: {"unit/name": {"verdict": ..., "gating": bool, ...}}. Prints the checks and the decision, writes verdict.json."""
        invalid, checks_ok = {}, {}
        for unit in self.units:
            if unit in self.not_run:
                continue
            why = self.smoke_checks(unit) if self.smoke else self.checks(unit)
            if why:
                invalid[unit] = why
            if self.smoke:
                checks_ok[unit] = not why and unit not in self.stopped
        gating = {k: v for k, v in figures.items() if v["gating"]}
        unread = sorted(k for k, v in gating.items() if v["verdict"] == "WEAK" or v["verdict"].startswith(("INVALID", "NOT READ")))
        if self.smoke:
            decision = "READ" if checks_ok and all(checks_ok.values()) else "NOT-READ-FULLY"
        elif not FINAL:
            decision = "PARTIAL"
        else:
            # a single failed run is left out and listed; a unit that stopped, or was not run, keeps the study from being read fully
            decision = "READ" if gating and not unread and not invalid and not self.stopped and not self.not_run else "NOT-READ-FULLY"
        result = {"study": self.study, "final": FINAL and not self.smoke, "decision": decision, "figures": figures,
                  "weak_units": sorted(set(weak_units)), "invalid_units": invalid, "failed_runs": self.failed, "checks_ok": checks_ok,
                  "not_run": self.not_run, "stopped": self.stopped, "unread": unread,
                  "rerun_allowed": FINAL and not self.smoke and decision == "NOT-READ-FULLY"}
        result.update(extra or {})
        print("\n## Checks\n")
        for unit, why in invalid.items():
            print("\n".join(f"- {unit}: {x}" for x in why))
        if not invalid:
            print("No unit check failed.")
        if self.smoke:
            print("\n" + ", ".join(f"{u} {'PASS' if ok else 'FAIL'}" for u, ok in checks_ok.items()))
        for unit, why in self.stopped.items():
            print(f"- {unit} stopped early: {why}")
        for unit in self.not_run:
            print(f"- {unit} was not run: no passed rehearsal")
        if self.failed:
            print(f"\nFailed runs ({len(self.failed)}):\n\n" + "\n".join("- " + x for x in self.failed[:30]))
        if self.good:
            print("\nIdentity, first finished run of each arm:\n")
            seen = set()
            for r in self.good:
                if r["arm"] not in seen:
                    seen.add(r["arm"])
                    print(f"- {r['arm']}: {json.dumps(r['identity'], sort_keys=True)}, cpus {r['meta']['cpus']}")
        if DRY:
            print("\nDRY RUN with stand-in wheels, tiny sizes and no host checks: nothing here is a result.")
        print(f"\nDecision: {decision}")
        with open(os.path.join(self.outdir, "verdict.json"), "w") as f:
            json.dump(result, f, indent=1)
        with open(os.path.join(self.outdir, "ab.txt"), "w") as f:
            f.write("\n".join(self.abtext))
        return 0 if decision == "READ" else 3


def fmt(x):
    return "-" if x is None else format(x, ".3g")


def inverted(x):
    """native / JVM from ab.py's JVM / native."""
    if not x or x["med"] is None:
        return None
    return {"pairs": x["pairs"], "med": 1 / x["med"], "lo": 1 / x["hi"], "hi": 1 / x["lo"], "collision": x["collision"]}


def direction(x, native_word="native faster", jvm_word="JVM faster"):
    """The verdict of a valid figure from its native / JVM interval (PREREG.md)."""
    if BAND[0] <= x["lo"] and x["hi"] <= BAND[1]:
        return "no difference"
    if x["lo"] <= 1.0 <= x["hi"]:
        return "not resolved"
    return native_word if x["hi"] < 1.0 else jvm_word
