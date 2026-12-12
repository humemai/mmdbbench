"""The public data manifest of the next run (datasets/manifest.json, humemai/mmdbbench#118) and what is generated from it.

The checksum list, the fetch script and the tables of docs/reproduce-next.md are written by tools/build_dataset_manifest.py and must equal what
it renders from the committed manifest. The manifest holds public facts only. No network, no data: the tests read files of the repository.
"""

import json
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
import build_dataset_manifest as bdm  # noqa: E402

with open(bdm.MANIFEST, encoding="utf-8") as _f:
    RAW = _f.read()
MANIFEST = json.loads(RAW)
FILES = [f for d in MANIFEST["datasets"] for f in d["files"]]


def test_generated_files_equal_what_the_manifest_renders():
    assert bdm.main_check() == []


def test_every_file_has_a_size_and_a_sha256():
    assert FILES
    for f in FILES:
        assert isinstance(f["bytes"], int) and f["bytes"] > 0, f["path"]
        assert re.fullmatch(r"[0-9a-f]{64}", f["sha256"]), f["path"]
        assert f["kind"] in ("download", "range", "generated", "form"), f["path"]
    paths = [f["path"] for f in FILES]
    assert len(paths) == len(set(paths))


def test_a_downloadable_file_names_its_source_and_a_generated_one_its_command():
    for f in FILES:
        if f["kind"] in ("download", "range"):
            assert f["url"].startswith("https://"), f["path"]
        if f["kind"] == "range":
            m = re.fullmatch(r"0-(\d+)", f["range"])
            assert m and int(m.group(1)) + 1 == f["bytes"], f["path"]
        if f["kind"] == "generated":
            assert f["command"], f["path"]


@pytest.mark.parametrize(
    "needle",
    [
        "/home/",
        "/Users/",
        "build-scratch",
        ".notes",
        "@",
        "token",
        "apikey",
        "api_key",
        "password",
        "secret",
        "x-api-key",
    ],
)
def test_the_manifest_holds_no_private_fact(needle):
    assert needle not in RAW.lower()


def test_a_prefix_is_not_patched_and_says_what_its_header_holds():
    prefixes = [f for f in FILES if f["kind"] == "range"]
    assert len(prefixes) == 2
    for f in prefixes:
        assert f["header_count_on_disk"] > f["count"], f["path"]
        assert f.get("host_md5_matches") is None, f["path"]


def test_the_wikipedia_host_md5_matches_for_whole_files_only():
    for f in FILES:
        if f["path"].startswith("wiki-cohere-768/") and f["kind"] == "download":
            assert f["host_md5_matches"] is True, f["path"]
        if f["path"].startswith("caselaw-1536/"):
            assert f.get("host_md5") is None, f["path"]


def test_the_fetch_script_parses():
    subprocess.run(["bash", "-n", bdm.FETCH], check=True)


def test_the_guide_is_in_the_navigation_and_linked():
    with open(os.path.join(REPO, "mkdocs.yml"), encoding="utf-8") as f:
        assert "reproduce-next.md" in f.read()
    with open(os.path.join(REPO, "README.md"), encoding="utf-8") as f:
        assert "docs/reproduce-next.md" in f.read()


def test_the_guide_has_no_pip_install_and_no_em_dash():
    with open(bdm.GUIDE, encoding="utf-8") as f:
        text = f.read()
    assert "pip install" not in text and "uv pip" not in text
    assert "\u2014" not in text


def test_semantic_scholar_is_not_in_the_manifest_and_the_join_is_pinned_by_its_files():
    assert not [d["id"] for d in MANIFEST["datasets"] if "semantic" in d["id"]] and not [
        p for p in MANIFEST["pending"] if "semantic" in p["id"]
    ]
    join = [d for d in MANIFEST["datasets"] if d["id"] == "caselaw-courtlistener-join"][0]
    assert sorted(f["path"].split("/")[-1] for f in join["files"]) == [
        "edges_1000000.u32",
        "edges_3000000.u32",
        "edges_7414023.u32",
    ]
    for f in join["files"]:
        assert f["bytes"] == 8 * f["rows"], f["path"]  # two uint32 per edge
    assert join["counts"]["caselaw_rows"] == 7414023 and "build_caselaw_join.py" in join["files"][0]["command"]


LARGE = [d for d in MANIFEST["datasets"] if d.get("size") == "large"]


def test_the_large_size_has_its_own_sums_and_fetch_script():
    assert LARGE
    for path, size in ((bdm.SUMS, "small"), (bdm.LARGE_SUMS, "large")):
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        want = [f["path"] for d in MANIFEST["datasets"] if d.get("size", "small") == size for f in d["files"]]
        assert [ln.split("  ", 1)[1] for ln in lines] == want
    subprocess.run(["bash", "-n", bdm.LARGE_FETCH], check=True)


def test_every_dataset_path_starts_with_its_id():
    for d in MANIFEST["datasets"]:
        for f in d["files"]:
            assert f["path"].startswith(d["id"] + "/"), f["path"]


def test_the_openalex_files_are_those_of_the_hugging_face_listing_pin():
    pin = json.load(open(os.path.join(REPO, "datasets", "hf-openalex.json"), encoding="utf-8"))
    mine = [f for d in MANIFEST["datasets"] if d["id"].startswith("openalex-works") for f in d["files"]]
    small = [f for f in mine if "/small/" in f["path"]]
    large = [f for f in mine if "/large/" in f["path"]]
    ids = [f for f in mine if "/ids/" in f["path"]]
    assert (len(small), len(large), len(ids)) == (
        pin["folders"]["small"]["files"],
        pin["folders"]["large"]["files"],
        pin["folders"]["ids"]["files"],
    )
    assert sum(f["bytes"] for f in small) == pin["folders"]["small"]["bytes"]
    assert sum(f["bytes"] for f in large) == pin["folders"]["large"]["bytes"]
    assert [f["sha256"] for f in mine if f["path"].endswith("/SHA256SUMS")] == [pin["sha256sums_sha256"]]
