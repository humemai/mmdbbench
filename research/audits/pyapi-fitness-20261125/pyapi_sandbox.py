"""The sandbox and the scoring of one attempt. A script (the model's, or a reference solution) runs in a fresh process, in a fresh work directory
that holds a copy of the task's initial store, under bubblewrap (the file system read-only except the work directory, no network, own process
and IPC namespaces, empty environment with no API key), with a timeout. The interpreter is the one `uv run --with <the arm's pins or wheel>`
resolved (recorded in pyapi_env.json); the state is read afterwards by pyapi_ops.py in a second process of the same environment.

score_script(cell, task, script) is the one function that turns a script into a verdict: the same for a model and for a reference solution.
"""
import collections
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading

import pyapi_arms as A
import pyapi_p5store as S

HERE = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(HERE, "pyapi_env.json")
TEMPLATES = os.path.join(A.WORK_ROOT, "templates")
WORK = os.path.join(A.WORK_ROOT, "work")
RUN_TIMEOUT = int(os.environ.get("PYAPI_RUN_TIMEOUT", "90"))
OPS_TIMEOUT = 120
STDOUT_KEEP, STDERR_KEEP = 20000, 8000
LOCK = threading.Lock()


# ------------------------------------------------------------------------------------------------ environments
UV = shutil.which("uv")
UVCACHE = os.path.join(A.WORK_ROOT, "uv-cache")  # a cache of this study only: the sandbox may write to it, the user's own uv cache is never mounted writable
UV_PYTHONS = os.path.expanduser("~/.local/share/uv/python")


def uv_run(cell, argv):
    """`uv run --with <the cell's pins or wheel> python -I ARGV`: the one way a script or a helper starts."""
    return [UV, "run", "-q", "--no-project", "--isolated", "--python", A.PYTHON] + A.with_args(cell) + ["python", "-I"] + list(argv)


def resolve_env(cell):
    """Resolve the cell's environment once with the network (fills the study cache), and record Python and the packages."""
    code = ("import sys, json, importlib.metadata as m, sqlite3\n"
            "pk = sorted((d.metadata['Name'], d.version) for d in m.distributions())\n"
            "print(json.dumps({'python': sys.version.split()[0], 'sqlite_lib': sqlite3.sqlite_version, 'packages': pk}))")
    env = dict(os.environ, UV_CACHE_DIR=UVCACHE, UV_PYTHON_INSTALL_DIR=UV_PYTHONS)
    env.pop("ANTHROPIC_API_KEY", None)
    os.makedirs(UVCACHE, exist_ok=True)
    r = subprocess.run(uv_run(cell, ["-c", code]), capture_output=True, text=True, timeout=900, env=env, cwd=A.WORK_ROOT)
    if r.returncode != 0:
        raise SystemExit(f"cannot resolve the environment of {cell}: {r.stderr[-600:]}")
    rec = json.loads(r.stdout.strip().splitlines()[-1])
    rec["uv"] = subprocess.run([UV, "--version"], capture_output=True, text=True).stdout.strip()
    rec["command"] = " ".join(uv_run(cell, ["attempt.py"])).replace(UV, "uv")
    return rec


def load_env():
    return json.load(open(ENV_PATH)) if os.path.exists(ENV_PATH) else {}


def alias(cell):
    """In the dry run the `-after` cells share the environment and the store templates of the `-before` cells."""
    return cell.replace("-after", "-before") if A.STAND_IN else cell


def env_of(cell):
    e = load_env().get(alias(cell))
    if e is None:
        raise SystemExit(f"no environment recorded for {cell}: run pyapi_prepare.py envs")
    return e


# ------------------------------------------------------------------------------------------------ the sandbox
def bwrap(workdir, argv, ro=()):
    cmd = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--bind", workdir, workdir, "--bind", UVCACHE, UVCACHE,
           "--chdir", workdir, "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--setenv", "PATH", "/usr/bin:/bin",
           "--setenv", "HOME", workdir, "--setenv", "LANG", "C.UTF-8", "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--setenv", "UV_CACHE_DIR", UVCACHE,
           "--setenv", "UV_PYTHON_INSTALL_DIR", UV_PYTHONS, "--setenv", "UV_OFFLINE", "1", "--setenv", "UV_NO_PROGRESS", "1"]
    for p in ro:
        cmd += ["--ro-bind", p, p]
    return cmd + list(argv)


