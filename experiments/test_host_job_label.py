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

_PROBE = textwrap.dedent("""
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
""")


def _probe(job):
    env = {k: v for k, v in os.environ.items() if k != "HUMEMOPS_JOB"}
    if job:
        env["HUMEMOPS_JOB"] = job
    r = subprocess.run([sys.executable, "-c", _PROBE, str(HERE)], env=env, capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def _has(argv, label):
    return any(argv[i : i + 2] == label for i in range(len(argv)))


def test_under_a_host_job_every_container_the_lane_helpers_build_names_the_job():
    with_job, without = _probe(JOB), _probe(None)
    assert with_job["table_engines"] == LABEL and without["table_engines"] == []
    for key in ("postgres_start", "lifecycle_served", "vector_start_container"):
        assert _has(with_job[key], LABEL), (key, with_job[key])
        assert not any("humemops.job" in str(a) for a in without[key]), (key, without[key])
        # the one label is the only difference: dropping it gives the argv of a run by hand (the name and the ports differ per call, so compare their shape)
        argv = with_job[key]
        i = next(i for i in range(len(argv)) if argv[i : i + 2] == LABEL)
        assert len(argv[:i] + argv[i + 2 :]) == len(without[key]), key


# a docker run / create of a served engine, a helper or a probe: the argv starts here and takes JOB_LABEL within the next 200 characters (the formatter puts each argument on its own line)
_SITE = re.compile(
    r"""(?:\[\s*"docker",\s*(?:"run"|"create")|\bsh\(\s*"docker",\s*"run"|\b_?sh\(\s*"docker",\s*"(?:run|create)"|_docker\(\s*\[?\s*"run"|\bargs = \[\s*"run",\s*"-d")"""
)
# covered by their own tests: runner.py and engine_pin.py (test_runner_lock.py), vector_lane/engines.py (the argv test above, `a += JOB_LABEL`)
_OWN_TEST = {"runner.py", "engine_pin.py", "vector_lane/engines.py"}
MIN_SITES = 45  # a floor that shows the regex still reads the tree (51 sites since the volume copies share `table_engines.copy_volume`), not a target


def test_every_docker_run_in_the_harness_carries_the_job_label():
    sites, bare = 0, []
    for p in sorted(HERE.rglob("*.py")):
        rel = p.relative_to(HERE).as_posix()
        if (
            p.name.startswith("test_")
            or rel in _OWN_TEST
            or "/results/" in rel
            or rel.startswith(("results/", "runs/", "evidence/", "repros/"))
        ):
            continue
        text = p.read_text()
        for m in _SITE.finditer(text):
            sites += 1
            if "JOB_LABEL" not in text[m.end() : m.end() + 200]:
                bare.append(f"{rel}:{text.count(chr(10), 0, m.start()) + 1}")
    assert sites >= MIN_SITES, (
        f"found {sites} docker run/create call sites, expected at least {MIN_SITES}: the census regex no longer matches the tree"
    )
    assert not bare, f"{len(bare)} of {sites} docker run/create call sites lack JOB_LABEL (hostjob.py): {bare}"


# shell scripts: a `docker run` / `docker create` command (not a comment, not a quoted message) takes the expansion that vanishes when HUMEMOPS_JOB is unset
SH_LABEL = '${HUMEMOPS_JOB:+--label "humemops.job=$HUMEMOPS_JOB"}'
_SH_SITE = re.compile(
    r"(?:^[ \t]*|[=(] ?|\$\(|(?:&&|\|\||[;|])[ \t]*)docker (?:run|create)(?= |$)", re.M
)  # a command start, indented or not
# the generators are format strings: their braces are doubled
_GEN_LABEL = SH_LABEL.replace("{", "{{").replace("}", "}}")
MIN_SH_SITES = 15
MIN_GEN_SITES = 2


def _census(paths, label):
    sites, bare = 0, []
    for p in paths:
        text = p.read_text()
        for m in _SH_SITE.finditer(text):
            line_start = text.rfind("\n", 0, m.start()) + 1
            if text[line_start : m.start()].lstrip().startswith("#"):
                continue
            sites += 1
            if not text[m.end() : m.end() + len(label) + 2].lstrip().startswith(label):
                bare.append(f"{p.relative_to(HERE).as_posix()}:{text.count(chr(10), 0, m.start()) + 1}")
    return sites, bare


def test_the_shell_census_sees_every_command_form(tmp_path):
    f = tmp_path / "forms.sh"
    f.write_text(
        "\n".join(
            [
                "docker run --rm x",  # a bare command
                "    docker run --rm x",  # indented (inside a function or an if)
                "\tdocker create x",  # tab-indented
                "cid=$(docker run -d x)",  # command substitution
                "true && docker run --rm x",  # after &&
                "a; docker run --rm x",  # after ;
                "x || docker run --rm x",  # after ||
                "cmd | docker run -i x",  # after a pipe
                "  # docker run in a comment",  # a comment: not a site
                'echo "then call docker run yourself"',  # a quoted message: not a site
            ]
        )
        + "\n"
    )
    found = [
        line for line in f.read_text().splitlines() if _SH_SITE.search(line) and not line.lstrip().startswith("#")
    ]  # _census skips comments the same way
    assert len(found) == 8, found


def test_every_docker_run_in_the_shell_scripts_carries_the_job_label():
    paths = [
        p
        for p in sorted(HERE.rglob("*.sh"))
        if not any(part in ("results", "runs", "evidence", "repros") for part in p.relative_to(HERE).parts)
    ]
    sites, bare = _census(paths, SH_LABEL)
    assert sites >= MIN_SH_SITES, (
        f"found {sites} shell docker run/create sites, expected at least {MIN_SH_SITES}: the census regex no longer matches the tree"
    )
    assert not bare, f"{len(bare)} of {sites} shell docker run/create sites lack the HUMEMOPS_JOB label: {bare}"


def test_every_docker_run_in_the_stage_generator_templates_carries_the_job_label():
    sites, bare = _census([HERE / "make_2611_stages.py", HERE / "make_post1_rerun_stages.py"], _GEN_LABEL)
    assert sites >= MIN_GEN_SITES, (
        f"found {sites} generator docker run/create sites, expected at least {MIN_GEN_SITES}: the census regex no longer matches the templates"
    )
    assert not bare, f"{len(bare)} of {sites} generator docker run/create sites lack the HUMEMOPS_JOB label: {bare}"


def test_the_shell_label_vanishes_when_the_job_is_unset_and_survives_set_u():
    script = f"set -u; echo docker run {SH_LABEL} --rm img"
    for env, want in (
        ({}, "docker run --rm img"),
        ({"HUMEMOPS_JOB": JOB}, f"docker run --label humemops.job={JOB} --rm img"),
    ):
        e = {k: v for k, v in os.environ.items() if k != "HUMEMOPS_JOB"} | env
        r = subprocess.run(["bash", "-c", script], env=e, capture_output=True, text=True, check=True)
        assert r.stdout.strip() == want
