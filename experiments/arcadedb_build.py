"""The one place that says which ArcadeDB BUILD a lane class runs (humemai/mmdbbench#788): four versions, form (embedded, server) times build (JVM, native).

  version            form      build   what it is
  embedded jvm       embedded  jvm     the PyPI wheel `arcadedb-jvm` (the Java engine through JPype); the engine name the published 26.12 rows carry
  embedded native    embedded  native  the PyPI wheel `arcadedb` (a GraalVM native library, no JVM)
  server jvm         server    jvm     the image `arcadedata/arcadedb:26.12.1`, pinned by digest below; the engine name the published 26.12 rows carry
  server native      server    native  the image `arcadedata/arcadedb:26.12.1-native`, pinned by digest below

The build is the only difference that we make. What a build brings with it differs too: the native server image computes vector distances in a plain loop, while the native wheel ships the
SIMD library of JVector and the JVM builds use SIMD as well (#887), so the native server builds a vector index slower than the other three. A lane class has an `ARCADEDB_BUILD` (and the registry builds the class of the other build with `variant()`: one subclass that changes the name, the
wheel or the image and nothing else), so the SQL text, the schema, the indexes, the durability class, the client path and the memory and core limits are the same code for the four.

Names. The names of the published rows stay: `arcadedb_embedded` and `arcadedb_server` are the JVM builds (as the 26.12 rows ran), the native builds add `_native` to them
(`arcadedb_embedded_native`, `arcadedb_server_native`). The key-value lane keeps its own pair of embedded names (`arcadedb` is native, `arcadedb_jvm` is JVM) and adds `arcadedb_server_native`;
the vector lane keeps `arcadedb_native` and `arcadedb_jvm` and adds `arcadedb_server` and `arcadedb_server_native`. `VERSIONS` below is the one table of the four names per lane, and every row
says which one it is in `arcadedb_form`, `arcadedb_build`, `arcadedb_package` (wheel version, or image digest) and `arcadedb_release` (`identity()`).

How a setting reaches the engine (the same meaning in the four, read back from the running engine onto the row):

  embedded jvm     `jvm_kwargs` of `create_database` / `open_database`: `heap_size` is `-Xmx`, `jvm_args` holds `-Darcadedb.*` (the JVM's system properties)
  embedded native  the same `jvm_kwargs`, turned into `ARCADEDB_NATIVE_ISOLATE_ARGS` by `_arcadedb_import` (only `-D`, `-Xms`, `-Xmx` carry over)
  server jvm       `JAVA_OPTS` (`-Xmx`, `-Darcadedb.*`) and an empty `ARCADEDB_OPTS_GC` at `docker run`
  server native    the entrypoint is the native executable (no JAVA_OPTS, no server.sh): the same `-Xmx` and `-D` tokens are the container's COMMAND; a `-XX:` flag is not an option of the
                   native executable (it stops with `Could not find option`), so it is left out and named on the row (`arcadedb_dropped_flags`). That is the one setting the native
                   server cannot take: the JVM server's `ARCADEDB_OPTS_GC` (empty here, the engine's own GC choice) and any `-XX:` flag have no counterpart; the native image runs the
                   GC of its build (serial) and it is not selectable. Where both tokens name one setting, the JVM keeps the last and the native executable the first, so a duplicate is removed.
"""

import os

RELEASE = "26.12.1"  # the engine: the images, their digests and every row's `arcadedb_release`
# The two wheels at the release of the bindings that carries this engine: 26.12.1.post1 (2026-12-20) holds the 26.12.1 engine jars (the Python
# glue changed, the JDK AOT cache is on by default in the JVM wheel as shipped), so a row says `arcadedb_release` 26.12.1 and, in
# `arcadedb_package`, the wheel it ran on (humemai/mmdbbench#873).
WHEEL_RELEASE = "26.12.1.post1"
IMAGES = {
    "jvm": "arcadedata/arcadedb@sha256:6d1f66511614d59c8d696963eefb6be176bc65d23986df2c66d99871c02f4892",  # arcadedata/arcadedb:26.12.1
    "native": "arcadedata/arcadedb@sha256:3e66b3fa4cfd5657d43bd80a0536bbf5344541a3362ae3d9beb513d3e0b035b1",  # arcadedata/arcadedb:26.12.1-native
}
WHEELS = {"jvm": "arcadedb-jvm", "native": "arcadedb"}
BUILDS = ("jvm", "native")
FORMS = ("embedded", "server")
DB_FOLDER = (
    "/home/arcadedb/databases"  # the database folder of both images (the native image runs as the same user, 1000)
)
# the server's limit on one HTTP request body, for the classes that bulk-load through `POST /api/v1/batch` in one streamed request (CAMPAIGN section 7 row 75):
# the server's default is 100 MiB and the LDBC SF1 graph is larger. The same value as `runner.HTTP_BODY_MAX_OPT` (test_arcadedb_build.py holds them equal); it never binds.
HTTP_BODY_MAX_OPT = f"-Darcadedb.server.httpBodyContentMaxSize={64 << 30}"
ENV = "ARCADEDB_BUILD"  # the build a selection by build reads (`builds_selected`); a class does not read it, it has its own BUILD

