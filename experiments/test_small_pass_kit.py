"""The kit of the next small pass (research/studies/small-pass-20270102, humemai/mmdbbench#794, #993, #1065) against the roster of small_pass.py.

The kit of the run before it, small-pass-20261227, is sealed: only its seal is checked here."""

import fnmatch
import json
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "..", "research", "studies", "small-pass-20270102")
SEALED_KIT = os.path.join(HERE, "..", "research", "studies", "small-pass-20261227")
for p in (HERE, os.path.join(HERE, "text_search_lane"), os.path.join(HERE, "table_lanes")):
    if p not in sys.path:
        sys.path.insert(0, p)
import small_pass as sp  # noqa: E402

LANE_VAR = {
    "table": "TL_BACKENDS",
    "document": "DL_BACKENDS",
    "graph": "GL_BACKENDS",
    "key_value": "KV_BACKENDS",
    "lifecycle": "LL_BACKENDS",
    "text_search": "TX_BACKENDS",
    "time_series": "TS_BACKENDS",
    "vector": "VEC_ARMS",
    "cross_model": "CM_BACKENDS",
}


def config():
    out = {}
    for line in open(os.path.join(KIT, "config.env"), encoding="utf-8"):
        m = re.match(r'^([A-Z_0-9]+)=(?:"([^"]*)"|([^\s#]+))', line.strip())
        if m:
            out[m.group(1)] = m.group(2) if m.group(2) is not None else m.group(3)
    return out


def test_every_lane_passes_the_engines_of_the_roster_explicitly():
    c = config()
    for lane, var in LANE_VAR.items():
        assert c[var] == sp.backends(lane), (lane, var)


# the roster's lane names as the kit names them in LANES
KIT_LANE = {
    "table": "table",
    "document": "document",
    "graph": "graph",
    "key_value": "kv",
    "lifecycle": "lifecycle",
    "text_search": "text",
    "time_series": "ts",
    "cross_model": "cross_model",
    "vector": "vector",
}


# the graph lane on the schema and data of one suite (#993): extra lanes of the mixed pass
GRAPH_SUITES = {"graph_lsqb", "graph_snb", "graph_snb_bi"}


def run_ab_text():
    with open(os.path.join(KIT, "run_ab.sh"), encoding="utf-8") as fh:
        return fh.read()


def claims():
    with open(os.path.join(KIT, "claims.tsv"), encoding="utf-8") as fh:
        head, *lines = fh.read().splitlines()
    return [dict(zip(head.split("\t"), x.split("\t"), strict=True)) for x in lines]


def shell_function(name):
    text = run_ab_text()
    start = text.index(f"\n{name}() {{") + 1
    return text[start : text.index("\n}\n", start) + 2]


def test_every_lane_runs_on_one_host():
    """No label is split: every step over many lanes is one claim, and each lane and suite is in LANES once."""
    c = config()
    assert GRAPH_SUITES | {"graph"} <= set(c["LANES"].split()) and len(set(c["LANES"].split())) == len(
        c["LANES"].split()
    )
    assert not [r["out"] for r in claims() if "." in r["out"]]
    assert "LANES_GRAPH" not in run_ab_text() and "host group" not in run_ab_text()


def test_the_claims_fit_the_host():
    """8 fast and 12 slow cores without hyper-threading, 62 GB. The timed hours have no limit (rule 15)."""
    fast, slow = 8, 12
    for r in claims():
        if r["cpu"] == "all":
            assert (r["memory_gb"], r["expect_gb"]) == ("56", "52"), r["out"]
        else:
            assert int(r["cpu"]) <= (fast if r["core_type"] == "performance" else slow), r["out"]
        assert int(r["expect_gb"]) <= int(r["memory_gb"]) <= 59, r["out"]


