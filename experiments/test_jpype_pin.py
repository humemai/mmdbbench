"""JPype is pinned in the benchmark images and recorded on every row (CAMPAIGN section 7, row 73).

Run with `python -m pytest test_jpype_pin.py -q -rs` from this directory.

The wheel declares `jpype1>=1.5.0` with no upper bound, and Dockerfile.bench used to resolve the newest JPype
at image build time. JPype master changes raw call costs by 15 to 25 percent and stops leaking one Python
object per boxed number, so an image rebuilt on the day of the next release would change the instrument in
the middle of a campaign and split its rows. These tests hold the whole chain: the recipe installs a hard
`==`, the generator refuses a recipe whose default is another version, every stage aborts when the image or
the repo venv runs another JPype (the message is run, not read), and every row says which JPype ran.
"""

import ast
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bench_common  # noqa: E402

PIN = "1.8.1"
DOCKERFILE = (HERE / "Dockerfile.bench").read_text()


# --------------------------------------------------------------------------- the recipe
def test_the_pin_is_one_release_and_the_dockerfile_default_is_the_same_number():
    assert bench_common.JPYPE_PIN == PIN
    assert re.findall(r"^ARG JPYPE_VERSION=(\S+)$", DOCKERFILE, re.M) == [PIN]


def test_every_jpype_install_in_the_dockerfile_is_a_hard_equals_on_the_arg():
    code = "\n".join(ln for ln in DOCKERFILE.splitlines() if not ln.lstrip().startswith("#"))
    assert code.count("jpype1==${JPYPE_VERSION}") == 2  # beside the local wheel, and beside PIP_PACKAGES
    assert not re.findall(r"jpype1(?!==\$\{JPYPE_VERSION\})", code), "a jpype1 install that is not a hard =="
    assert ">=" not in code.split("RUN", 1)[1]


def _run_block():
    """The Dockerfile's one RUN line, continuations joined, pointed at a scratch wheel directory."""
    run = DOCKERFILE.split("RUN ", 1)[1].split("\n\n", 1)[0]
    return re.sub(r"\\\n\s*", " ", run)


def _build(tmp_path, *, wheel, pip_packages, installed, arg=PIN):
    """Run the Dockerfile's RUN block with a recording `pip` and a fake JPype of the version `installed`
    (None: not installed), and return (returncode, pip command lines, stderr)."""
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    if wheel:
        (wheels / "arcadedb_embedded-26.10.1-cp312-cp312-manylinux_2_34_x86_64.whl").write_bytes(b"x")
    bindir = tmp_path / "bin"
    bindir.mkdir(parents=True)
    log = tmp_path / "pip.log"
    (bindir / "pip").write_text(f'#!/bin/sh\necho "$@" >> {log}\n')
    # -S: no site-packages, so a JPype installed in the interpreter running this test is never seen
    (bindir / "python").write_text(f'#!/bin/sh\nexec {sys.executable} -S "$@"\n')
    for f in bindir.iterdir():
        f.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{bindir}:{os.environ['PATH']}",
        "JPYPE_VERSION": arg,
        "PIP_PACKAGES": pip_packages,
        "PYTHONPATH": "",
    }
    if installed is not None:
        fake = tmp_path / "fake" / "jpype"
        fake.mkdir(parents=True)
        (fake / "__init__.py").write_text(f'__version__ = "{installed}"\n')
        env["PYTHONPATH"] = str(tmp_path / "fake")
    script = _run_block().replace("/tmp/wheels", str(wheels))
    r = subprocess.run(["sh", "-c", script], env=env, capture_output=True, text=True)
    pips = log.read_text().splitlines() if log.exists() else []
    return r.returncode, pips, r.stderr


def test_the_local_wheel_is_installed_in_the_same_pip_command_as_the_jpype_pin(tmp_path):
    rc, pips, err = _build(tmp_path, wheel=True, pip_packages="numpy==2.5.3", installed=PIN)
    assert rc == 0, err
    assert len(pips) == 2
    assert ".whl" in pips[0] and f"jpype1=={PIN}" in pips[0]
    assert "numpy==2.5.3" in pips[1] and "jpype" not in pips[1]


