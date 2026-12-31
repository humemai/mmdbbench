"""The stores of the shared text search pilot on ArcadeDB and Elasticsearch, without a database."""

from argparse import Namespace
import sys

import pytest

import multi_client_text_engines as stores
import shared_pilot as pilot

data = stores.data


def test_arcade_records_reject_a_stale_token_property():
    row = {"id": "a", "share": 1, "contents": "new text", "tokens": "old text"}
    session = stores.Arcade(Namespace(_rows=lambda sql: [row]), {})
    with pytest.raises(ValueError, match="stored fields disagree"):
        session.records()
    row["tokens"] = data.token_text(row["contents"])
    assert session.records() == [("a", (1, "new text"))]


def test_elasticsearch_server_listens_locally_in_private_folders(tmp_path):
    cmd, env = stores.elastic_command(tmp_path, "1g")
    assert f"-Epath.data={tmp_path / 'data'}" in cmd
    assert "-Ehttp.host=127.0.0.1" in cmd
    assert "-Esearch.default_allow_partial_results=false" in cmd
    assert env["ES_JAVA_OPTS"] == "-Xmx1g"
    assert env["ES_PATH_CONF"] == str(tmp_path / "config")


def test_elasticsearch_requires_the_text_check(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["shared_pilot.py", "elasticsearch"])
    with pytest.raises(SystemExit) as exc:
        pilot.main()
    assert exc.value.code == 2


def test_text_pilot_refuses_an_elasticsearch_image_override(monkeypatch):
    monkeypatch.setenv("TEXTLANE_ES_IMAGE", "other")
    with pytest.raises(ValueError, match="pinned Elasticsearch"):
        pilot.launch(Namespace(backend="elasticsearch", text=True), None, "0,1")
