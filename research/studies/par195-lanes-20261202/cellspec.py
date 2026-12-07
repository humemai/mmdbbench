#!/usr/bin/env python3
"""cellspec.py SRC (--specs OUT.json | --verify OUTDIR): ask one source study's own driver how it would run each of its cells.

SRC is a copy of one solo study's built folder (its cell_driver.py, config.env, groups.json, image_check.py and repo/). --specs writes, per cell
label, the runner arguments and the environment that cell_driver.main() of THAT study builds, with `{rep}`, `{reps}`, `{run}` and `{cpus}` left open;
equiv_check.py holds this to the study's own driver. --verify runs that study's preconditions (release pair, guards, images, version pins), read only.

Run once per study in a process of its own: the three trees carry modules of the same names."""
import json
import os
import subprocess
import sys


def load(src):
    os.chdir(src)
    sys.path.insert(0, src)
    for line in open(os.path.join(src, "config.env"), encoding="utf-8"):
        k, sep, v = line.strip().partition("=")
        if sep and not k.startswith("#"):
            v = v.strip('"')
            if k == "BENCH_CPU_DMA_LATENCY_US" and os.environ.get(k, v) != v:
                raise SystemExit(f"{src}: idle hold {v} differs from the pass's {os.environ[k]}")
            os.environ[k] = v
    import cell_driver   # noqa: E402  (this study's own copy)
    return cell_driver


def all_cells(drv, M, src):
    plan = json.load(open(os.path.join(src, "groups.json"), encoding="utf-8"))
    for gname, group in plan["groups"].items():
        cells, want = drv.select_cells(M, group, None)
        for spec, c in cells:
            yield gname, spec, c, want


def specs(drv, src):
    M, runner, cap_rule = drv.load_generator()   # leaves the process in repo/experiments
    cdata = cap_rule.load()
    local = os.environ.get("CMP_LOCAL") == "1"
    pair, pair_ok, pair_text = drv.release_pair_env(local)
    if not pair_ok:
        raise SystemExit("release pair: " + pair_text)
    stage_env = getattr(drv, "stage_env", None)   # the lifecycle study applies its stage's environment to every cell
    pin9 = os.environ.get("CMP_CHAIN_PIN", "0" * 9)[:9]
    out = {}
    for gname, spec, c, want in all_cells(drv, M, src):
        strict = c.cls == "strict"
        cap = runner.TIMEOUT_BY_SCALE[c.scale]
        rc_cap = cap_rule.rule_cap(c.lane, c.scale, c.workload, "strict" if strict else "", cdata)
        if rc_cap is not None and rc_cap < cap:
            cap = rc_cap
        if cap_rule.censored_before(c.lane, c.scale, c.backend, c.workload, "strict" if strict else "", cdata) and c.kind == "lane":
            out[c.label] = {"censored": True}
            continue
        env = {"BENCH_INSTRUMENT": M.INSTRUMENT, "BENCH_DATA": os.path.expanduser("~/bench-data"), "BENCH_HOST": os.environ.get("BENCH_HOST", "mini"),
               "BENCH_CPUSET": "{cpus}", "BENCH_GRAPH_SOURCE": "ldbc", "BENCH_ALLOW_DEV": "0"}
        pop = ["ARCADEDB_WHEEL", "ARCADEDB_SERVER_IMAGE", "ARCADEDB_ENGINE_COMMIT", "ARCADEDB_NATIVE_SERVER_IMAGE", "BENCH_SERVER_BUILD"]
        env.update(pair)
        if stage_env:
            pop += sorted(x for x in os.environ if x.startswith("BENCH_LC_"))
            for e in stage_env(spec):
                k, _, v = e.partition("=")
                env[k] = v
        for e in M.SCALE_ENV.get((c.lane, c.scale), []):
            k, _, v = e.partition("=")
            env[k] = v
        for e, arm in M.ARM_OF_ENV.items():
            if arm and arm == c.arm:
                k, _, v = e.partition("=")
                env[k] = v
        base = ["--lanes", c.lane, "--scale", c.scale, "--backends", c.backend, "--workloads", c.workload, "--tier", "paper", "--workers", "1",
                "--timeout", str(cap)]
        entry = {"censored": False, "group": gname, "backend": c.backend, "lane": c.lane, "scale": c.scale, "workload": c.workload,
                 "strict": strict, "cap_s": cap, "kind": c.kind}
        if c.kind == "overlay":
            driver, oreps_t, dirs = M.OVERLAY[c.lane]
            outdir, orf = (M.rows_name(x).replace("${PIN}", pin9) for x in dirs[c.scale])
            if M.overlay_env(c.lane):
                env.update({k: v for k, _, v in (x.partition("=") for x in M.overlay_env(c.lane).split())})
            entry["rows"] = orf[:-len(".jsonl")] + "_{run}.jsonl"
            entry["driver_out_dir"] = outdir + "_{run}"   # one folder per run: the same cell runs again in the same tree
            entry["overlay_reps"] = None if oreps_t == "$REPS" else int(oreps_t)
            entry["argv"] = base + ["--only-reps", "{rep}", "--reps", "{reps}", "--driver", driver, "--driver-out-dir", entry["driver_out_dir"],
                                    "--results-file", entry["rows"]]
        else:
            entry["rows"] = f"runs_page_{pin9}{M.ROWS_SUFFIX}_{{run}}.jsonl"
            entry["argv"] = base + (["--durability", "strict"] if strict else []) + ["--only-reps", "{rep}", "--reps", "{reps}",
                                                                                       "--results-file", entry["rows"]]
        entry["env"], entry["pop"] = env, pop
        out[c.label] = entry
    return out


def verify(drv, src, outdir):
    """The study's preconditions as its driver runs them before a claim's first cell."""
    M, _, _ = drv.load_generator()
    local = os.environ.get("CMP_LOCAL") == "1"
    os.makedirs(outdir, exist_ok=True)
    summ = drv.Summary(outdir)
    pair, ok, text = drv.release_pair_env(local)
    summ.cell("PASS" if ok else "FAIL", "pre/release pair", text, count=False)
    env = dict(os.environ, BENCH_ALLOW_DEV="0", PATH=os.path.expanduser("~/.local/bin") + os.pathsep + os.environ.get("PATH", ""))
    env.update(pair)
    backends, guards = set(), []
    for _, spec, c, _ in all_cells(drv, M, src):
        backends.add(c.backend)
        guards += [g for g in spec[5] if g not in guards]
    if not local:
        script = "say() { echo \"$*\"; }\nID=par195\n" + "\n".join(guards)
        g = subprocess.run(["bash", "-c", script], cwd=drv.EXP, env=env, capture_output=True, text=True)
        summ.cell("PASS" if g.returncode == 0 else "FAIL", "pre/guards", (g.stdout + g.stderr).strip().replace("\n", " | ")[:300], count=False)
        ok = ok and g.returncode == 0
        ok = ok and drv.verify_images(summ, outdir, env, M._images_for(sorted(backends)), M._pulled_images_for(sorted(backends)))
    summ.fh.close()
    return 0 if ok else 4


def main(argv):
    src = os.path.abspath(argv[0])
    mode, target = argv[1], os.path.abspath(argv[2])
    drv = load(src)
    if mode == "--verify":
        return verify(drv, src, target)
    out = specs(drv, src)
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(f"{len(out)} cells, {sum(1 for x in out.values() if x['censored'])} censored by the cap rule")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