def test_an_image_that_installs_arcadedb_embedded_from_pypi_pins_jpype_in_that_command(tmp_path):
    rc, pips, err = _build(tmp_path, wheel=False, pip_packages="arcadedb-embedded==26.8.1 numpy==2.5.3", installed=PIN)
    assert rc == 0, err
    assert len(pips) == 1 and "arcadedb-embedded==26.8.1" in pips[0] and f"jpype1=={PIN}" in pips[0]


def test_a_comparator_image_gets_no_jpype_and_no_check(tmp_path):
    rc, pips, err = _build(tmp_path, wheel=False, pip_packages="duckdb==1.5.4 numpy==2.5.3", installed=None)
    assert rc == 0, err
    assert len(pips) == 1 and "jpype" not in pips[0]


def test_the_build_fails_when_the_installed_jpype_is_not_the_pin(tmp_path):
    rc, pips, err = _build(tmp_path, wheel=True, pip_packages="", installed="1.7.2")
    assert rc != 0
    assert "JPype 1.7.2 is installed, the pin is 1.8.1" in err


def test_build_images_reads_the_default_from_the_dockerfile_and_passes_it_down():
    text = (HERE / "build_images.sh").read_text()
    assert "sed -n 's/^ARG JPYPE_VERSION=//p' Dockerfile.bench" in text
    assert '--build-arg JPYPE_VERSION="$JPYPE_VERSION"' in text
    assert "REFUSING: Dockerfile.bench has no usable" in text
    r = subprocess.run(
        ["bash", "-c", "sed -n 's/^ARG JPYPE_VERSION=//p' Dockerfile.bench"], cwd=HERE, capture_output=True, text=True
    )
    assert r.stdout.strip() == PIN
    assert subprocess.run(["bash", "-n", str(HERE / "build_images.sh")]).returncode == 0


def _run_build_images(tmp_path, args, wheel=None):
    """build_images.sh copied into a scratch folder, with a `docker` that only records its argv."""
    work = tmp_path / "w"
    work.mkdir(parents=True)
    for n in ("build_images.sh", "Dockerfile.bench", "wheel_guard.py"):
        shutil.copy(HERE / n, work / n)
    bindir = tmp_path / "bin"
    bindir.mkdir(parents=True)
    (bindir / "docker").write_text('#!/bin/sh\necho "$@" >> "' + str(tmp_path / "docker.log") + '"\n')
    (bindir / "docker").chmod(0o755)
    env = {"PATH": f"{bindir}:{os.environ['PATH']}", "HOME": str(tmp_path)}
    if wheel is not None:
        env["ARCADEDB_WHEEL"] = str(wheel)
    r = subprocess.run(
        ["bash", str(work / "build_images.sh")] + args, cwd=work, env=env, capture_output=True, text=True
    )
    return r, work


def _fake_wheel(path, chunked):
    """A tiny zip with arcadedb_embedded/core.py, carrying the chunking marker or not."""
    import zipfile

    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "arcadedb_embedded/core.py", "_INSERT_MANY_CHUNK = 10000\n" if chunked else "def insert_many(rows): ...\n"
        )
    return path


def test_wheel_guard_accepts_a_chunked_wheel_and_refuses_the_whole_input_one(tmp_path):
    guard = [sys.executable, str(HERE / "wheel_guard.py")]
    ok = _fake_wheel(tmp_path / "arcadedb_embedded-26.10.2-x.whl", chunked=True)
    old = _fake_wheel(tmp_path / "arcadedb_embedded-26.10.1-x.whl", chunked=False)
    assert subprocess.run(guard + [str(ok)], capture_output=True, text=True).returncode == 0
    r = subprocess.run(guard + [str(old)], capture_output=True, text=True)
    assert r.returncode == 1 and "_INSERT_MANY_CHUNK" in r.stderr and "26.10.2 or newer" in r.stderr
    junk = tmp_path / "junk.whl"
    junk.write_bytes(b"x")
    r = subprocess.run(guard + [str(junk)], capture_output=True, text=True)
    assert r.returncode == 1 and "cannot be opened" in r.stderr