@pytest.mark.parametrize(
    "work, docker, one_fs, ok, short",
    [
        (550, 550, True, True, []),
        (549, 549, True, False, ["one filesystem"]),
        (450, 100, False, True, []),
        (449, 100, False, False, ["work folder"]),
        (450, 99, False, False, ["docker's data root"]),
    ],
)
def test_setup_checks_the_disk_of_the_work_folder_and_of_docker(work, docker, one_fs, ok, short):
    fakes = f"""
docker() {{ echo /dockerroot; }}
free_gb() {{ [ "$1" = /dockerroot ] && echo {docker} || echo {work}; }}
stat() {{ [ "$3" = /dockerroot ] && echo {1 if one_fs else 2} || echo 1; }}
"""
    script = fakes + shell_function("check_disk") + "\ncheck_disk 450 100"
    p = subprocess.run(
        ["bash", "-c", script], env={"PATH": os.environ["PATH"], "WORK_ROOT": "/work"}, capture_output=True, text=True
    )
    assert p.returncode == (0 if ok else 4), p.stdout + p.stderr
    for words in short:
        assert "SHORT" in p.stdout and words in p.stdout


def test_the_work_folder_is_a_setting_or_the_first_disk_with_room(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()

    def pick(free_a, **extra):
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "WORK_DISKS": f"{a} {b}", **extra}
        fake = f'df() {{ case "$3" in {a}) echo; echo x x x {free_a} ;; *) echo; echo x x x 999 ;; esac; }}; '
        out = subprocess.run(
            ["bash", "-euc", fake + '. ./config.env; echo "$WORK_ROOT"'],
            cwd=KIT,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        return out.stdout.strip()

    name = "build-scratch/small-pass-20270102"
    assert pick(999) == f"{a}/{name}"
    assert pick(10) == f"{b}/{name}"
    assert pick(549) == f"{b}/{name}"  # room for the work folder but not for docker's volumes beside it
    assert pick(999, WORK_ROOT="/x") == "/x"
    (a / name).mkdir(parents=True)
    assert pick(10) == f"{b}/{name}"  # a folder that `setup` never passed does not hold the choice
    (a / name / ".work-root").touch()
    assert pick(10) == f"{a}/{name}"  # a folder in use stays when its disk fills


def test_snb_interactive_has_no_arm_without_the_view_and_snb_bi_has_all_of_them():
    c = config()
    assert c["SNB_BACKENDS"].split(",") == [b for b in c["GL_BACKENDS"].split(",") if not b.endswith("_nogav")]
    got = {}
    for lane in ("graph", "graph_lsqb", "graph_snb", "graph_snb_bi"):
        script = shell_function("graph_def") + f'\ngraph_def {lane}; echo "$GBACKS"'
        env = {"PATH": os.environ["PATH"], "GL_BACKENDS": c["GL_BACKENDS"], "SNB_BACKENDS": c["SNB_BACKENDS"]}
        got[lane] = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=True).stdout
    assert got["graph_snb"].strip() == c["SNB_BACKENDS"]
    assert {got[x].strip() for x in ("graph", "graph_lsqb", "graph_snb_bi")} == {c["GL_BACKENDS"]}


def test_every_claim_is_a_label_of_the_kit_and_comes_after_the_claims_it_needs():
    rows = claims()
    labels = [r["out"] for r in rows]
    assert len(set(labels)) == len(labels)
    run_ab = run_ab_text()
    arms = re.findall(r"^    ([a-z_*|\- ]+?)\)", run_ab[run_ab.index("\nrun() {") :], re.M)
    patterns = [p.strip() for a in arms for p in a.split("|") if p.strip() != "*"]
    for n, r in enumerate(rows):
        step = r["out"]
        assert any(fnmatch.fnmatchcase(step, p) for p in patterns), r["out"]
        assert set(filter(None, r["after"].split(","))) <= set(labels[:n]), (r["out"], r["after"])
        assert r["timed"] == ("yes" if step in ("loads", "vector-build") or step.startswith("mixed-par") else "no"), r[
            "out"
        ]
        assert float(r["est_hours"]) > 0


def test_the_data_labels_load_every_engine_of_every_lane_once():
    """A lane split into engine groups must not lose or repeat an engine."""
    c = config()
    groups = {}
    for r in claims():
        lane, sep, group = r["out"].partition("-data")
        if sep:
            groups.setdefault(lane, []).append(group.lstrip("-"))
    assert set(groups) == set(c["LANES"].split()) - {"vector"}
    lists = {"table": "TL_BACKENDS", "document": "DL_BACKENDS", "text": "TX_BACKENDS", "cross_model": "CM_BACKENDS"}
    for lane, var in lists.items():
        got = []
        for g in groups[lane]:
            script = shell_function("engines_of") + '\nengines_of "$1" "$2"'
            out = subprocess.run(["bash", "-c", script, "sh", c[var], g], capture_output=True, text=True, check=True)
            got += out.stdout.split()
        assert sorted(got) == sorted(c[var].split(",")), lane
    for lane in set(groups) - set(lists):
        assert groups[lane] == [""], lane


