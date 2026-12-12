"""humem-ops#971: under a host job (HUMEMOPS_JOB set) every container a lane harness starts carries `humemops.job=<unit>`; without it the argv is what it was.

The Worker counts a container's load as the job's own only by that label, so a container without it voids a timed run. hostjob.JOB_LABEL is the one definition
(runner.py and engine_pin.py are covered by test_runner_lock.py). Docker is faked; nothing here needs a daemon."""
import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOB = "humemops-job-x.service"
LABEL = ["--label", f"humemops.job={JOB}"]

_PROBE = textwrap.dedent('''
    import json, sys, types
    here = sys.argv[1]
    sys.path[:0] = [here, here + "/table_lanes", here + "/lifecycle_lane"]
    out = {}
    import table_engines as tl
    out["table_engines"] = list(tl.JOB_LABEL)

    seen = []
    def run(argv, *a, **k):
        seen.append(list(argv))
        raise SystemExit(143)
    tl.subprocess.run = run
    tl._sh = lambda *a, **k: types.SimpleNamespace(stdout="", stderr="")
    try:
        tl.PostgresEngine(cpus="0", mem_gb=1)._start("vol")
    except SystemExit:
        pass
    out["postgres_start"] = seen[0]

    import lifecycle_served as served
    box = served.ServedContainer("postgresql", {"image": "img", "port": 5432, "mount": "/d", "env": {}, "args": []}, "/tmp/x", "0-3", 4)
    out["lifecycle_served"] = box.run_args()

    import vector_lane.engines as vec
    cfg = types.SimpleNamespace(run_id="r", container_memory=lambda: "1g", cpuset="")
    argv = []
    vec.subprocess.run = lambda a, **k: argv.append(list(a)) or types.SimpleNamespace(stdout="0.0.0.0:1\\n", returncode=0)
    try:
        vec.start_container(cfg, "img", [80])
    except Exception:
        pass
    out["vector_start_container"] = argv[0]
    print(json.dumps(out))
''')


def _probe(job):
    env = {k: v for k, v in os.environ.items() if k != "HUMEMOPS_JOB"}
    if job:
        env["HUMEMOPS_JOB"] = job
    r = subprocess.run([sys.executable, "-c", _PROBE, str(HERE)], env=env, capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def _has(argv, label):
    return any(argv[i:i + 2] == label for i in range(len(argv)))


def test_under_a_host_job_every_container_the_lane_helpers_build_names_the_job():
    with_job, without = _probe(JOB), _probe(None)
    assert with_job["table_engines"] == LABEL and without["table_engines"] == []
    for key in ("postgres_start", "lifecycle_served", "vector_start_container"):
        assert _has(with_job[key], LABEL), (key, with_job[key])
        assert not any("humemops.job" in str(a) for a in without[key]), (key, without[key])
        # the one label is the only difference: dropping it gives the argv of a run by hand (the name and the ports differ per call, so compare their shape)
        argv = with_job[key]
        i = next(i for i in range(len(argv)) if argv[i:i + 2] == LABEL)
        assert len(argv[:i] + argv[i + 2:]) == len(without[key]), key


# a docker run / create of a served engine, a helper or a probe: the argv starts here and takes JOB_LABEL within the next few characters
_SITE = re.compile(r'''(?:\["docker",\s*(?:"run"|"create")|\bsh\(\s*"docker",\s*"run"|\b_?sh\(\s*"docker",\s*"(?:run|create)"|_docker\(\s*\[?\s*"run"|\bargs = \["run", "-d")''')
# covered by their own tests: runner.py and engine_pin.py (test_runner_lock.py), vector_lane/engines.py (the argv test above, `a += JOB_LABEL`)
_OWN_TEST = {"runner.py", "engine_pin.py", "vector_lane/engines.py"}
MIN_SITES = 70


def test_every_docker_run_in_the_harness_carries_the_job_label():
    sites, bare = 0, []
    for p in sorted(HERE.rglob("*.py")):
        rel = p.relative_to(HERE).as_posix()
        if p.name.startswith("test_") or rel in _OWN_TEST or "/results/" in rel or rel.startswith(("results/", "runs/", "evidence/", "repros/")):
            continue
        text = p.read_text()
        for m in _SITE.finditer(text):
            sites += 1
            if "JOB_LABEL" not in text[m.end():m.end() + 60]:
                bare.append(f"{rel}:{text.count(chr(10), 0, m.start()) + 1}")
    assert sites >= MIN_SITES, f"found {sites} docker run/create call sites, expected at least {MIN_SITES}: the census regex no longer matches the tree"
    assert not bare, f"{len(bare)} of {sites} docker run/create call sites lack JOB_LABEL (hostjob.py): {bare}"
