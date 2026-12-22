"""What produced a row, and the refusal to mix rows of different producers (#878).

Every row carries the commit of the harness that wrote it (`harness_commit`), the version of its engine (`engine_version`, stamped by the engine) and the image
of a served engine (`image`, or the vector lane's `container_image`: a digest). A pass resumed on other code, or an analysis over rows of two harness commits,
two versions or two images of one engine, would report a figure that no single build produced: both refuse, with the line that says what to do.
"""

import os

ENV = "MMDB_HARNESS_COMMIT"  # set by a runner that has no git checkout (a wheel, a copied folder); else `git rev-parse HEAD` of this folder
_cache = {}


def _read_head(start):
    """The commit HEAD points at, read from the files of the checkout (no `git` process: a child that is not allowed to start one, or a test that replaces `Popen`, still gets the commit).
    Works in a worktree (`.git` is a file naming the git folder, which names the common folder). None when there is no checkout."""
    d = start
    while d and d != os.path.dirname(d):
        g = os.path.join(d, ".git")
        if os.path.exists(g):
            break
        d = os.path.dirname(d)
    else:
        return None
    try:
        if os.path.isfile(g):
            gitdir = open(g, encoding="utf-8").read().strip().removeprefix("gitdir:").strip()
            g = gitdir if os.path.isabs(gitdir) else os.path.join(d, gitdir)
        head = open(os.path.join(g, "HEAD"), encoding="utf-8").read().strip()
        if not head.startswith("ref:"):
            return head
        ref = head.split(None, 1)[1]
        common = g
        if os.path.exists(os.path.join(g, "commondir")):
            common = os.path.normpath(
                os.path.join(g, open(os.path.join(g, "commondir"), encoding="utf-8").read().strip())
            )
        for base in (g, common):
            p = os.path.join(base, ref)
            if os.path.exists(p):
                return open(p, encoding="utf-8").read().strip()
        for line in open(os.path.join(common, "packed-refs"), encoding="utf-8"):
            if line.strip().endswith(" " + ref):
                return line.split()[0]
    except OSError:
        return None
    return None


def harness_commit():
    """The commit of the harness: the env var if set, else `git rev-parse HEAD` of the folder of this file, else "unknown"."""
    if os.environ.get(ENV):
        return os.environ[ENV]
    if "commit" not in _cache:
        _cache["commit"] = _read_head(os.path.dirname(os.path.abspath(__file__))) or "unknown"
    return _cache["commit"]


def stamp(row, image=None):
    """Put the provenance on a row (never over a value the row already has). Returns the row."""
    row.setdefault("harness_commit", harness_commit())
    if image and not row.get("image"):
        row["image"] = image
    return row


def _image_of(row):
    return row.get("image") or row.get("container_image")


def problems(rows, current=None):
    """The ways the rows mix producers: more than one harness commit (with `current`, the commit running now, counted as one of them), and, for one backend, more than one engine version
    or image. Rows without the field (written before it existed) count as no value, not as a producer. Returns a list of lines, empty when the rows come from one build."""
    out = []
    commits = {r["harness_commit"] for r in rows if r.get("harness_commit")}
    if current:
        commits.add(current)
    if len(commits) > 1:
        out.append(f"harness commits {sorted(commits)}")
    for field, get in (("engine_version", lambda r: r.get("engine_version")), ("image", _image_of)):
        seen = {}
        for r in rows:
            v = get(r)
            if v and r.get("backend") is not None:
                seen.setdefault(r["backend"], set()).add(str(v))
        for b, vs in sorted(seen.items()):
            if len(vs) > 1:
                out.append(f"{b}: {field} {sorted(vs)}")
    return out


def refuse_mix(rows, what, current=None):
    """Raise SystemExit when `rows` mix producers (see `problems`). `what` names the step ("resume the pass", "analyse")."""
    found = problems(rows, current)
    if found:
        raise SystemExit(
            f"MIXED_PROVENANCE: cannot {what}: the rows come from more than one build ({'; '.join(found)}). "
            "A figure from a mix is not one build's figure. Start the pass again under a new --run-name (the old rows stay as they are), "
            "or remove the rows of the other build from rows.jsonl (and queue.jsonl) before this step."
        )
