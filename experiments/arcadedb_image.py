"""The image of the one container of a served ArcadeDB test (`Dockerfile.arcadedb`, humemai/mmdbbench#1112), named after what it is built from, and built where a
test first needs it: the build copies files between two pinned images and fetches nothing."""

import hashlib
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
DOCKERFILE = os.path.join(HERE, "Dockerfile.arcadedb")
_BUILDS = {}  # tag -> the ArcadeDB server image it is built from


def glibc_image():
    """The pinned image the glibc runtime is copied from: the PostgreSQL pin of the lanes (Debian), so no further pin. Not `PG_IMAGE`: a run may point
    PostgreSQL at another image."""
    import table_engines

    return table_engines.PG_PIN


def tag(server):
    """The tag of the image for the ArcadeDB server image `server`."""
    with open(DOCKERFILE, "rb") as fh:
        h = hashlib.sha256(fh.read() + f"\0{server}\0{glibc_image()}".encode())
    name = f"dbbench:arcadedb-{h.hexdigest()[:12]}"
    _BUILDS[name] = server
    return name


def ensure(image, run=subprocess.run):
    """Build `image` when it is a tag of `tag` and not on this host. Any other image is left alone."""
    server = _BUILDS.get(image)
    if server is None or not run(["docker", "image", "inspect", image], capture_output=True).returncode:
        return
    with open(DOCKERFILE) as fh:
        text = fh.read()
    build = ["docker", "build", "-q", "-t", image, "--build-arg", f"SERVER={server}", "--build-arg"]
    r = run([*build, f"GLIBC={glibc_image()}", "-"], input=text, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"the image {image} did not build: {r.stderr.strip()[-400:]}")