def test_every_lane_of_the_roster_is_in_the_kit_or_left_out_with_an_open_issue():
    """A lane that drops out of the pass must say why with an issue number: it cannot be left out silently (cross_model was, until #794)."""
    c = config()
    lanes = set(c["LANES"].split())
    left = dict(x.split(":", 1) for x in c.get("LANES_LEFT_OUT", "").split())
    assert set(sp.ROSTER) <= set(KIT_LANE), "a lane of the roster has no kit name here"
    assert set(KIT_LANE.values()) | GRAPH_SUITES >= lanes, "LANES names a lane the roster does not have"
    assert GRAPH_SUITES <= lanes, "a graph suite of #993 is not in the pass"
    for lane in sp.ROSTER:
        k = KIT_LANE[lane]
        assert k in lanes or re.fullmatch(r"#\d+", left.get(k, "")), (
            lane,
            "is neither in LANES nor in LANES_LEFT_OUT as `lane:#N`",
        )
        assert not (k in lanes and k in left), (lane, "is in LANES and in LANES_LEFT_OUT")


def test_the_cross_model_lane_is_in_the_pass_with_its_roster_engines_and_the_data_label():
    c = config()
    assert "cross_model" in c["LANES"].split() and "cross_model" not in c["FIRST_CAP_LANES"].split()
    assert c["CM_BACKENDS"] == sp.backends("cross_model")
    assert "cross_model) CLI=$E/cross_model_lane/cross_model_cli.py" in run_ab_text()
    assert any(r["out"].startswith("cross_model-data") for r in claims())
    assert "is not built" not in open(os.path.join(KIT, "README.txt"), encoding="utf-8").read()


def test_the_scripts_parse():
    assert subprocess.run(["bash", "-n", os.path.join(KIT, "run_ab.sh")]).returncode == 0
    for f in ("dry_run.py", "smoke_check.py", "fast_cores.py"):
        compile(open(os.path.join(KIT, f), encoding="utf-8").read(), f, "exec")


def test_the_two_embedded_arcadedb_wheels_are_named_and_differ():
    c = config()
    import arcadedb_build as ab

    # the wheels are the ones the lanes pin (the bindings release that carries the engine, e.g. 26.12.1.post1), never a copy of the engine version
    assert c["JVM_WHEEL"] == ab.wheel_dep("jvm") and c["NATIVE_WHEEL"] == ab.wheel_dep("native")
    assert (
        c["KV_ARCADE_PACKAGE"] == c["JVM_WHEEL"]
    )  # the key-value wrapper defaults to the native wheel, the driver holds the JVM one
    assert c["ARCADEDB_VERSION"] == ab.RELEASE
    native = set(c["NATIVE_EMBEDDED_BACKENDS"].split(","))
    assert "arcadedb_embedded_native" in native and ab.VERSIONS["key_value"][("embedded", "native")] in native


def test_the_document_size_is_the_small_size_of_the_lane():
    c = config()
    wrapper = open(os.path.join(HERE, "document_lanes", "run_ab.sh"), encoding="utf-8").read()
    assert c["DL_K"] == re.search(r"\$\{DL_K:-(\d+)\}", wrapper).group(1) == "500000"


