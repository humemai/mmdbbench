"""Every `docker run` of the harness's own code carries `--memory`: a container with no limit charges its page cache (the copy of a store fills it) to no one, and takes memory the queue never
admitted from the runs beside it (measured: SurrealDB copy containers peaked at 39,189 MiB under a 36,864 MiB database cap). And every limit comes with no swap (`hostjob.memory_flags`): `--memory`
alone lets a server swap as much again, while an embedded database is killed at its limit (mmdbbench#794). Static: the files are parsed, no docker is run."""

import ast
import os
import re

import hostjob
import memory_peak

HERE = os.path.dirname(os.path.abspath(__file__))

# "file relative to experiments/:function" -> why this `docker run` has no `--memory` of its own. Add an entry only with a reason.
ALLOWED = {
    "runner.py:run_cell": "the bench client container: its limit is `client_caps` (`memory_flags`, built a few lines before the call)",
    "runner.py:jpype_version_in_image": "imports `jpype` in an image to read a version: no database, no volume, exits at once",
    "engine_pin.py:_docker": "reads a version or a jar listing out of an image: no database, no volume, exits at once",
    "version_pin_check.py:_installed": "reads a package version out of an image: no database, no volume, exits at once",
    "version_pin_check.py:check_runtime": "reads the server version out of an image: no database, no volume, exits at once",
    "durability_audit/kill9.py:served": "the kill -9 audit serves a throwaway PostgreSQL or Redis on a bind-mounted scratch directory: a standalone audit, not a cell of a pass",
}


def _engine_files():
    for dirpath, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for fn in sorted(files):
            if fn.endswith(".py") and not fn.startswith("test_"):
                yield os.path.join(dirpath, fn)


# Functions of the harness that put `docker` in front of their arguments.
WRAPPERS = {"_docker", "docker", "sh", "_sh"}


def _name(f):
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


def _const(e):
    return e.value if isinstance(e, ast.Constant) and isinstance(e.value, str) else None


def docker_runs(tree):
    """(line, function, has a memory limit from `memory_flags`) of each argument sequence that starts `"docker", "run"`: a list, or the positional arguments of a call (`_sh("docker", "run", ...)`)."""
    owner = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for c in ast.walk(fn):
                owner[id(c)] = fn.name  # the innermost function wins: ast.walk goes outer to inner
    out = []
    for n in ast.walk(tree):
        seq = n.elts if isinstance(n, ast.List) else n.args if isinstance(n, ast.Call) else None
        if (
            isinstance(n, ast.Call) and _name(n.func) in WRAPPERS
        ):  # `_docker("run", ...)`, `_docker(["run", ...])`, `_sh("docker", "run", ...)`
            args = list(n.args[0].elts if n.args and isinstance(n.args[0], ast.List) else n.args)
            seq = args if [_const(e) for e in args[:1]] == ["docker"] else [ast.Constant("docker"), *args]
        if not seq or [_const(e) for e in seq[:2]] != ["docker", "run"]:
            continue
        capped = any(isinstance(x, ast.Call) and _name(x.func) == "memory_flags" for x in ast.walk(n))
        out.append((n.lineno, owner.get(id(n), "<module>"), capped))
    return out


def test_every_docker_run_of_the_harness_has_a_memory_limit_or_a_reason_not_to():
    found, used, bad = 0, set(), []
    for path in _engine_files():
        rel = os.path.relpath(path, HERE)
        for line, fn, capped in docker_runs(ast.parse(open(path, encoding="utf-8").read(), path)):
            found += 1
            if capped:
                continue
            if f"{rel}:{fn}" in ALLOWED:
                used.add(f"{rel}:{fn}")
            else:
                bad.append(f"{rel}:{line} ({fn})")
    assert found >= 40, f"the scan found only {found} `docker run` calls: it no longer reads the code"
    assert not bad, (
        "docker run without --memory (use table_engines.copy_volume / HELPER_MEMORY, or add a reasoned entry to ALLOWED): "
        + ", ".join(bad)
    )
    assert used == set(ALLOWED), f"stale ALLOWED entries: {sorted(set(ALLOWED) - used)}"