def _limits():
    import resource
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_sandboxed(cell, workdir, argv, timeout=RUN_TIMEOUT):
    """-> {rc, stdout, stderr, timed_out, ms}. argv is what follows `python -I`."""
    import time
    cmd = bwrap(workdir, uv_run(cell, argv), ro=[HERE])
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True, preexec_fn=_limits)
    timed_out = False
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = p.communicate()
    return {"rc": p.returncode, "stdout": (out or "")[-STDOUT_KEEP:], "stderr": (err or "")[-STDERR_KEEP:], "timed_out": timed_out,
            "ms": int(1000 * (time.time() - t0))}


def ops(cell, workdir, op, *args, timeout=OPS_TIMEOUT):
    spec = A.SPEC[cell]
    store = os.path.join(workdir, spec["store"])
    return run_sandboxed(cell, workdir, [os.path.join(HERE, "pyapi_ops.py"), spec["kind"], op, store] + [str(a) for a in args], timeout)


# ------------------------------------------------------------------------------------------------ stores
def seed_json(seed):
    d = {}
    for t in S.VERTS:
        d[t] = [[r[c] for c in S.COLS[t]] for _, r in sorted(seed.T[t].items())]
    for e in S.EDGES:
        d[e] = [list(x) for x in sorted(seed.E[e])]
    return d


def template_dir(cell, initial):
    return os.path.join(TEMPLATES, alias(cell), initial)


def build_templates(cell, seed):
    """One store per initial kind, built once with the arm's library (trusted code, same sandbox)."""
    out = {}
    for initial in ("seeded", "schema", "empty"):
        d = template_dir(cell, initial)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        sj = os.path.join(d, "_seed.json")
        json.dump(seed_json(seed), open(sj, "w"))
        r = ops(cell, d, {"seeded": "seed", "schema": "schema", "empty": "empty"}[initial], *([sj] if initial == "seeded" else []))
        os.remove(sj)
        shutil.rmtree(os.path.join(d, ".local"), ignore_errors=True)  # the engine's log directory under HOME: not part of a store
        if r["rc"] != 0:
            raise SystemExit(f"template {cell}/{initial} failed: {r['stderr'][-600:]}")
        out[initial] = sorted(os.listdir(d))
    return out


def stage(cell, task, workdir, seed):
    os.makedirs(workdir, exist_ok=True)
    if task["initial"] != "none":
        src = template_dir(cell, task["initial"])
        for name in os.listdir(src):
            s, d = os.path.join(src, name), os.path.join(workdir, name)
            shutil.copytree(s, d) if os.path.isdir(s) else shutil.copy2(s, d)
    for f in task.get("files", []):
        json.dump(seed_json(seed), open(os.path.join(workdir, f), "w"))


# ------------------------------------------------------------------------------------------------ verdicts
ANSWER_RE = re.compile(r"(?im)^[ \t]*ANSWER[ \t]*:[ \t]*(.*?)[ \t]*$")


def parse_answers(stdout):
    return [m.strip(" *_`") for m in ANSWER_RE.findall(stdout or "")]


def to_state(raw, tables):
    out, errs = {}, {}
    for t in tables:
        v = raw.get(t)
        if isinstance(v, dict) or v is None:
            errs[t] = (v or {}).get("error", "missing")
            out[t] = []
        else:
            out[t] = sorted((tuple(r) for r in v), key=S.skey)
    return out, errs


def diff_tables(want, got):
    out = {}
    for t in want:
        w, g = collections.Counter(want[t]), collections.Counter(got.get(t, []))
        miss, extra = list((w - g).elements()), list((g - w).elements())
        if miss or extra:
            out[t] = {"missing": len(miss), "extra": len(extra), "missing_sample": miss[:2], "extra_sample": extra[:2]}
    return out


def error_signature(stderr):
    """(type, signature) of the last exception line of a traceback, or (None, None)."""
    lines = [ln for ln in (stderr or "").strip().splitlines() if ln.strip()]
    for ln in reversed(lines):
        m = re.match(r"^([A-Za-z_][\w.]*(?:Error|Exception|Exit|Interrupt|Warning)?)(?::\s*(.*))?$", ln.strip())
        if m and not ln.startswith((" ", "\t")) and ("Error" in m.group(1) or "Exception" in m.group(1) or "Exit" in m.group(1)):
            msg = re.sub(r"0x[0-9a-fA-F]+|\d+", "N", (m.group(2) or ""))[:140]
            return m.group(1).split(".")[-1], f"{m.group(1).split('.')[-1]}: {msg}".strip()
    return None, None


