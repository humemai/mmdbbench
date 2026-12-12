#!/usr/bin/env python3
"""pin_check.py [--json] [--out OUT] [--max-age-days N] [--timeout S] [--today YYYY-MM-DD] <study dir or PINS file>

Run-time pin check for the laptop measurement queues (OPEN-ITEMS #90, memory queue-items-revalidate-at-run-time). A queued study waits days for
its slot; by then its wheels, jars or upstream PRs may have moved. The runners call this right before a study or line starts. Stdlib only; call it
as `python3 -I tools/pin_check.py ...`; GitHub is read through `gh api` (gh must be on PATH and logged in).

Argument: a PINS file, or a study folder. For a folder the file is `PINS.<OUT>` when --out OUT is given and that file exists (so one folder that
serves many cells with different OUT values, like vector-quant-screen-20261025/java-layer, can pin each cell on its own), else `PINS`; neither =
exit 5. PINS.<OUT> takes precedence over PINS and REPLACES it (it is not merged).

PINS file: one pin per line, `#` starts a comment (whole line or after a space). Fields are space separated:
  repo OWNER/NAME SHA PATH [PATH...]   stale when the default branch has a commit after SHA that changes a file under one of the PATH prefixes
                                       (gh api repos/OWNER/NAME/compare/SHA...HEAD, `files`; a rename counts through its old name too).
                                       Documentation-only files are ignored (DOC_SUFFIXES, DOC_DIRS below: `.md`, `.adoc`, `.rst`, anything under a
                                       top-level `docs/`), because a pin guards what a measurement runs (code, build scripts, jars, wheels) and
                                       prose cannot change that. Not ignored: `.txt` (requirements files), `.toml`, `.json`, `.py`, `.sh`, `.yml`,
                                       anything else. Exception: a PATH that is itself documentation (a `.md` file listed exactly, or `docs/...`) is
                                       a deliberate watch, and changes under that PATH still count. The STALE line names how many
                                       documentation-only files were ignored next to the code files it lists; the fresh line adds `(ignored N documentation-only file(s))`, and --json carries `ignored_docs`.
                                       RELEASE PIN (2026-11-07, DECISIONS entry proposed in OPEN-ITEMS 106): drift on the default branch AFTER a release is not staleness when the
                                       study measures that release as a sha256-pinned artifact (see release_pin below). Then the line prints
                                       `RELEASE-PIN repo OWNER/NAME SHA (release pin: TAG, N commits after, ignored)` and counts as fresh; --json carries `release_pins`.
                                       A dev pin (a study whose SHA256SUMS lists no verified release wheel/jar) keeps the rule above exactly.
  pr OWNER/NAME#N STATE [HEADSHA]      stale when the PR's state (open|merged|closed) differs, or, with HEADSHA (any prefix, 7+ chars), its head moved
  issue OWNER/NAME#N STATE             stale when the issue's state (open|closed) differs
  path ABSPATH [ALT...]                stale when none of the paths exists (jar dirs, wheels, class dirs); ~ is expanded; ALT = alternatives
  checked YYYY-MM-DD                   the date of the last human re-check (the latest line counts); stale when older than --max-age-days (default 7)
                                       or when the file has pins but no `checked` line at all

Exit codes: 0 fresh; 3 stale (stdout: one `STALE-PIN <kind> <detail>` line per stale pin); 4 could not check (gh/network failure, timeout, bad
line: the reason is printed as `UNKNOWN-PIN <kind> <why>`; a stale pin wins over an unknown one, so 3 is returned when both occur); 5 no PINS
declared (nothing to check). --json prints one JSON object instead of the lines: {file, status: fresh|stale|unknown|none, exit, pins, stale: [{kind,
detail}], unknown: [{kind, detail}], ignored_docs: N}; the exit code is the same."""

import argparse
import datetime as dt
import json
import hashlib
import os
import re
import subprocess
import sys

DEF_AGE = 7