def test_the_scan_sees_each_form_of_a_docker_run_call():
    src = (
        "def a(): return subprocess.run(['docker', 'run', *memory_flags('1g'), 'x'])\n"
        "def b(): return subprocess.run(['docker', 'run', 'x'])\n"
        "def c(): return _sh('docker', 'run', *memory_flags('1g'), 'x')\n"
        "def d(): return _sh('docker', 'run', 'x')\n"
        "def e(): return _docker('run', *memory_flags('1g'), 'x')\n"
        "def f(): return _docker('run', 'x')\n"
        "def g(): return _docker(['run', *memory_flags('1g'), 'x'])\n"
        "def h(): return _docker(['run', 'x'])\n"
        "def i(): return _docker('volume', 'create', 'x')\n"
    )
    seen = {fn: capped for _, fn, capped in docker_runs(ast.parse(src))}
    assert seen == {"a": True, "b": False, "c": True, "d": False, "e": True, "f": False, "g": True, "h": False}


# A memory flag of `docker run` written out, in any spelling (`--memory-limit` is an engine's own setting, not docker's).
RAW_FLAG = re.compile(r"--memory(-swap|-swappiness)?(=.*)?|--memory-reservation(=.*)?")


def raw_memory_flags(tree):
    """Lines of the string constants that are docker memory flags, and of the Engine API's `Memory` keys (`docker_api.create_and_start`)."""
    out = [n.lineno for n in ast.walk(tree) if RAW_FLAG.fullmatch(_const(n) or "")]
    out += [k.lineno for n in ast.walk(tree) if isinstance(n, ast.Dict) for k in n.keys if k and _const(k) == "Memory"]
    return sorted(out)


def test_no_memory_limit_is_written_without_the_swap_rule():
    bad = [
        f"{os.path.relpath(path, HERE)}:{line}"
        for path in _engine_files()
        if os.path.relpath(path, HERE) != "hostjob.py"
        for line in raw_memory_flags(ast.parse(open(path, encoding="utf-8").read(), path))
    ]
    assert not bad, "a memory limit not built by hostjob.memory_flags (a server would swap): " + ", ".join(bad)


def shell_flag(line, names):
    """The values given to the flags `names` on a shell line, as written (`"$MEM"` and `$MEM` are the same value)."""
    return [v.strip("\"'") for v in re.findall(rf"\s(?:{names})(?:\s+|=)(\"[^\"]*\"|'[^']*'|\S+)", line)]


def shell_line_has_no_swap(line):
    memory, swap = shell_flag(line, "--memory|-m"), shell_flag(line, "--memory-swap")
    return bool(memory) and swap == memory


def test_the_shell_guard_compares_the_two_values():
    assert shell_line_has_no_swap('docker run --memory "$MEM" --memory-swap "$MEM" x')
    assert shell_line_has_no_swap("docker run -m 4g --memory-swap=4g x")
    for bad in ("--memory-swap -1", "--memory-swap 8g", '--memory-swap "$OTHER"', ""):
        assert not shell_line_has_no_swap(f'docker run --memory "$MEM" {bad} x'), bad


def test_the_shell_scripts_give_the_same_rule():
    found, bad = 0, []
    for dirpath, _, files in os.walk(HERE):
        for fn in files:
            if not fn.endswith(".sh"):
                continue
            with open(os.path.join(dirpath, fn), encoding="utf-8") as fh:
                text = fh.read().replace("\\\n", " ")
            for line in text.splitlines():
                if re.search(r"docker (run|create)\b", line) and re.search(r"\s(--memory|-m)[ =]", line):
                    found += 1
                    if not shell_line_has_no_swap(line):
                        bad.append(os.path.relpath(os.path.join(dirpath, fn), HERE))
    assert found >= 4 and not bad, (found, bad)


def test_memory_flags_allow_no_swap():
    assert hostjob.memory_flags("4g") == ("--memory", "4g", "--memory-swap", "4g")
    assert hostjob.memory_flags(1024) == ("--memory", "1024", "--memory-swap", "1024")


def test_a_row_can_say_the_swap_a_server_could_use(tmp_path):
    d = tmp_path / "system.slice" / "docker-abc.scope"
    d.mkdir(parents=True)
    assert memory_peak.container_swap_max("abc", str(tmp_path)) is None  # not read is not "no swap"
    (d / "memory.swap.max").write_text("0\n")
    assert memory_peak.container_swap_max("abc", str(tmp_path)) == 0
    (d / "memory.swap.max").write_text("max\n")
    assert memory_peak.container_swap_max("abc", str(tmp_path)) == -1
    assert memory_peak.loosest_swap([None, 0]) == 0 and memory_peak.loosest_swap([0, 1073741824]) == 1073741824
    assert memory_peak.loosest_swap([0, -1]) == -1 and memory_peak.loosest_swap([None]) is None