# lane -> (form, build) -> the engine name; None: no class yet (a lane lists it as `cannot express`, never skips it)
_STD = {
    ("embedded", "jvm"): "arcadedb_embedded",
    ("embedded", "native"): "arcadedb_embedded_native",
    ("server", "jvm"): "arcadedb_server",
    ("server", "native"): "arcadedb_server_native",
}
VERSIONS = {
    "document": _STD,
    "graph": _STD,
    "text_search": _STD,
    "time_series": _STD,
    "key_value": {
        ("embedded", "jvm"): "arcadedb_jvm",
        ("embedded", "native"): "arcadedb",
        ("server", "jvm"): "arcadedb_server",
        ("server", "native"): "arcadedb_server_native",
    },
    "lifecycle": {  # the server on the JVM image keeps the name of the published rows, `arcadedb`
        ("embedded", "jvm"): "arcadedb_embedded",
        ("embedded", "native"): "arcadedb_embedded_native",
        ("server", "jvm"): "arcadedb",
        ("server", "native"): "arcadedb_server_native",
    },
    "vector": {
        ("embedded", "jvm"): "arcadedb_jvm",
        ("embedded", "native"): "arcadedb_native",
        ("server", "jvm"): "arcadedb_server",
        ("server", "native"): "arcadedb_server_native",
    },
}
# the engines of a lane that the MAIN pass runs: embedded native and server JVM (the defaults of the two forms, issue 788); the four-version comparison is its own selection
MAIN = (("embedded", "native"), ("server", "jvm"))


def names(lane, selection="main"):
    """The engine names of `lane` for a selection: `main` (embedded native and server JVM), `four` (all four), or one of `embedded-jvm`, `embedded-native`, `server-jvm`, `server-native`."""
    table = VERSIONS[lane]
    if selection == "main":
        keys = MAIN
    elif selection == "four":
        keys = [(f, b) for f in FORMS for b in BUILDS]
    else:
        f, _, b = selection.partition("-")
        if (f, b) not in table:
            raise ValueError(f"no such version {selection!r}: use main, four, or form-build such as embedded-native")
        keys = [(f, b)]
    return [table[k] for k in keys]


def wheel_dep(build):
    return f"{WHEELS[build]}=={WHEEL_RELEASE}"


def image(build):
    return IMAGES[build]


def variant(cls, name, build, **attrs):
    """The class of the same lane for another build: a subclass that changes the name and what the build decides (the wheel of an embedded class, the image of a server class)."""
    form = getattr(cls, "FORM", None) or ("server" if getattr(cls, "klass", "") == "served" else "embedded")
    body = {"name": name, "ARCADEDB_BUILD": build, "FORM": form, **attrs}
    if form == "embedded":
        body.setdefault(
            "EXTRA_DEPS",
            [wheel_dep(build)]
            + [d for d in getattr(cls, "EXTRA_DEPS", []) if not d.startswith(("arcadedb==", "arcadedb-jvm=="))],
        )
    else:
        body.setdefault("IMAGE", image(build))
    return type(name, (cls,), body)


# ------------------------------------------------------------ the server's launch line


def with_limits(opts):
    """`opts` with the query limit as every server-side timeout (`time_limits.ARCADE_SETTINGS`)."""
    import time_limits  # here, so that `python -I arcadedb_build.py names ...` needs no directory on the path

    return f"{opts} {time_limits.ARCADE_OPTS}"


def native_tokens(opts):
    """([kept], [dropped]) of the tokens of a JVM `JAVA_OPTS` string for the native executable: `-Xmx` and `-D` stay (the first of a setting; the JVM takes the last, so the
    string is read from the end). The dropped list holds the `-XX:` flags only, the one kind of token the native executable cannot take: nothing else of the string (a password in a
    `-D` token, or a duplicate) is ever copied into it."""
    kept, dropped, seen = [], [], set()
    for t in reversed(opts.split()):
        if t.startswith("-D"):
            key = t.split("=", 1)[0]
            if key not in seen:
                seen.add(key)
                kept.append(t)
        elif t.startswith("-Xmx") and "-Xmx" not in seen:
            seen.add("-Xmx")
            kept.append(t)
        elif t.startswith("-XX:"):
            dropped.append(t)
    return list(reversed(kept)), list(reversed(dropped))


