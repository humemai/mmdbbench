"""Tests of tools/pin_check.py with a fake `gh` first on PATH (no network). Run:
uv run --no-project --with pytest python -m pytest -q tools/test_pin_check.py"""
import json
import os
import subprocess
import sys

import pytest

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pin_check.py")
# the fake gh: `gh api [--paginate] ENDPOINT` prints $FAKE_GH/<endpoint with / ? # = & turned into _>.json, or fails when FAKE_GH_FAIL is set / the file is absent
GH = """#!/bin/sh
[ -n "$FAKE_GH_FAIL" ] && { echo "$FAKE_GH_FAIL" >&2; exit 1; }
for a in "$@"; do case "$a" in api|--*) ;; *) ep=$a;; esac; done
f="$FAKE_GH/$(printf '%s' "$ep" | tr '/?#=&' '_____').json"
[ -f "$f" ] || { echo "gh: Not Found (HTTP 404)" >&2; exit 1; }
cat "$f"
"""


@pytest.fixture
def env(tmp_path):
    bindir, data = tmp_path / "bin", tmp_path / "data"
    bindir.mkdir()
    data.mkdir()
    g = bindir / "gh"
    g.write_text(GH)
    g.chmod(0o755)
    e = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", FAKE_GH=str(data))
    e.pop("FAKE_GH_FAIL", None)

    def put(endpoint, obj):
        (data / (endpoint.replace("/", "_").replace("?", "_").replace("#", "_").replace("=", "_") + ".json")).write_text(json.dumps(obj))

    e["put"] = put   # not an env var: popped by run()
    return e, tmp_path


