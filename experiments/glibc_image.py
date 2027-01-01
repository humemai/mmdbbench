"""The image of the one container of a served database whose own image has no glibc (`Dockerfile.glibc`, humemai/mmdbbench#1112): ArcadeDB's, ArangoDB's and TimescaleDB's. It
is named after what it is built from, and built where a test first needs it: the build copies files between two pinned images and fetches nothing. A server image
with a glibc of its own that only lacks zlib gets that one file (`Dockerfile.libz`)."""

import hashlib
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
DOCKERFILE = os.path.join(HERE, "Dockerfile.glibc")
LIBZ_DOCKERFILE = os.path.join(HERE, "Dockerfile.libz")
BASE_LABEL = "mmdb.glibc.base"  # the ID of the server image a derived image was built from
_BUILDS = {}  # tag -> (the server image it is built from, the Dockerfile)


def glibc_source():
    """The pinned image the glibc runtime is copied from: the PostgreSQL pin of the lanes (Debian), so no further pin. Not `PG_IMAGE`: a run may point
    PostgreSQL at another image."""
    import table_engines

    return table_engines.PG_PIN


def tag(server, dockerfile=DOCKERFILE):
    """The tag of the image for the server image `server`."""
    with open(dockerfile, "rb") as fh:
        h = hashlib.sha256(fh.read() + f"\0{server}\0{glibc_source()}".encode())
    name = f"dbbench:glibc-{h.hexdigest()[:12]}"
    _BUILDS[name] = server, dockerfile
    return name


def _inspect(run, ref, field):
    r = run(["docker", "image", "inspect", "-f", field, ref], capture_output=True, text=True)
    return None if r.returncode else r.stdout.strip()


def _current(run, image, base):
    return base is not None and _inspect(run, image, '{{index .Config.Labels "' + BASE_LABEL + '"}}') == base


def missing(server, run=subprocess.run):
    """The image a test of the server image `server` lacks on this host, or None. The glibc source is needed only where the derived image is still to be built."""
    base = _inspect(run, server, "{{.Id}}")
    if base is None:
        return server
    if _current(run, tag(server), base) or _inspect(run, glibc_source(), "{{.Id}}") is not None:
        return None
    return glibc_source()


def ensure(image, run=subprocess.run):
    """Build `image` when it is a tag of `tag` and this host has none, or one built from another server image (an override by a tag that has moved). Any other
    image is left alone."""
    if image not in _BUILDS:
        return
    server, dockerfile = _BUILDS[image]

    base = _inspect(run, server, "{{.Id}}")
    if _current(run, image, base):
        return
    with open(dockerfile) as fh:
        text = fh.read()
    build = [
        "docker",
        "build",
        "-q",
        "-t",
        image,
        "--label",
        f"{BASE_LABEL}={base}",
        "--build-arg",
        f"SERVER={server}",
        "--build-arg",
    ]
    r = run([*build, f"GLIBC={glibc_source()}", "-"], input=text, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"the image {image} did not build: {r.stderr.strip()[-400:]}")
