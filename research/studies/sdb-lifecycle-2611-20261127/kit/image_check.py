#!/usr/bin/env python3
"""image_check.py: the part of the runtime pin check that `version_pin_check.py --runtime` does not read, for the images built from a Dockerfile.

The repo's check reads the Python packages of the PKGS images (client, dense, duckdb) and the PostgreSQL major of pg-age. It does not read the AGE
package of pg-age, and nothing of mongo-search or composed. Here each of the three, when asked for, is held to its frozen Dockerfile:
  * its layers start with the layers of the final FROM (the digest-pinned base);
  * every `COPY --from=<stage>` content is byte-identical to the same path in that digest-pinned stage image (mongot, the Qdrant binary and libraries);
  * every local COPY is byte-identical to the kit's file;
  * pg-age's `postgresql-18-age` is the version the Dockerfile names.
Files are read with `docker create` and `docker cp` (no shell needed in the image, nothing is started), the AGE version with one `docker run`.
Nothing is pulled or built here: an absent image is a failed line.
"""
import hashlib
import json
import os
import posixpath
import re
import subprocess
import tarfile

DOCKERFILES = {"pg-age": "Dockerfile.pgage", "mongo-search": "Dockerfile.mongosearch", "composed": "Dockerfile.composed"}


def docker(*args):
    r = subprocess.run([os.environ.get("CMP_DOCKER", "docker"), *args], capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args)[:80]}: {(r.stderr or r.stdout).strip()[-200:]}")
    return r.stdout.strip()


def image_id(ref):
    try:
        return docker("image", "inspect", "--format", "{{.Id}}", ref)
    except RuntimeError:
        return None


def parse(text):
    """(final base ref, [every FROM ref], [(stage ref, source path, path in the image)], [(context file, path in the image)])."""
    stages, froms, copied, local = {}, [], [], []
    for line in re.sub(r"\\\n", " ", text).splitlines():
        w = line.split()
        if not w or w[0].startswith("#"):
            continue
        if w[0] == "FROM":
            froms.append(w[1])
            if len(w) > 3 and w[2].upper() == "AS":
                stages[w[3]] = w[1]
        elif w[0] == "COPY":
            args = [x for x in w[1:] if not x.startswith("--")]
            src_stage = next((x.split("=", 1)[1] for x in w[1:] if x.startswith("--from=")), None)
            *srcs, dst = args
            for s in srcs:
                d = posixpath.join(dst, posixpath.basename(s)) if dst.endswith("/") or len(srcs) > 1 else dst
                if src_stage:
                    copied.append((stages[src_stage], s, d))
                else:
                    local.append((s, d))
    return froms[-1], froms, copied, local


def stage_refs(exp, targets):
    """The pinned images the checks (and the builds) of these targets read: every FROM of their Dockerfiles."""
    out = []
    for t in targets:
        if t in DOCKERFILES:
            out += parse(open(os.path.join(exp, DOCKERFILES[t]), encoding="utf-8").read())[1]
    return sorted(set(out))


def tree(ref, path):
    """{relative path: sha256} of a file ('' is the key) or a directory inside an image."""
    cid = docker("create", ref, "x")
    try:
        p = subprocess.Popen([os.environ.get("CMP_DOCKER", "docker"), "cp", "-L", f"{cid}:{path}", "-"], stdout=subprocess.PIPE)
        out = {}
        with tarfile.open(fileobj=p.stdout, mode="r|") as tf:
            for m in tf:
                rel = m.name.split("/", 1)[1] if "/" in m.name else ""
                if m.isfile():
                    h = hashlib.sha256()
                    f = tf.extractfile(m)
                    for block in iter(lambda: f.read(1 << 20), b""):
                        h.update(block)
                    out[rel] = h.hexdigest()
                elif m.islnk():
                    out[rel] = out.get(m.linkname.split("/", 1)[1] if "/" in m.linkname else "", "hardlink")
        if p.wait() != 0:
            raise RuntimeError(f"docker cp {path} from {ref[:60]} failed")
        return out
    finally:
        docker("rm", cid)


def check(exp, targets):
    """[(ok, sentence)] for the Dockerfile-built images among targets."""
    res = []
    for t in [x for x in targets if x in DOCKERFILES]:
        img = f"dbbench:{t}"
        try:
            text = open(os.path.join(exp, DOCKERFILES[t]), encoding="utf-8").read()
            base, _, copied, local = parse(text)
            have = json.loads(docker("image", "inspect", "--format", "{{json .RootFS.Layers}}", img))
            want = json.loads(docker("image", "inspect", "--format", "{{json .RootFS.Layers}}", base))
            res.append((have[:len(want)] == want, f"{t}: its first {len(want)} layers are those of {base[:60]}"))
            over = {d for _, d in local}
            for ref, src, dst in copied:
                a, b = tree(ref, src), tree(img, dst)
                skip = {posixpath.relpath(d, dst) for d in over if d.startswith(dst.rstrip("/") + "/")}
                diff = sorted(k for k in a if k not in skip and a[k] != b.get(k))
                res.append((bool(a) and not diff, f"{t}: {dst} holds the {len(a)} file(s) of {ref[:50]} {src}" + (f", {len(diff)} differ: {diff[:3]}" if diff else "")))
            for src, dst in local:
                with open(os.path.join(exp, src), "rb") as fh:
                    mine = hashlib.sha256(fh.read()).hexdigest()
                res.append((tree(img, dst).get("") == mine, f"{t}: {dst} is the kit's {src}"))
            for pkg, ver in re.findall(r"(postgresql-\d+-age)=(\S+)", text):
                got = docker("run", "--rm", "--network", "none", "--entrypoint", "dpkg-query", img, "-W", "-f", "${Version}", pkg)
                res.append((got == ver, f"{t}: {pkg} is {got}, pinned {ver}"))
        except (RuntimeError, OSError, ValueError, KeyError, tarfile.TarError, subprocess.SubprocessError) as exc:
            res.append((False, f"{t}: could not be checked: {str(exc)[:200]}"))
    return res