def run(env, target, *args, **kw):
    e = {k: v for k, v in env.items() if k != "put"}
    e.update(kw.get("extra", {}))
    r = subprocess.run([sys.executable, "-I", TOOL, str(target), "--today", "2026-10-29", *args], env=e, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def pins(tmp_path, text, name="PINS"):
    (tmp_path / name).write_text(text)
    return tmp_path


CHK = "checked 2026-10-28\n"


def test_pr_fresh_and_state_stale(env):
    e, tp = env
    e["put"]("repos/o/r/pulls/5", {"state": "open", "merged": False, "head": {"sha": "abcdef1234567"}})
    assert run(e, pins(tp, "pr o/r#5 open\n" + CHK))[0] == 0
    code, out, _ = run(e, pins(tp, "pr o/r#5 merged\n" + CHK))
    assert code == 3 and out.startswith("STALE-PIN pr o/r#5: state is open, pinned merged")


def test_pr_merged_and_closed_states(env):
    e, tp = env
    e["put"]("repos/o/r/pulls/6", {"state": "closed", "merged": True, "head": {"sha": "aaaaaaaa"}})
    e["put"]("repos/o/r/pulls/7", {"state": "closed", "merged": False, "head": {"sha": "bbbbbbbb"}})
    assert run(e, pins(tp, "pr o/r#6 merged\npr o/r#7 closed\n" + CHK))[0] == 0
    assert run(e, pins(tp, "pr o/r#6 closed\n" + CHK))[0] == 3


def test_pr_head_moved(env):
    e, tp = env
    e["put"]("repos/o/r/pulls/5", {"state": "open", "merged": False, "head": {"sha": "abcdef1234567"}})
    assert run(e, pins(tp, "pr o/r#5 open abcdef1\n" + CHK))[0] == 0
    code, out, _ = run(e, pins(tp, "pr o/r#5 open 1111111\n" + CHK))
    assert code == 3 and "head moved 1111111 -> abcdef1234" in out


def test_issue_fresh_and_stale(env):
    e, tp = env
    e["put"]("repos/o/r/issues/9", {"state": "open"})
    assert run(e, pins(tp, "issue o/r#9 open\n" + CHK))[0] == 0
    code, out, _ = run(e, pins(tp, "issue o/r#9 closed\n" + CHK))
    assert code == 3 and "STALE-PIN issue o/r#9: state is open, pinned closed" in out


def test_repo_fresh_stale_and_prefix(env):
    e, tp = env
    ep = "repos/o/r/compare/abc123...HEAD?per_page=100"
    e["put"](ep, {"status": "ahead", "ahead_by": 2, "files": [{"filename": "docs/x.md"}, {"filename": "py/pkg/mod.py"}]})
    assert run(e, pins(tp, "repo o/r abc123 src/ py/other\n" + CHK))[0] == 0   # touched files are outside the prefixes
    code, out, _ = run(e, pins(tp, "repo o/r abc123 src/ py/pkg\n" + CHK))
    assert code == 3 and "STALE-PIN repo o/r abc123: default branch is 2 commit(s) ahead and changed py/pkg/mod.py" in out
    e["put"](ep, {"status": "ahead", "ahead_by": 1, "files": [{"filename": "new/a.py", "previous_filename": "py/pkg/a.py"}]})
    assert run(e, pins(tp, "repo o/r abc123 py/pkg\n" + CHK))[0] == 3   # a rename out of the path counts
    e["put"](ep, {"status": "identical", "ahead_by": 0, "files": []})
    assert run(e, pins(tp, "repo o/r abc123 py/pkg\n" + CHK))[0] == 0


def test_repo_paginated_pages_are_joined(env):
    e, tp = env
    (tp / "data" / "repos_o_r_compare_abc123...HEAD_per_page_100.json").write_text(
        json.dumps({"status": "ahead", "ahead_by": 3, "files": [{"filename": "a"}]}) + "\n" + json.dumps({"status": "ahead", "ahead_by": 3, "files": [{"filename": "py/b"}]}))
    assert run(e, pins(tp, "repo o/r abc123 py/\n" + CHK))[0] == 3


def test_path_fresh_stale_and_alternative(env, tmp_path):
    e, tp = env
    there = tmp_path / "jars"
    there.mkdir()
    assert run(e, pins(tp, f"path {there}\n" + CHK))[0] == 0
    code, out, _ = run(e, pins(tp, f"path {tmp_path}/gone\n" + CHK))
    assert code == 3 and f"STALE-PIN path missing: {tmp_path}/gone" in out
    assert run(e, pins(tp, f"path {tmp_path}/gone {there}\n" + CHK))[0] == 0   # any alternative is enough


def test_checked_age_rule(env, tmp_path):
    e, tp = env
    there = tmp_path / "x"
    there.mkdir()
    body = f"path {there}\n"
    assert run(e, pins(tp, body + "checked 2026-10-22\n"))[0] == 0               # 7 days: still fresh
    code, out, _ = run(e, pins(tp, body + "checked 2026-10-21\n"))                # 8 days
    assert code == 3 and "STALE-PIN checked last re-check 2026-10-21 is 8 days old (limit 7)" in out
    assert run(e, pins(tp, body + "checked 2026-10-21\n"), "--max-age-days", "10")[0] == 0
    code, out, _ = run(e, pins(tp, body))                                          # no checked line at all
    assert code == 3 and "no `checked" in out
    assert run(e, pins(tp, body + "checked 2026-10-01\nchecked 2026-10-28\n"))[0] == 0   # the latest line counts


def test_exit_4_when_gh_fails(env, tmp_path):
    e, tp = env
    code, out, _ = run(e, pins(tp, "pr o/r#5 open\n" + CHK), extra={"FAKE_GH_FAIL": "dial tcp: network is unreachable"})
    assert code == 4 and out.startswith("UNKNOWN-PIN pr gh api repos/o/r/pulls/5 failed: dial tcp")
    code, out, _ = run(e, pins(tp, "issue o/r#404 open\n" + CHK))               # 404 from the fake: cannot check
    assert code == 4 and "Not Found" in out


def test_stale_wins_over_unknown(env, tmp_path):
    e, tp = env
    code, out, _ = run(e, pins(tp, f"path {tmp_path}/gone\npr o/r#5 open\n" + CHK))
    assert code == 3 and "STALE-PIN path" in out and "UNKNOWN-PIN pr" in out


def test_bad_line_is_unknown(env):
    e, tp = env
    code, out, _ = run(e, pins(tp, "frobnicate x\n" + CHK))
    assert code == 4 and "unknown pin kind" in out


def test_exit_5_no_pins(env, tmp_path):
    e, tp = env
    assert run(e, tp)[:2] == (5, "no pins declared\n")                              # folder without PINS
    assert run(e, pins(tp, "# only a comment\n" + CHK))[0] == 5                      # a PINS file with no pin
    assert run(e, tp / "nothere")[0] == 5


def test_out_specific_file_takes_precedence(env, tmp_path):
    e, tp = env
    there = tmp_path / "x"
    there.mkdir()
    pins(tp, f"path {tmp_path}/gone\n" + CHK)                                       # PINS alone is stale
    pins(tp, f"path {there}\n" + CHK, "PINS.cell")
    assert run(e, tp)[0] == 3
    assert run(e, tp, "--out", "cell")[0] == 0                                      # PINS.cell wins
    assert run(e, tp, "--out", "other")[0] == 3                                     # no PINS.other: falls back to PINS


def test_json_output(env, tmp_path):
    e, tp = env
    e["put"]("repos/o/r/issues/9", {"state": "open"})
    code, out, _ = run(e, pins(tp, f"issue o/r#9 closed\npath {tmp_path}/gone\n" + CHK), "--json")
    d = json.loads(out)
    assert code == 3 and d["status"] == "stale" and d["exit"] == 3 and d["pins"] == 2
    assert [s["kind"] for s in d["stale"]] == ["issue", "path"]
    assert json.loads(run(e, tmp_path / "nothere", "--json")[1])["status"] == "none"
    e["put"]("repos/o/r/issues/9", {"state": "closed"})
    there = tmp_path / "ok"
    there.mkdir()
    d = json.loads(run(e, pins(tp, f"issue o/r#9 closed\npath {there}\n" + CHK), "--json")[1])
    assert d["status"] == "fresh" and d["exit"] == 0 and d["stale"] == [] and d["unknown"] == []


# documentation-only changes (DOC_SUFFIXES, DOC_DIRS in pin_check.py) never make a repo pin stale
CMP = "repos/o/r/compare/abc123...HEAD?per_page=100"


def ahead(*names, **renames):
    return {"status": "ahead", "ahead_by": 2, "files": [{"filename": n} for n in names] + [{"filename": n, "previous_filename": o} for n, o in renames.items()]}


def test_repo_docs_only_change_is_not_stale(env):
    e, tp = env
    e["put"](CMP, ahead("native/wheel/README.md", "README.md", "native/notes.adoc", "native/x/y.rst", "src/docs/index.md"))
    code, out, _ = run(e, pins(tp, "repo o/r abc123 native src\n" + CHK))
    assert code == 0 and "ignored 4 documentation-only file(s)" in out           # README.md at the root is outside the watched prefixes: not counted
    d = json.loads(run(e, tp, "--json")[1])
    assert d["status"] == "fresh" and d["ignored_docs"] == 4
    e["put"](CMP, ahead("docs/a/b.png", "docs/index.html"))                       # top-level docs/ of any file type
    code, out, _ = run(e, pins(tp, "repo o/r abc123 d\n" + CHK))
    assert code == 0 and "ignored 2 documentation-only file(s)" in out


def test_repo_code_change_under_watched_prefix_is_stale(env):
    e, tp = env
    for name in ("native/mod.py", "native/build.sh", "native/pom.xml", "native/requirements.txt", "native/pyproject.toml", "native/cfg.json", "native/ci.yml", "native/notes.txt"):
        e["put"](CMP, ahead(name))
        code, out, _ = run(e, pins(tp, "repo o/r abc123 native\n" + CHK))
        assert code == 3 and f"changed {name}" in out and "ignored" not in out, name


def test_repo_mixed_commit_is_stale_and_reports_ignored(env):
    e, tp = env
    e["put"](CMP, ahead("native/wheel/README.md", "native/core.py", "native/guide.adoc"))
    code, out, _ = run(e, pins(tp, "repo o/r abc123 native\n" + CHK))
    assert code == 3 and "changed native/core.py; ignored 2 documentation-only file(s)" in out
    assert "README.md" not in out.split("changed", 1)[1].split(";")[0]   # only the code file is listed as the change


def test_repo_docs_dir_prefix(env):
    e, tp = env
    e["put"](CMP, ahead("docs/guide/a.md", "docs/guide/build.py", "documentation/x.md", "src/docs/y.md"))
    code, out, _ = run(e, pins(tp, "repo o/r abc123 docs documentation\n" + CHK))
    # docs/guide/build.py is code under docs/; but PATH `docs` is itself documentation, so every change under it is a deliberate watch
    assert code == 3 and "docs/guide/a.md" in out and "docs/guide/build.py" in out
    code, out, _ = run(e, pins(tp, "repo o/r abc123 src documentation/\n" + CHK))
    assert code == 0 and "ignored 2 documentation-only file(s)" in out          # `documentation/` is not the `docs/` directory, src/docs/ is not top-level: .md files ignored by suffix
    e["put"](CMP, ahead("docs/img/a.png", "docs/conf.json"))
    code, out, _ = run(e, pins(tp, "repo o/r abc123 docs/ \n" + CHK))
    assert code == 3                                                              # a watch on docs/ itself stays a watch
    code, out, _ = run(e, pins(tp, "repo o/r abc123 src docs-site\n" + CHK))
    assert code == 0                                                              # outside the watched prefixes, nothing to say


def test_repo_docs_dir_ignored_when_watched_through_a_parent(env):
    e, tp = env
    e["put"](CMP, ahead("docs/img/a.png", "docs/conf.json", "native/docs/x.md"))
    code, out, _ = run(e, pins(tp, "repo o/r abc123 docs\n" + CHK))
    assert code == 3                                                              # PATH `docs` is itself documentation: deliberate
    e["put"](CMP, ahead("docs/img/a.png", "docs/conf.json"))
    code, out, _ = run(e, pins(tp, "repo o/r abc123 d\n" + CHK))                  # prefix `d` is no documentation path: docs/ files are ignored
    assert code == 0 and "ignored 2 documentation-only file(s)" in out


def test_repo_exactly_listed_doc_file_stays_watched(env):
    e, tp = env
    e["put"](CMP, ahead("native/wheel/README.md", "native/other.md"))
    code, out, _ = run(e, pins(tp, "repo o/r abc123 native/wheel/README.md\n" + CHK))
    assert code == 3 and "changed native/wheel/README.md" in out                  # a file listed by name is a deliberate watch
    code, out, _ = run(e, pins(tp, "repo o/r abc123 native/wheel/README.md native/\n" + CHK))
    assert code == 3 and "changed native/wheel/README.md; ignored 1 documentation-only file(s)" in out   # the other .md still ignored
    code, out, _ = run(e, pins(tp, "repo o/r abc123 native/other.md\n" + CHK))
    assert code == 3 and "native/other.md" in out and "native/wheel" not in out


def test_repo_rename_of_doc_to_code_is_stale(env):
    e, tp = env
    e["put"](CMP, ahead(**{"native/run.py": "native/run.md"}))
    code, out, _ = run(e, pins(tp, "repo o/r abc123 native\n" + CHK))
    assert code == 3 and "native/run.py" in out and "ignored 1" in out             # the old .md name is documentation, the new .py name is code
    e["put"](CMP, ahead(**{"native/b.md": "native/a.md"}))
    assert run(e, pins(tp, "repo o/r abc123 native\n" + CHK))[0] == 0


# RELEASE PINS (pin_check.py, RELEASE_VERSION): main drift after a release is ignored when the study's SHA256SUMS pins a verified release wheel/jar of that tag
WHEEL = "arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl"
UP = "repos/o/r/compare/abc123...26.11.1?per_page=100"     # pin ... release tag
DOWN = "repos/o/r/compare/26.11.1...HEAD?per_page=100"     # release tag ... default branch
NOTE = "(release pin: 26.11.1, 16 commits after, ignored)"


def study(tp, wheel=WHEEL, content=b"wheel bytes", sums=True, sha=None):
    """A study folder with a wheel file named `wheel` and SHA256SUMS naming it by absolute path (sha defaults to the real one)."""
    import hashlib
    whl = tp / "wheels" / wheel
    whl.parent.mkdir(exist_ok=True)
    whl.write_bytes(content)
    if sums:
        (tp / "SHA256SUMS").write_text(f"{'0' * 64}  prep.sh\n{sha or hashlib.sha256(content).hexdigest()}  {whl}\n")
    elif (tp / "SHA256SUMS").exists():
        (tp / "SHA256SUMS").unlink()
    return whl


def release_api(e, up_status="ahead", up_files=(), down_status="ahead"):
    e["put"](CMP, ahead("native/new.py", "src/arcadedb/core.py"))
    e["put"](UP, {"status": up_status, "ahead_by": 0 if up_status == "identical" else 1, "files": [{"filename": n} for n in up_files]})
    e["put"](DOWN, {"status": down_status, "ahead_by": 16, "files": []})


PINLINE = "repo o/r abc123 native src\n" + CHK


def test_release_pin_with_code_drift_is_fresh_and_visible(env):
    e, tp = env
    study(tp)
    release_api(e, "identical")
    code, out, _ = run(e, pins(tp, PINLINE))
    assert code == 0 and f"RELEASE-PIN repo o/r abc123 {NOTE}" in out and "fresh: 1 pin(s)" in out
    d = json.loads(run(e, tp, "--json")[1])
    assert d["status"] == "fresh" and d["release_pins"] == [{"repo": "o/r", "sha": "abc123", "tag": "26.11.1", "commits_after": 16}]
    release_api(e, "ahead", up_files=["pom.xml", "server/pom.xml"])    # the release commit only bumps versions outside the watched prefixes (the engine case a3a5d12457 -> tag)
    assert run(e, tp)[0] == 0


def test_release_pin_other_pin_lines_still_count(env):
    e, tp = env
    study(tp)
    release_api(e, "identical")
    code, out, _ = run(e, pins(tp, PINLINE + "path " + str(tp / "gone") + "\n"))
    assert code == 3 and "STALE-PIN path missing" in out and "RELEASE-PIN" in out   # a stale pin elsewhere still stops the study


def test_dev_pin_with_drift_stays_stale(env):
    e, tp = env
    release_api(e, "identical")
    study(tp, wheel="arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl")      # a dev wheel: no release version
    code, out, _ = run(e, pins(tp, PINLINE))
    assert code == 3 and "STALE-PIN repo o/r abc123: default branch is 2 commit(s) ahead and changed native/new.py" in out and "RELEASE-PIN" not in out
    study(tp, sums=False)                                                                # a study without any sha256 pin of a wheel or jar
    assert run(e, tp)[0] == 3
    (tp / "SHA256SUMS").write_text("0" * 64 + "  prep.sh\n")                             # SHA256SUMS lists only scripts
    assert run(e, tp)[0] == 3
    study(tp, wheel="arcadedb-26.11.1-SNAPSHOT.jar")                                      # snapshot jars are dev builds too
    (tp / "SHA256SUMS").write_text(f"{__import__('hashlib').sha256(b'wheel bytes').hexdigest()}  {tp / 'wheels' / 'arcadedb-26.11.1-SNAPSHOT.jar'}\n")
    assert run(e, tp)[0] == 3


def test_artifact_must_exist_and_match_its_sha256(env):
    e, tp = env
    release_api(e, "identical")
    study(tp, sha="1" * 64)                                                              # the file is not the pinned one
    assert run(e, pins(tp, PINLINE))[0] == 3
    study(tp)
    assert run(e, tp)[0] == 0
    (tp / "wheels" / WHEEL).unlink()                                                     # the pinned file is gone
    assert run(e, tp)[0] == 3
    study(tp)                                                                            # one doubtful artifact disqualifies the study, a good one next to it does not help
    with open(tp / "SHA256SUMS", "a") as fh:
        fh.write(f"{'2' * 64}  {tp}/wheels/arcadedb-26.11.1-py3-none-any.whl\n")
    assert run(e, tp)[0] == 3


def test_pin_not_in_release_history_stays_stale(env):
    e, tp = env
    study(tp)
    for status in ("behind", "diverged"):                                                # pin newer than the tag, or on another branch
        release_api(e, status)
        assert run(e, pins(tp, PINLINE))[0] == 3, status
    release_api(e, "ahead", down_status="diverged")                                       # the tag is not on the default branch
    assert run(e, tp)[0] == 3
    release_api(e, "identical")
    os.remove(tp / "data" / "repos_o_r_compare_abc123...26.11.1_per_page_100.json")      # the tag does not exist (404 from the fake): old rule
    assert run(e, tp)[0] == 3


def test_pin_lagging_the_release_in_watched_code_stays_stale(env):
    e, tp = env
    study(tp)
    release_api(e, "ahead", up_files=["native/fix.py"])
    code, out, _ = run(e, pins(tp, PINLINE))
    assert code == 3 and "RELEASE-PIN" not in out
    release_api(e, "ahead", up_files=["native/README.md"])                                # docs only between pin and tag: still a release pin
    assert run(e, tp)[0] == 0


def test_release_check_api_failure_is_unknown(env):
    e, tp = env
    study(tp)
    release_api(e, "identical")
    code, out, _ = run(e, pins(tp, PINLINE), extra={"FAKE_GH_FAIL": "dial tcp: network is unreachable"})
    assert code == 4 and "UNKNOWN-PIN repo" in out                                       # the existing PINCHECK-UNKNOWN behaviour


def test_compare_helper_separates_missing_tag_from_api_failure(monkeypatch):
    sys.path.insert(0, os.path.dirname(TOOL))
    import pin_check

    def fail(why):
        def gh_json(args, timeout):
            raise pin_check.Unknown(f"gh api {args[-1]} failed: {why}")
        return gh_json

    monkeypatch.setattr(pin_check, "gh_json", fail("gh: Not Found (HTTP 404)"))
    assert pin_check.compare("o/r", "abc123", "26.11.1", 5) is None                      # no such tag: not a release pin
    monkeypatch.setattr(pin_check, "gh_json", fail("HTTP 502: bad gateway"))
    with pytest.raises(pin_check.Unknown):
        pin_check.compare("o/r", "abc123", "26.11.1", 5)                                 # anything else stays Unknown


def test_artifact_version_names():
    sys.path.insert(0, os.path.dirname(TOOL))
    import pin_check
    v = pin_check.artifact_version
    assert v("/x/arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl") == "26.11.1"
    assert v("/x/arcadedb_jvm-26.11.1.post1-py3-none-any.whl") == "26.11.1.post1"
    assert v("/x/arcadedb-26.11.1.dev2-py3-none-any.whl") is None
    assert v("/x/arcadedb-engine-26.11.1.jar") == "26.11.1" and v("/x/arcadedb-engine-26.11.1-shaded.jar") == "26.11.1"
    assert v("/x/arcadedb-engine-26.11.1-SNAPSHOT.jar") is None and v("/x/jvector-4.0.2.jar") is None
    assert v("/x/notes.whl") is None


def test_newer_post_tags_lists_the_post_releases_of_the_pinned_tag_in_order():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pin_check_mod", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    names = ["26.11.1", "26.11.1.post10", "26.11.1.post2", "26.11.1.post1", "26.11.1.dev1", "26.11.10.post1", "26.10.2.post1"]
    assert mod.newer_post_tags("26.11.1", names) == ["26.11.1.post1", "26.11.1.post2", "26.11.1.post10"]
    assert mod.newer_post_tags("26.10.2", names) == ["26.10.2.post1"] and mod.newer_post_tags("26.11.1", []) == [] and mod.newer_post_tags("26.12.0", names) == []