def test_the_nq_folder_gets_the_published_files_and_the_checked_vectors(tmp_path):
    """The hybrid class (T08) runs only when the vectors are in the data root: `link_nq` puts them there, and refuses files with other hashes."""
    import hashlib

    src, vec, data = tmp_path / "nq", tmp_path / "vectors", tmp_path / "data"
    (src / "qrels").mkdir(parents=True), vec.mkdir(), data.mkdir()
    for f in ("corpus.jsonl", "queries.jsonl"):
        (src / f).write_text("{}\n")
    for f in ("corpus.f32", "queries.f32"):
        (vec / f).write_bytes(f.encode())
    (data / "nq").symlink_to(src)  # what an older kit left
    text = open(os.path.join(KIT, "run_ab.sh"), encoding="utf-8").read()
    fn = text[text.index("link_nq() {") : text.index("# the arms of a lane that run on the native wheel")]
    env = {
        "PATH": os.environ["PATH"],
        "TX_DATA": str(data),
        "TX_BEIR_NQ": str(src),
        "TX_NQ_VECTORS": str(vec),
        "TX_NQ_CORPUS_F32_SHA256": hashlib.sha256(b"corpus.f32").hexdigest(),
        "TX_NQ_QUERIES_F32_SHA256": hashlib.sha256(b"queries.f32").hexdigest(),
    }
    assert subprocess.run(["bash", "-c", fn + "\nlink_nq"], env=env).returncode == 0
    assert (data / "nq" / "vectors" / "corpus.f32").read_bytes() == b"corpus.f32"
    assert (data / "nq" / "corpus.jsonl").exists() and (data / "nq" / "qrels").is_dir()
    assert sorted(os.listdir(src)) == ["corpus.jsonl", "qrels", "queries.jsonl"]  # nothing was written into the source
    (vec / "corpus.f32").write_bytes(b"other")
    assert subprocess.run(["bash", "-c", fn + "\nlink_nq"], env=env, capture_output=True).returncode == 4


@pytest.mark.parametrize("kit", [KIT, SEALED_KIT])
def test_the_seal_matches(kit):
    assert subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=kit).returncode == 0


def test_the_native_arms_are_named_per_lane_and_lifecycle_has_all_four_arcadedb_versions():
    c = config()
    for arm in ("arcadedb_embedded", "arcadedb_embedded_native", "arcadedb", "arcadedb_server_native"):
        assert arm in c["LL_BACKENDS"].split(",")
    run_ab = open(os.path.join(KIT, "run_ab.sh"), encoding="utf-8").read()
    assert "--clients 1,8,32" not in run_ab  # the key-value cells are the planner's
    assert "vector) echo arcadedb_native" in run_ab and "kv) echo arcadedb ;;" in run_ab
    assert "LL_BACKENDS=arcadedb_embedded_native" in run_ab and 'timeout "$SMOKE_TIMEOUT_S"' in run_ab
    assert int(c["SMOKE_TIMEOUT_S"]) > 0


def test_the_dry_run_counts_both_parts_of_the_queue(tmp_path, capsys):
    import importlib.util

    sys.path.insert(0, os.path.join(HERE, "table_lanes"))
    spec = importlib.util.spec_from_file_location("kit_dry_run", os.path.join(KIT, "dry_run.py"))
    dr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dr)
    one = "sqlite/document_oltp/openalex_small/D01@-"
    many = [f"sqlite/document_oltp/openalex_small/D01.{n}clients@-" for n in (1, 2, 4)]
    work = tmp_path / "document"
    work.mkdir()
    needed = dict.fromkeys([one, *many], 3)
    (work / "schedule.json").write_text(json.dumps({"peaks_mb": dict.fromkeys(needed, 2048), "needed": needed}))
    out = tmp_path / "cells.tsv"
    assert (
        dr.main([HERE, str(out), f"document={work}"]) == 0
    )  # no old rows: the tests without a client count have no hours
    lines = [x.split("\t") for x in out.read_text().splitlines()[1:]]
    assert {x[1]: (x[8], x[5], x[6]) for x in lines} == {
        one: ("one", "", "all"),
        **{c: ("clients", "70.0", "floor") for c in many},
    }
    assert "part `clients`: 3 cells, 0.2 run-hours" in capsys.readouterr().out


def test_the_kit_pins_equal_the_pins_of_the_lanes():
    """Every ArcadeDB wheel a lane's run_ab.sh pins is the kit's JVM or native wheel: a kit that names another one fails the union of the lanes' packages (mixed_pass.deps) and goes stale silently (#894)."""
    import glob

    c = config()
    allowed = {c["JVM_WHEEL"], c["NATIVE_WHEEL"]}
    found = set()
    for sh in glob.glob(os.path.join(HERE, "*", "run_ab.sh")):
        for m in re.finditer(r"(arcadedb(?:-jvm)?==[0-9][0-9A-Za-z.]*)", open(sh, encoding="utf-8").read()):
            found.add(m.group(1))
    assert found and found <= allowed, (sorted(found), sorted(allowed))
    assert c["KV_ARCADE_PACKAGE"] == c["JVM_WHEEL"]