def env_args(build, opts):
    """The `docker run` environment flags that carry the settings: JAVA_OPTS and an empty GC option for the JVM image, nothing for the native one."""
    return ["-e", f"JAVA_OPTS={with_limits(opts)}", "-e", "ARCADEDB_OPTS_GC="] if build == "jvm" else []


def command_args(build, opts):
    """The container command (after the image) that carries the settings: nothing for the JVM image, the kept tokens for the native one."""
    return native_tokens(with_limits(opts))[0] if build == "native" else []


def dropped_flags(build, opts):
    return native_tokens(opts)[1] if build == "native" else []


# ------------------------------------------------------------ what a row says


def package_of(form, build):
    """The wheel version (embedded, read from the installed distribution, never imported) or the image digest (server)."""
    if form == "server":
        return image(build).split("@")[-1]
    import importlib.metadata as md

    try:
        return f"{WHEELS[build]} {md.version(WHEELS[build])}"
    except md.PackageNotFoundError:
        return f"{WHEELS[build]} not installed"


def identity(form, build, opts="", image_ref=None):
    """The row fields of a version: form, build, package (wheel version, or the digest of the image that really ran: `image_ref`, the lane's image when an environment variable
    overrides the pin), release, and the `-XX:` flags the native server could not take."""
    out = {
        "arcadedb_form": form,
        "arcadedb_build": build,
        "arcadedb_package": image_ref.split("@")[-1] if image_ref else package_of(form, build),
        "arcadedb_release": RELEASE,
    }
    if form == "server" and build == "native":
        out["arcadedb_dropped_flags"] = dropped_flags(build, opts)
    return out


def heap_max_read_back(server_info):
    """The heap ceiling the RUNNING server reports (`/api/v1/server?mode=default`, `metrics.profiler.ramHeapMax.space`, bytes), None when the answer has none. Both images answer it,
    so `-Xmx` is read back from the engine for the JVM and the native server alike (512m asked, 536870912 read, checked on both)."""
    try:
        return int(server_info["metrics"]["profiler"]["ramHeapMax"]["space"])
    except (KeyError, TypeError, ValueError):
        return None


def images_reason(image_ref):
    """None when the image of a server class AND the JVM image are on this host, else the reason. The volume copy and the size check of every server version run in the JVM
    image (the native image has no `cp`), so a host that holds only the native image cannot load."""
    import shutil
    import subprocess

    if not shutil.which("docker"):
        return "docker is not available"
    for ref, why in (
        (image_ref, ""),
        (IMAGES["jvm"], " (the volume copy and the size check of every server version run in the JVM image)"),
    ):
        if subprocess.run(["docker", "image", "inspect", ref], capture_output=True, text=True).returncode:
            return f"the image {ref} is not present{why} (docker pull it)"
    return None


def check_loaded(build):
    """Embedded: refuse a class whose build is not the one the process loaded (a native class on an environment that holds `arcadedb-jvm`, or the reverse)."""
    import _arcadedb_import

    have = (
        _arcadedb_import.backend() if hasattr(_arcadedb_import, "backend") else build
    )  # a stand-in module of a test has no backend
    if have != build:
        raise RuntimeError(
            f"the class is the {build} build and this environment loaded the {have} wheel: install {wheel_dep(build)} and not the other one"
        )
    return have


def selected_builds(environ=None):
    """The builds named by ARCADEDB_BUILD (`jvm`, `native`, or `jvm,native`); both when it is unset."""
    raw = (os.environ if environ is None else environ).get(ENV, "").replace(" ", "")
    got = [b for b in raw.split(",") if b]
    bad = [b for b in got if b not in BUILDS]
    if bad:
        raise ValueError(f"{ENV}={raw}: unknown build {bad}, use jvm or native")
    return got or list(BUILDS)


if (
    __name__ == "__main__"
):  # the engine names of a selection, for a kit:  python -I experiments/arcadedb_build.py names table four
    import sys

    if len(sys.argv) == 4 and sys.argv[1] == "names":
        print(",".join(names(sys.argv[2], sys.argv[3])))
    else:
        raise SystemExit(
            "usage: arcadedb_build.py names <lane> <main|four|embedded-jvm|embedded-native|server-jvm|server-native>"
        )
