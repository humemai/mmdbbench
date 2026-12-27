"""The image of the composed cross-model stack (Qdrant and Neo4j in one container), named after what it is built from.

Its tag ends in the hash of `Dockerfile.composed` and of the file that it copies, so an image built before a pin moved has another name and is never used. With the fixed tag
`dbbench:composed`, a bench host ran a trial on Qdrant 1.20.2 and Neo4j 2026.10.2 from an old build, while the file pinned 1.21.0 and 2026.11.0 (2026-12-27).

    uv run --no-project python -I composed_image.py [build]      print the tag; with `build`, build the image first when it is not on this host. Exit 1 when it is not there.
"""

import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DOCKERFILE = "Dockerfile.composed"
COPIED = ("docker-conf/composed-entrypoint.sh",)


def tag(here=HERE):
    h = hashlib.sha256()
    for f in (DOCKERFILE, *COPIED):
        with open(os.path.join(here, f), "rb") as fh:
            h.update(hashlib.sha256(fh.read()).digest())
    return f"dbbench:composed-{h.hexdigest()[:12]}"


def present(run=subprocess.run):
    return run(["docker", "image", "inspect", tag()], capture_output=True).returncode == 0


def build(run=subprocess.run):
    cmd = ["docker", "build", "-q", "-t", tag(), "-f", os.path.join(HERE, DOCKERFILE), HERE]
    return run(cmd, stdout=subprocess.DEVNULL).returncode == 0  # its stdout is the image id; errors go to stderr


def main(argv):
    if argv == ["build"] and not present():
        build()
    print(tag())
    return 0 if present() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