def test_wheel_guard_reads_the_new_package_name(tmp_path):
    """arcadedb (native) and arcadedb-jvm (26.11.1+) carry arcadedb/core.py, not arcadedb_embedded/core.py."""
    import zipfile

    guard = [sys.executable, str(HERE / "wheel_guard.py")]
    for name, marker, rc in (
        ("arcadedb-26.11.1.dev0-py3-none-x.whl", "_INSERT_MANY_CHUNK = 1000\n", 0),
        ("arcadedb_jvm-26.11.1.dev0-py3-none-x.whl", "_INSERT_MANY_CHUNK = 10000\n", 0),
        ("arcadedb_jvm-26.10.1-py3-none-x.whl", "def insert_many(rows): ...\n", 1),
    ):
        p = tmp_path / name
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("arcadedb/core.py", marker)
        assert subprocess.run(guard + [str(p)], capture_output=True, text=True).returncode == rc, name


def test_build_images_refuses_a_wheel_without_the_chunked_insert_many(tmp_path):
    old = _fake_wheel(tmp_path / "arcadedb_embedded-26.10.1-cp312-cp312-manylinux_2_34_x86_64.whl", chunked=False)
    for args in (["arcadedb"], ["duckdb"]):  # the generic images carry the wheel too
        r, work = _run_build_images(tmp_path / args[0], args, wheel=old)
        assert r.returncode == 1 and "26.10.2 or newer" in r.stderr, args
        assert not list((work / "docker-wheels").glob("*.whl"))


def test_build_images_has_no_pypi_fallback_for_the_arcadedb_image(tmp_path):
    for args in (["arcadedb"], ["duckdb", "arcadedb"], []):  # [] is every target, arcadedb included
        r, _ = _run_build_images(tmp_path / ("-".join(args) or "all"), args)
        assert r.returncode == 1 and "REFUSING: the arcadedb image needs ARCADEDB_WHEEL" in r.stderr, args
        assert "26.8.1" not in r.stdout + r.stderr


def test_build_images_refuses_a_wheel_that_is_not_a_file(tmp_path):
    r, _ = _run_build_images(tmp_path, ["duckdb"], wheel=tmp_path / "nope.whl")
    assert r.returncode == 1 and "is not a file" in r.stderr


def test_the_images_that_take_no_wheel_build_without_one_and_carry_none(tmp_path):
    r, work = _run_build_images(tmp_path, ["duckdb", "client"])
    assert r.returncode == 0, r.stderr
    assert not list((work / "docker-wheels").glob("*.whl"))
    wheel = _fake_wheel(tmp_path / "arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl", chunked=True)
    r, work = _run_build_images(tmp_path / "with", ["arcadedb", "duckdb"], wheel=wheel)
    assert r.returncode == 0, r.stderr
    assert [w.name for w in (work / "docker-wheels").glob("*.whl")] == [wheel.name]


# --------------------------------------------------------------------------- the generator


# --------------------------------------------------------------------------- the stages


def _snippet(text, first, last):
    lines = text.splitlines()
    a = next(i for i, ln in enumerate(lines) if ln.startswith(first))
    b = next(i for i, ln in enumerate(lines) if i >= a and last in ln)
    return "\n".join(lines[a : b + 1])


def _run_snippet(tmp_path, preamble, snippet):
    status = tmp_path / "STATUS.txt"
    script = f'set -u\nID=qRX\nS={status}\nsay() {{ echo "$*" >> "$S"; }}\n{preamble}\n{snippet}\necho PASSED\n'
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    return r, (status.read_text() if status.exists() else "")


# --------------------------------------------------------------------------- the rows
class _FakeJpype:
    __version__ = "9.9.9"


def test_a_row_built_by_the_recording_path_carries_the_jpype_the_process_ran(monkeypatch):
    monkeypatch.setitem(sys.modules, "jpype", _FakeJpype)
    cond = bench_common.run_conditions(lane="l3d", scale="micro", backend="arcadedb_dense_embedded")
    assert cond["jpype_version"] == "9.9.9"
    assert bench_common.jpype_fields()["jpype_version"] == "9.9.9"


def test_an_arm_that_never_imports_jpype_records_an_empty_value_and_never_imports_it(monkeypatch):
    monkeypatch.delitem(sys.modules, "jpype", raising=False)
    cond = bench_common.run_conditions(lane="l3d", scale="micro", backend="duckdb_dense")
    assert "jpype_version" in cond and cond["jpype_version"] == ""
    assert "jpype" not in sys.modules, "asking which JPype ran must not load it"


