"""The campaign cell an overlay entry carries columns from is the cell of its own arm AND build (the two ArcadeDB builds share one backend key)."""

import export_web as EW


def _entry(build, **metrics):
    return {"backend_key": "arcadedb_dense_embedded", "build": build, "metrics": dict(metrics)}


def test_mutate_columns_come_from_the_entrys_own_build():
    campaign = {
        EW._arm_key(e): e
        for e in (
            _entry("jvm", **{"after insert p50 ms": {"median": 1.075}}),
            _entry("native", **{"after insert p50 ms": {"median": 1.104}}),
        )
    }
    overlay = [_entry("jvm"), _entry("native")]
    EW._carry_mutate(overlay, campaign, ["after insert p50 ms"])
    assert overlay[0]["metrics"]["after insert p50 ms"]["median"] == 1.075
    assert overlay[1]["metrics"]["after insert p50 ms"]["median"] == 1.104


def test_beam_columns_come_from_the_entrys_own_build(monkeypatch):
    monkeypatch.setattr(EW, "_FROZEN_ROWS", [{"lane": "l3d", "beam_kind": "ef"}])
    col = EW._beam_metrics()[0][1]
    campaign = {
        EW._arm_key(e): e for e in (_entry("jvm", **{col: {"median": 10}}), _entry("native", **{col: {"median": 20}}))
    }
    overlay = [_entry("jvm"), _entry("native")]
    EW._carry_beam(overlay, campaign)
    assert [e["metrics"][col]["median"] for e in overlay] == [10, 20]


def test_a_build_with_no_campaign_cell_gets_nothing_from_the_other_build():
    campaign = {EW._arm_key(e): e for e in (_entry("native", **{"after insert p50 ms": {"median": 1.104}}),)}
    overlay = [_entry("jvm")]
    EW._carry_mutate(overlay, campaign, ["after insert p50 ms"])
    assert "after insert p50 ms" not in overlay[0]["metrics"]