def score_script(cell, task, script, seed, keep=False):
    """Run `script` for `task` on `cell` and return the verdict dict (never raises for a script's own failure)."""
    os.makedirs(WORK, exist_ok=True)
    workdir = tempfile.mkdtemp(prefix=f"{cell}-{task['id']}-", dir=WORK)
    v = {"cell": cell, "task": task["id"], "result": None, "error_type": None, "error_sig": None, "stderr_tail": "", "stdout_tail": "", "timed_out": False,
         "state_ok": None, "state_strict_ok": None, "answers_ok": None, "diff": None, "answers": [], "ms": 0, "runs": []}
    try:
        stage(cell, task, workdir, seed)
        open(os.path.join(workdir, "attempt.py"), "w").write(script)
        r = None
        for i in range(task["runs"]):
            r = run_sandboxed(cell, workdir, ["attempt.py"])
            v["ms"] += r["ms"]
            v["runs"].append({"rc": r["rc"], "ms": r["ms"], "timed_out": r["timed_out"]})
            if r["rc"] != 0 or r["timed_out"]:
                break
        v["stdout_tail"], v["stderr_tail"] = r["stdout"][-2000:], r["stderr"][-4000:]
        v["answers"] = parse_answers(r["stdout"])
        if r["timed_out"]:
            v["result"], v["timed_out"] = "timeout", True
            return v
        if r["rc"] != 0:
            v["result"] = "exception"
            v["error_type"], v["error_sig"] = error_signature(r["stderr"])
            return v
        if task.get("probe") == "schema":
            out = os.path.join(workdir, "_probe.json")
            pr = ops(cell, workdir, "probe", out)
            steps = json.load(open(out)) if os.path.exists(out) else {"error": pr["stderr"][-300:]}
            ok = (steps.get("counts") == {"Person": 2, "Memory": 1, "MENTIONS": 1} and all(steps.get(k) == "ok" for k in ("person1", "person2", "memory1", "link"))
                  and steps.get("dup_person") == "refused" and steps.get("dup_memory") == "refused")
            v["state_ok"] = v["state_strict_ok"] = ok
            v["diff"] = None if ok else {"probe": steps}
        else:
            out = os.path.join(workdir, "_state.json")
            sr = ops(cell, workdir, "state", out, ",".join(task["compare"]))
            if not os.path.exists(out):
                v["state_ok"] = v["state_strict_ok"] = False
                v["diff"] = {"state_read_failed": sr["stderr"][-300:]}
            else:
                raw = json.load(open(out))
                got, errs = to_state(raw, task["compare"])
                want = {t: [tuple(r) for r in task["final_state"][t]] for t in task["compare"]}
                strict = diff_tables(want, got)
                wn, gn = S.norm_state({**{t: [] for t in S.COLS}, **want}), S.norm_state({**{t: [] for t in S.COLS}, **got})
                norm = diff_tables({t: wn[t] for t in task["compare"]}, {t: gn[t] for t in task["compare"]})
                v["state_strict_ok"], v["state_ok"] = (not strict and not errs), (not norm and not errs)
                v["diff"] = ({"read_errors": errs} if errs else {}) | norm or None
        specs = task["answers"]
        if specs:
            got_a = v["answers"][-len(specs):] if len(v["answers"]) >= len(specs) else None  # the LAST len(specs) ANSWER lines are the answers
            v["answers_ok"] = got_a is not None and all(S.answer_ok(sp, g) for sp, g in zip(specs, got_a))
        else:
            v["answers_ok"] = True
        v["result"] = "correct" if v["state_ok"] and v["answers_ok"] else "wrong_both" if not v["state_ok"] and not v["answers_ok"] else \
            "wrong_state" if not v["state_ok"] else "wrong_answer"
        return v
    finally:
        if not keep:
            shutil.rmtree(workdir, ignore_errors=True)
        else:
            v["workdir"] = workdir