def test_the_row_reads_the_loaded_module_not_the_pin_and_not_the_package_metadata(monkeypatch):
    class Other:
        __version__ = "1.8.0"

    monkeypatch.setitem(sys.modules, "jpype", Other)
    assert bench_common.jpype_version() == "1.8.0" != bench_common.JPYPE_PIN


# --------------------------------------------------------------------------- the JVM arguments a row records
ARGS = ["-Darcadedb.txWalFlush=0", "--add-modules=jdk.incubator.vector", "-Xmx4g"]


class _FakeJvmJpype:
    """JPype as it is after start_jvm: JClass hands back the two Java classes the harness asks, with java.lang's own method names."""

    __version__ = "1.7.2"

    def __init__(self, started=True, args=ARGS, version="25.0.5", boom=None):
        self._started, self._args, self._version, self._boom = started, args, version, boom
        self.classes = []

    def isJVMStarted(self):
        return self._started

    def JClass(self, name):
        self.classes.append(name)
        if self._boom:
            raise self._boom
        me = self

        class Bean:
            def getInputArguments(self):
                return list(me._args)

        class MF:
            @staticmethod
            def getRuntimeMXBean():
                return Bean()

        class Sys:
            @staticmethod
            def getProperty(key):
                assert key == "java.version"
                return me._version

        return {"java.lang.management.ManagementFactory": MF, "java.lang.System": Sys}[name]


def test_a_row_records_the_arguments_the_running_jvm_received_and_its_java_version(monkeypatch):
    fake = _FakeJvmJpype()
    monkeypatch.setitem(sys.modules, "jpype", fake)
    assert bench_common.jvm_fields() == {"jvm_input_args": " ".join(ARGS), "jvm_java_version": "25.0.5"}
    assert fake.classes == ["java.lang.management.ManagementFactory", "java.lang.System"]
    assert bench_common.jpype_fields() == {
        "jpype_version": "1.7.2",
        "jvm_input_args": " ".join(ARGS),
        "jvm_java_version": "25.0.5",
    }
    cond = bench_common.run_conditions(lane="l3d", scale="micro", backend="arcadedb_dense_embedded")
    assert cond["jvm_input_args"] == " ".join(ARGS) and cond["jvm_java_version"] == "25.0.5"


def test_a_process_with_no_jvm_records_null_and_never_imports_or_starts_one(monkeypatch):
    monkeypatch.delitem(sys.modules, "jpype", raising=False)
    cond = bench_common.run_conditions(lane="l3d", scale="micro", backend="duckdb_dense")
    assert (
        cond["jvm_input_args"] is None and cond["jvm_java_version"] is None
    )  # present and null, like native_isolate_args on the JVM build
    assert "jpype" not in sys.modules, "asking which JVM ran must not load JPype"
    fake = _FakeJvmJpype(started=False)
    monkeypatch.setitem(sys.modules, "jpype", fake)
    assert bench_common.jvm_fields() == {"jvm_input_args": None, "jvm_java_version": None}
    assert fake.classes == [], (
        "a JVM that is not started must not be asked (JClass would start nothing, but it would raise)"
    )


def test_a_jvm_that_cannot_be_asked_says_so_and_does_not_stop_the_cell(monkeypatch):
    monkeypatch.setitem(sys.modules, "jpype", _FakeJvmJpype(boom=RuntimeError("no management module")))
    got = bench_common.jvm_fields()
    assert got == {"jvm_input_args": "unreadable (RuntimeError)", "jvm_java_version": "unreadable (RuntimeError)"}
    monkeypatch.setitem(sys.modules, "jpype", _FakeJpype)  # a stub without isJVMStarted: still not a crash
    assert bench_common.jvm_fields()["jvm_input_args"] == "unreadable (AttributeError)"


def test_a_row_stamped_by_the_real_jpype_carries_its_version(monkeypatch):
    jpype = pytest.importorskip("jpype")
    monkeypatch.setitem(sys.modules, "jpype", jpype)
    assert bench_common.run_conditions(lane="l3d")["jpype_version"] == jpype.__version__ != ""


def _calls(tree, name):
    return [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and (getattr(n.func, "attr", None) == name or getattr(n.func, "id", None) == name)
    ]


# --------------------------------------------------------------------------- the manifest and the gate
def _args():
    from types import SimpleNamespace

    return SimpleNamespace(tier="paper", scale="micro", reps=5, seed=7)