def test_the_text_data_set_of_the_kit_schedules_every_query_type():
    """mmdbbench#916: the kit's data set for the text lane held two of the eight types."""
    import text_search_cells as tsc

    config = open(os.path.join(KIT, "config.env"), encoding="utf-8").read()
    keys = re.search(r"^TX_DATASETS=(\S+)", config, re.M)[1].split(",")
    configs = re.search(r"^TX_CONFIGS=(\S+)", config, re.M)[1].split(",")
    got = {
        tsc.split_workload(c["workload"])[0]
        for k in keys
        for c in tsc.cell_list(["sqlite"], tsc.data.DATASETS[k]["scale"], configs=configs)
        if c["lane"] == tsc.LANE_QUERY
    }
    assert got == set(tsc.data.CLASS_OPS)


def test_the_t08_passage_set_of_the_data_set_is_the_one_the_kit_checks(tmp_path):
    """The hybrid class searches a fixed part of NQ (#887): `text-data` refuses a `params.json` that records another set than the pinned one."""
    config = open(os.path.join(KIT, "config.env"), encoding="utf-8").read()
    text = run_ab_text()
    n = re.search(r"^TX_T08_PASSAGES=(\d+)$", config, re.M)[1]
    sha = re.search(r"^TX_T08_IDS_SHA256=([0-9a-f]{64})$", config, re.M)[1]
    definition = open(os.path.join(HERE, "text_search_lane", "text_search_data.py"), encoding="utf-8").read()
    assert f'"hybrid_passages": {int(n):_},' in definition
    fn = text[text.index("check_t08_set() {") : text.index("# the arms of a lane that run on the native wheel")]
    env = dict(os.environ, TX_WORK=str(tmp_path), TX_T08_PASSAGES=n, TX_T08_IDS_SHA256=sha)
    for got, code in ((sha, 0), ("0" * 64, 1), (None, 1)):
        hybrid = {"hybrid": {"passages": int(n), "ids_sha256": got}} if got else {}
        (tmp_path / "params.json").write_text(json.dumps({"datasets": {"nq": hybrid}}))
        assert subprocess.run(["bash", "-c", fn + "\ncheck_t08_set"], env=env, capture_output=True).returncode == code