# Documentation-only changes never make a repo pin stale: a Markdown, AsciiDoc or reStructuredText file, or anything under a top-level docs/
# directory, cannot change what a pinned wheel or jar measures (2026-11-06: docs-only PR #280 in ArcadeData/arcadedb-python touched
# native/wheel/README.md and made every study that watches `native` report STALE-PIN). Deliberately narrow and explicit: no `.txt` (requirements
# files), `.toml`, `.json`, `.py`, `.sh`, `.yml`. A PATH in the PINS line that is itself documentation stays watched (see is_doc_change).
DOC_SUFFIXES = (".md", ".adoc", ".rst")
DOC_DIRS = ("docs/",)
STUDY_DIR = [""]  # folder of the PINS file being checked (set by run): where SHA256SUMS is looked up
IGNORED_DOCS = (
    set()
)  # (repo, filename) of documentation-only changes that check_repo ignored in this run; printed so a pass is auditable

# Release pins (2026-11-07: the laptop queue stamped the JVM twin of exact-vs-graph-agent-memory STALE because ArcadeData/arcadedb-python main gained 16
# post-release commits (26.12.1 development) after 2f28a328be, the bindings commit of the released 26.11.1 wheels, which that study measures as sha256-pinned
# files). A repo pin is a RELEASE PIN, and main drift after the release is ignored, only when ALL of these hold (release_pin): the study folder's SHA256SUMS lists
# at least one absolute-path `.whl`/`.jar` and every such file exists with exactly the listed sha256 (checked here, not trusted) and carries a release version
# in its name (RELEASE_VERSION: A.B.C or A.B.C.postN, never .devN or -SNAPSHOT); the repository has a tag of that version (`compare` accepts the tag name);
# the pin is an ancestor of or equal to that tag; no watched code file changed between the pin and the tag; and the tag is an ancestor of the default branch.
# Anything else (dev pin, tag missing, pin not in the release history, pin lags the release in watched code, unverifiable artifact) keeps the old rule.
RELEASE_VERSION = re.compile(r"^\d+\.\d+\.\d+(?:\.post\d+)?$")
RELEASE_PINS = []  # (repo, sha, tag, commits after the tag) of the release pins that check_repo let through in this run
_ARTIFACTS = {}  # study folder -> set of release versions of its sha256-verified wheels and jars (empty = no verified release artifact)


class Unknown(Exception):
    pass


def gh_json(args, timeout):
    """gh api <endpoint> -> parsed JSON (the concatenated pages become one object whose list fields are joined)."""
    try:
        r = subprocess.run(
            ["gh", "api"] + args, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL
        )
    except FileNotFoundError:
        raise Unknown("gh not found on PATH")
    except subprocess.TimeoutExpired:
        raise Unknown(f"gh api {args[-1]} timed out after {timeout:g}s")
    if r.returncode != 0:
        why = (r.stderr.strip() or r.stdout.strip() or f"rc={r.returncode}").splitlines()[0][:160]
        raise Unknown(f"gh api {args[-1]} failed: {why}")
    dec, s, pos, pages = json.JSONDecoder(), r.stdout, 0, []
    while pos < len(s):
        while pos < len(s) and s[pos].isspace():
            pos += 1
        if pos >= len(s):
            break
        try:
            obj, pos = dec.raw_decode(s, pos)
        except ValueError:
            raise Unknown(f"gh api {args[-1]}: output is not JSON")
        pages.append(obj)
    if not pages:
        raise Unknown(f"gh api {args[-1]}: empty output")
    out = pages[0]
    for extra in pages[1:]:  # --paginate on compare repeats the header and carries the next slice of commits and files
        if isinstance(out, dict) and isinstance(extra, dict):
            for k in ("files", "commits"):
                if k in extra:
                    out[k] = list(out.get(k) or []) + list(extra[k] or [])
    return out


def split_ref(ref, kind):
    if "#" not in ref or "/" not in ref.split("#")[0]:
        raise Unknown(f"{kind}: want OWNER/NAME#N, got {ref!r}")
    repo, n = ref.split("#", 1)
    if not n.isdigit():
        raise Unknown(f"{kind}: bad number in {ref!r}")
    return repo, n