def test_the_memory_budget_follows_from_the_host():
    """#794: no host sets the budget, so without this the run would stop at `loads`, after the preparation."""
    show = '. ./config.env; echo "$QUEUE_BUDGET_GB $QUEUE_MARGIN_MB"'
    env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"]}
    out = subprocess.run(["bash", "-euc", show], cwd=KIT, env=env, capture_output=True, text=True, check=True).stdout
    with open("/proc/meminfo") as f:
        total = int(re.search(r"^MemTotal:\s+(\d+)", f.read(), re.M).group(1))
    assert out.split() == [str(total // 1048576 - 5), "1024"]


def test_the_queue_labels_need_the_memory_shape():
    body = (
        "set -u\n"
        + subprocess.run(
            ["sed", "-n", "/^need_shape()/,/^}/p", os.path.join(KIT, "run_ab.sh")],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    env = {"PATH": os.environ["PATH"], "QUEUE_BUDGET_GB": "56", "QUEUE_MARGIN_MB": "256"}
    assert "need_shape" in body and subprocess.run(["bash", "-c", body + "need_shape"], env=env).returncode == 0
    del env["QUEUE_MARGIN_MB"]
    assert subprocess.run(["bash", "-c", body + "need_shape"], env=env, capture_output=True).returncode != 0


def test_the_sample_check_has_a_claim_after_text_data():
    """#857: the results page needs the comparison of the sample with all judged questions, so the kit makes it."""
    check = next(r for r in claims() if r["out"] == "sample-check")
    assert check["after"].startswith("text-data")
    assert "sample-check)" in run_ab_text()
    lane = open(os.path.join(HERE, "text_search_lane", "run_ab.sh"), encoding="utf-8").read()
    assert "sample-check) cli sample-check" in lane


def test_the_work_folder_is_not_the_one_of_the_trials():
    """#794: stores, calibration peaks, and the vector schedule of the trials must not be reused."""
    assert config()["WORK_NAME"] == os.path.basename(os.path.normpath(KIT))


def test_every_lane_plan_reads_the_calibration_walls_and_the_kit_plans_again_after_calibrate():
    """#794: without it the queue order and the hours of mixed-balance come from the placeholder wall."""
    for lane in ("table", "document", "key_value", "lifecycle", "time_series", "text_search", "cross_model", "graph"):
        folder = {"table": "table_lanes", "document": "document_lanes", "graph": "graph_lanes"}.get(
            lane, f"{lane}_lane"
        )
        with open(os.path.join(HERE, folder, f"{lane}_cli.py"), encoding="utf-8") as fh:
            assert "calibration=core.calibration_stats(rows)" in fh.read(), lane
    with open(os.path.join(KIT, "run_ab.sh"), encoding="utf-8") as fh:
        case = fh.read().split("\n        mixed-calibrate) ", 1)[1].split("\n        mixed-plan) ", 1)[0]
    plan = 'lane_plan "$l"'
    assert case.index(plan) < case.index('"${MX[@]}" calibrate') < case.rindex(plan)


def test_the_old_rows_are_outside_the_work_folder_and_the_sample_check_file_is_a_result():
    with open(os.path.join(KIT, "run_ab.sh"), encoding="utf-8") as fh:
        run = fh.read()
    with open(os.path.join(KIT, "config.env"), encoding="utf-8") as fh:
        old = [x for x in fh.read().splitlines() if x.startswith("OLD_ROWS_ROOT=")]
    assert old and "WORK_ROOT" not in old[0] and "$WORK_ROOT/old" not in run
    assert 'cp "$TX_WORK"/sample_check_*.json "$R"/' in run


def test_thread_audit_uses_only_the_mixed_one_client_share():
    run = run_ab_text()
    audit = run.split("audit_threads() {", 1)[1].split("\n}\n", 1)[0]
    assert "w.worker_sets(w.MIXED_ONE_CLIENT_CORES)" in audit
    assert "EIGHT_CLIENT_CORES" not in audit
    assert "len(cpus) - share <= THREAD_TOLERANCE" in audit
    assert "cpus[:share]" in audit
    assert audit.count('run --share "$one"') == 2
    plan = next(r for r in claims() if r["out"] == "mixed-plan")
    assert (plan["cpu"], plan["core_type"]) == ("8", "performance")


def test_dry_run_needs_the_new_vector_schedule(tmp_path):
    run = run_ab_text()
    fn = re.search(r"^require_vector_plan\(\) \{.*?^\}\n", run, re.S | re.M).group(0)
    arm = run.split("\n    dry-run)\n", 1)[1].split(";;", 1)[0]
    assert arm.index("require_vector_plan || return") < arm.index(' --vector "$VEC_DIR/schedule-three.json"')
    (tmp_path / "schedule.json").write_text("{}")
    script = fn + 'VEC_DIR="$1"; require_vector_plan'
    for expected in (4, 0):
        p = subprocess.run(["bash", "-c", script, "sh", str(tmp_path)], capture_output=True, text=True)
        assert p.returncode == expected
        if expected:
            assert "OUT=vector-plan" in p.stdout
            (tmp_path / "schedule-three.json").write_text("{}")


def test_fixed_sample_guard_rejects_stale_queues_before_balance_and_timing(tmp_path):
    run = run_ab_text()
    fn = re.search(r"^fixed_three\(\) \{.*?^\}\n", run, re.S | re.M).group(0)
    for label, action in (("mixed-balance", "balance"), ("mixed-par | mixed-par-clients", "parallel")):
        arm = run.split("\n        " + label + ")", 1)[1].split("\n        esac", 1)[0]
        assert arm.index("fixed_three ") < arm.index('"${MX[@]}" ' + action)
    assert "$VEC_DIR/schedule.json" not in run and 'plan --needed 3 --out "$VEC_DIR/schedule-three.json"' in run
    assert "extra=(--needed 3 " in run
    queue = tmp_path / "queue.json"
    import argparse
    import shared_queue as sq

    parser = argparse.ArgumentParser()
    sq.add_needed_args(parser)
    good = sq.build_queue(["a", "aa"], 1, tries=1, **sq.needed_kwargs(parser.parse_args(["--needed", "3"])))
    for q in (good, dict(good, needed_spread=5, spread_limit=0.05), {"needed": {"a": 3, "aa": 5}}, {"needed": {}}):
        queue.write_text(json.dumps(q))
        p = subprocess.run(["bash", "-c", fn + 'fixed_three "$1"', "sh", str(queue)], capture_output=True, text=True)
        assert (p.returncode == 0) == (q == good), p.stderr
        if q != good:
            assert "three valid runs" in p.stderr


def test_the_timed_pass_runs_only_queues_that_mixed_balance_passed():
    run = run_ab_text()
    assert [r["out"] for r in claims() if r["timed"] == "yes"] == [
        "loads",
        "vector-build",
        "mixed-par",
        "mixed-par-clients",
    ]
    par = run.split("\n        mixed-par | mixed-par-clients)\n", 1)[1].split("\n        esac", 1)[0]
    assert par.index("balance_passed || return 4") < par.index('"${MX[@]}" parallel')
    case = run.split("\n        mixed-balance)\n", 1)[1].split("\n        mixed-par | ", 1)[0]
    assert case.index('rm -f "$Q/balance.passed"') < case.index(" balance ") < case.index('mv "$Q/balance.passed.new"')
    for action in ("calibrate", "plan", "balance", "parallel"):
        calls = [x for x in run.splitlines() if f'"${{MX[@]}}" {action} ' in x]
        assert calls and all('--part "$p"' in x for x in calls), action


def test_every_untimed_step_has_the_memory_of_a_timed_cell():
    """A served engine's container and an embedded engine's process load, index and check under one figure per lane: the cap of its timed cells."""
    names = ("MEM_GB_CELL", "MEM_GB_UNTIMED", "MEM_GB_TEXT", "MEM_GB_CM_UNTIMED", "MEM_GB_GRAPH_UNTIMED")
    script = '. "$1" && echo ' + " ".join(f"${n}" for n in names)
    out = subprocess.run(["bash", "-c", script, "sh", os.path.join(KIT, "config.env")], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    got = dict(zip(names, out.stdout.split(), strict=True))
    assert set(got.values()) == {got["MEM_GB_CELL"]}, got


def test_a_data_label_refuses_to_run_where_no_memory_scope_can_be_made(tmp_path):
    text = open(os.path.join(KIT, "run_ab.sh"), encoding="utf-8").read()
    fn = text[text.index("need_scope() {") : text.index("# The pinned TSBS generator")]
    fake = tmp_path / "systemd-run"
    fake.write_text("#!/bin/sh\necho 'Failed to connect to the user manager' >&2\nexit 1\n")
    fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "OUT": "kv-data"}
    script = f'EXP() {{ echo "{HERE}"; }}\n{fn}\nneed_scope'
    p = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=120)
    assert p.returncode == 4 and "refused" in p.stdout and "Failed to connect" in p.stdout, p.stdout + p.stderr
    for name in ("data_start", "smoke", "audit_threads"):
        body = text[text.index(f"\n{name}() {{") :]
        assert "need_scope || return $?" in body[: body.index("\n}\n")], name
    for name in ("prep_label", "data_label", "loads"):
        body = text[text.index(f"\n{name}() {{") :]
        assert "data_start || return $?" in body[: body.index("\n}\n")], name
    for label in ("graph-inputs)", "sample-check)"):
        arm = text[text.index("\n    " + label) :]
        assert "data_start || return $?" in arm[: arm.index(";;")], label


def test_a_done_marker_counts_only_for_the_harness_and_its_load_commits(tmp_path):
    with open(os.path.join(KIT, "run_ab.sh"), encoding="utf-8") as f:
        fn = re.search(r"^kept\(\) \{.*?^\}\n", f.read(), re.S | re.M).group(0)
    marker = tmp_path / "engine"
    for text, code in (("new\n", 0), ("earlier\n", 0), ("recheck\n", 0), ("other\n", 1), ("", 1), (None, 1)):
        marker.unlink(missing_ok=True)
        if text is not None:
            marker.write_text(text)
        env = {
            "PATH": os.environ["PATH"],
            "MMDB_HARNESS_COMMIT": "new",
            "LOADS_SHA": "earlier",
            "RECHECK_SHA": "recheck",
        }
        assert subprocess.run(["bash", "-c", fn + f"kept {marker}"], env=env).returncode == code, text
        env["LOADS_SHA"] = env["RECHECK_SHA"] = ""  # a kit that keeps nothing
        assert subprocess.run(["bash", "-c", fn + f"kept {marker}"], env=env).returncode == (
            code or int(text in ("earlier\n", "recheck\n"))
        )


def test_the_native_arms_of_the_graph_lanes_start_in_the_native_environment():
    """#1346: the native embedded build has an arm without the view too, and both are on the `arcadedb` wheel."""
    c = config()
    want = [b for b in c["GL_BACKENDS"].split(",") if b.startswith("arcadedb_embedded_native")]
    assert len(want) == 2 and set(want) <= set(c["NATIVE_EMBEDDED_BACKENDS"].split(","))
    fns = "\n".join(line for line in run_ab_text().splitlines() if line.startswith(("native_names()", "non_native()")))
    for lane in ("graph", "graph_lsqb", "graph_snb_bi"):
        script = fns + f"\nnon_native {c['GL_BACKENDS']} {lane}"
        left = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout.strip()
        assert sorted(left.split(",") + want) == sorted(c["GL_BACKENDS"].split(",")), lane
    assert '[[ "$b" == arcadedb_embedded_native* ]]' in shell_function("untimed")


def test_the_pass_runs_the_tests_with_and_without_a_client_count():
    """#1065: two queues, `one` first (a vector test with a client count takes the search setting of its test without one)."""
    text = run_ab_text()
    assert '\nPARTS="one clients"\n' in text
    assert "--part one" not in shell_function("run")  # every part comes from PARTS or from the label
    labels = [r["out"] for r in claims()]
    assert labels.index("mixed-par") < labels.index("mixed-par-clients")
    assert claims()[labels.index("mixed-par-clients")]["after"] == "mixed-par"


def test_one_engine_that_fails_does_not_keep_the_others_from_loading(tmp_path):
    script = (
        'once() { shift 2; "$@"; }\nuntimed() { echo "load $3"; [ "$3" != b ]; }\n'
        + shell_function("data_engines")
        + "\ndata_engines document a b c"
    )
    p = subprocess.run(
        ["bash", "-c", script], env={"PATH": os.environ["PATH"], "R": str(tmp_path)}, capture_output=True, text=True
    )
    assert p.returncode == 1 and [x for x in p.stdout.splitlines() if x.startswith("load ")] == [
        "load a",
        "load b",
        "load c",
    ]
    assert (tmp_path / "failed.tsv").read_text().split("\t")[:2] == ["document", "b"]


def test_the_vector_cells_install_the_wheels_of_the_other_cells():
    """`--arcadedb` of the vector lane is the version of the Python wheels, not of the engine."""
    assert "--arcadedb ${JVM_WHEEL##*==}" in shell_function("lane_specs")
    c = config()
    assert c["JVM_WHEEL"].split("==")[1] == c["NATIVE_WHEEL"].split("==")[1]


def test_the_smoke_runs_a_tpcc_cell_that_exists():
    """`--only` of table_cli matches a workload name exactly: a name without the client count selects no cell and the smoke scores nothing."""
    sys.path.insert(0, os.path.join(HERE, "table_lanes"))
    import table_tpcc

    assert f"--only {table_tpcc.workload_of(1)} " in shell_function("smoke")


def test_the_smoke_gives_the_client_cells_a_short_window():
    """With the registered 60 s window, the smoke of a lane with hundreds of client cells runs past its time limit (document: 504 cells)."""
    assert 'local -x MMDB_CLIENTS_RUN_S="${MMDB_CLIENTS_RUN_S:-1}"' in shell_function("smoke")


def test_the_persistent_environments_are_python_3_12_where_the_host_has_a_newer_one(tmp_path):
    """`uv init --bare` writes no .python-version, so `uv add` took the newest interpreter (3.15 on the laptop). A real `make_env`, with one small package."""
    script = shell_function("make_env") + '\nWORK_ROOT="$1"; make_env probe iniconfig==2.1.0'
    env = {**os.environ, "UV_PYTHON_PREFERENCE": "only-managed"}
    env.pop("UV_PYTHON", None)
    python = subprocess.run(
        ["bash", "-c", script, "sh", str(tmp_path)], env=env, capture_output=True, text=True, check=True
    ).stdout.strip()
    got = subprocess.run(
        [python, "-I", "-c", "import sys; print(sys.version_info[:2])"], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert got == "(3, 12)"
    assert (tmp_path / "env-probe" / ".python-version").read_text().strip() == "3.12"