def is_doc_path(name):
    """True for a documentation file name or directory (DOC_SUFFIXES, or under/equal to one of DOC_DIRS)."""
    return name.endswith(DOC_SUFFIXES) or any(name.startswith(d) or name == d.rstrip("/") for d in DOC_DIRS)


def is_doc_change(name, paths):
    """A changed file is ignored when it is documentation and no watched PATH that is itself documentation covers it (a deliberate watch)."""
    return is_doc_path(name) and not any(name.startswith(p) for p in paths if is_doc_path(p))


def artifact_version(name):
    """Version in the name of a wheel (PEP 427: NAME-VERSION-...whl) or a jar (arcadedb*-VERSION[-classifier].jar); None when it is no release version."""
    base = os.path.basename(name)
    if base.endswith(".whl"):
        v = base.split("-")[1] if base.count("-") >= 4 else None
    else:
        m = re.match(
            r"arcadedb[\w-]*?-(\d+\.\d+\.\d+(?:\.post\d+)?)(?:-(?!SNAPSHOT)[A-Za-z0-9_]+)?\.jar$", base
        )  # ArcadeDB's own jars: a third-party jar has no tag here
        v = m.group(1) if m else None
    return v if v and RELEASE_VERSION.match(v) else None


def release_artifacts(folder):
    """Release versions of the wheels and jars that folder/SHA256SUMS pins by absolute path, or an empty set when there is none or any of them is not a
    verified release artifact (missing file, wrong sha256, no release version in its name): one doubtful artifact disqualifies the study."""
    if folder in _ARTIFACTS:
        return _ARTIFACTS[folder]
    versions, ok = set(), True
    try:
        lines = open(os.path.join(folder, "SHA256SUMS"), errors="replace").read().splitlines()
    except OSError:
        lines = []
    for line in lines:
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        want, name = parts[0].lower(), parts[1].lstrip("*").strip()
        if not os.path.isabs(name) or not name.endswith((".whl", ".jar")):
            continue
        v = artifact_version(name)
        h = hashlib.sha256()
        try:
            with open(name, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
        except OSError:
            v = None
        if v is None or h.hexdigest() != want:
            ok = False
            break
        versions.add(v)
    _ARTIFACTS[folder] = versions if ok else set()
    return _ARTIFACTS[folder]


def compare(repo, a, b, timeout):
    """compare a...b, or None when GitHub does not know a ref (404: no such tag); any other failure stays Unknown."""
    try:
        return gh_json(["--paginate", f"repos/{repo}/compare/{a}...{b}?per_page=100"], timeout)
    except Unknown as e:
        if "Not Found" in str(e) or "HTTP 404" in str(e):
            return None
        raise


def release_pin(repo, sha, paths, folder, timeout):
    """(tag, commits after the tag) when the repo pin is a release pin (see RELEASE_VERSION above), else None."""
    for tag in sorted(release_artifacts(folder)):
        up = compare(repo, sha, tag, timeout)  # pin ... release tag
        if not up or up.get("status") not in ("identical", "ahead"):
            continue
        if any(
            name and any(name.startswith(p) for p in paths) and not is_doc_change(name, paths)
            for fl in up.get("files") or []
            for name in (fl.get("filename", ""), fl.get("previous_filename", ""))
        ):
            continue  # the pin lags the release in watched code: it is not what the release measured
        down = compare(repo, tag, "HEAD", timeout)  # release tag ... default branch
        if not down or down.get("status") not in ("identical", "ahead"):
            continue
        return tag, down.get("ahead_by", "?")
    return None


def newer_post_tags(tag, names):
    """The post releases of a pinned release tag among the tag names of its repo: 26.11.1 -> 26.11.1.post1, 26.11.1.post2 (sorted by number)."""
    found = [(int(m.group(1)), n) for n in names for m in [re.fullmatch(re.escape(tag) + r"\.post([0-9]+)", n)] if m]
    return [n for _, n in sorted(found)]


def check_repo(f, timeout):
    if len(f) < 4:
        raise Unknown("repo: want OWNER/NAME SHA PATH [PATH...]")
    repo, sha, paths = f[1], f[2], [p.lstrip("/") for p in f[3:]]
    d = gh_json(["--paginate", f"repos/{repo}/compare/{sha}...HEAD?per_page=100"], timeout)
    if not isinstance(d, dict) or "status" not in d:
        raise Unknown(f"repo {repo}: unexpected compare answer")
    if d.get("status") in ("identical", "behind"):
        return None
    hit, docs = set(), set()
    for fl in d.get("files") or []:
        for name in (fl.get("filename", ""), fl.get("previous_filename", "")):
            if name and any(name.startswith(p) for p in paths):
                (docs if is_doc_change(name, paths) else hit).add(name)
    docs -= hit
    IGNORED_DOCS.update((repo, x) for x in docs)
    if not hit:
        return None
    rel = release_pin(repo, sha, paths, STUDY_DIR[0], timeout) if STUDY_DIR[0] else None
    if rel:
        RELEASE_PINS.append((repo, sha, rel[0], rel[1]))
        return None
    ahead = d.get("ahead_by", "?")
    shown = ", ".join(sorted(hit)[:3]) + (f" (+{len(hit) - 3} more)" if len(hit) > 3 else "")
    note = f"; ignored {len(docs)} documentation-only file(s)" if docs else ""
    return f"{repo} {sha[:10]}: default branch is {ahead} commit(s) ahead and changed {shown}{note}"


def check_pr(f, timeout):
    if len(f) < 3 or f[2] not in ("open", "merged", "closed"):
        raise Unknown("pr: want OWNER/NAME#N open|merged|closed [HEADSHA]")
    repo, n = split_ref(f[1], "pr")
    d = gh_json([f"repos/{repo}/pulls/{n}"], timeout)
    state = "merged" if d.get("merged") else d.get("state")
    why = []
    if state != f[2]:
        why.append(f"state is {state}, pinned {f[2]}")
    head = (d.get("head") or {}).get("sha", "")
    if len(f) > 3 and head and not head.startswith(f[3]):
        why.append(f"head moved {f[3][:10]} -> {head[:10]}")
    return f"{f[1]}: " + "; ".join(why) if why else None


def check_issue(f, timeout):
    if len(f) < 3 or f[2] not in ("open", "closed"):
        raise Unknown("issue: want OWNER/NAME#N open|closed")
    repo, n = split_ref(f[1], "issue")
    d = gh_json([f"repos/{repo}/issues/{n}"], timeout)
    return f"{f[1]}: state is {d.get('state')}, pinned {f[2]}" if d.get("state") != f[2] else None


def check_path(f, timeout):
    if len(f) < 2:
        raise Unknown("path: want ABSPATH")
    alts = [os.path.expanduser(p) for p in f[1:]]
    if any(not os.path.isabs(p) for p in alts):
        raise Unknown("path: not absolute: " + " ".join(alts))
    return None if any(os.path.exists(p) for p in alts) else "missing: " + " | ".join(alts)


KINDS = {"repo": check_repo, "pr": check_pr, "issue": check_issue, "path": check_path}


def pins_file(arg, out):
    if os.path.isdir(arg):
        for name in ([f"PINS.{out}"] if out else []) + ["PINS"]:
            p = os.path.join(arg, name)
            if os.path.isfile(p):
                return p
        return None
    return arg if os.path.isfile(arg) else None


def parse(path):
    pins = []
    for i, raw in enumerate(open(path, errors="replace"), 1):
        line = raw.split(" #")[0].strip()
        if not line or line.startswith("#"):
            continue
        pins.append((i, line.split()))
    return pins


def run(path, max_age, timeout, today):
    stale, unknown, n = [], [], 0
    checked = []
    IGNORED_DOCS.clear()
    RELEASE_PINS.clear()
    _ARTIFACTS.clear()
    STUDY_DIR[0] = os.path.dirname(os.path.abspath(path))
    for i, f in parse(path):
        kind = f[0]
        if kind == "checked":
            try:
                checked.append(dt.date.fromisoformat(f[1]))
            except (IndexError, ValueError):
                unknown.append((kind, f"line {i}: want checked YYYY-MM-DD"))
            continue
        n += 1
        if kind not in KINDS:
            unknown.append((kind, f"line {i}: unknown pin kind"))
            continue
        try:
            why = KINDS[kind](f, timeout)
        except Unknown as e:
            unknown.append((kind, str(e)))
            continue
        if why:
            stale.append((kind, why))
    if n and not any(k == "checked" for k, _ in unknown):
        if not checked:
            stale.append(("checked", "no `checked YYYY-MM-DD` line: no human re-check is recorded"))
        else:
            age = (today - max(checked)).days
            if age > max_age:
                stale.append(("checked", f"last re-check {max(checked)} is {age} days old (limit {max_age})"))
    return n, stale, unknown


def main(argv=None):
    ap = argparse.ArgumentParser(description="run-time pin check (see the module docstring)")
    ap.add_argument("target", help="study folder or PINS file")
    ap.add_argument("--out", default="", help="the queue line's OUT value: PINS.<OUT> takes precedence over PINS")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-age-days", type=int, default=DEF_AGE)
    ap.add_argument("--timeout", type=float, default=30.0, help="seconds per gh call")
    ap.add_argument("--today", default="", help="override today's date (tests)")
    a = ap.parse_args(argv)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    path = pins_file(a.target, a.out)
    if path is None:
        res = {"file": None, "status": "none", "exit": 5, "pins": 0, "stale": [], "unknown": []}
        msg = "no pins declared"
        n, stale, unknown = 0, [], []
    else:
        n, stale, unknown = run(path, a.max_age_days, a.timeout, today)
        if n == 0:
            res = {"file": path, "status": "none", "exit": 5, "pins": 0, "stale": [], "unknown": []}
            msg = "no pins declared"
        else:
            code = 3 if stale else 4 if unknown else 0
            res = {
                "file": path,
                "status": {0: "fresh", 3: "stale", 4: "unknown"}[code],
                "exit": code,
                "pins": n,
                "stale": [{"kind": k, "detail": d} for k, d in stale],
                "unknown": [{"kind": k, "detail": d} for k, d in unknown],
                "ignored_docs": len(IGNORED_DOCS),
                "release_pins": [{"repo": r, "sha": s, "tag": t, "commits_after": n} for r, s, t, n in RELEASE_PINS],
            }
            msg = None
    if a.json:
        print(json.dumps(res))
    elif msg:
        print(msg)
    else:
        for k, d in stale:
            print(f"STALE-PIN {k} {d}")
        for k, d in unknown:
            print(f"UNKNOWN-PIN {k} {d}")
        warned = set()  # one warning per (repo, release tag), the RELEASE-PIN line itself is per pin
        for r, s, t, after in RELEASE_PINS:  # not `n`: that is the pin count the fresh line below prints
            print(f"RELEASE-PIN repo {r} {s[:10]} (release pin: {t}, {after} commits after, ignored)")
            if (r, t) in warned:
                continue
            warned.add((r, t))
            try:  # 2026-11-14: a post release of the pinned version supersedes it for a wheel study (result-transport measured 26.11.1 for days after #331 shipped in post1 and post2). A warning, never a failure.
                tags = gh_json([f"repos/{r}/tags?per_page=100"], a.timeout)
                newer = newer_post_tags(t, [x.get("name", "") for x in tags] if isinstance(tags, list) else [])
            except Unknown:
                newer = []
            if newer:
                print(
                    f"NEWER-POST-RELEASE repo {r}: pinned release {t}, newer post release(s) {', '.join(newer)}: a study of {t} does not measure what is shipped now; re-pin it or write into PINS why not (warning only)"
                )
        if res["exit"] == 0:
            print(
                f"fresh: {n} pin(s) in {path}"
                + (f" (ignored {len(IGNORED_DOCS)} documentation-only file(s))" if IGNORED_DOCS else "")
            )
    return res["exit"]


if __name__ == "__main__":
    sys.exit(main())
