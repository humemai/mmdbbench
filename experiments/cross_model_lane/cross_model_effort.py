"""The search effort of the cross-model lane's vector step: one recall operating point for every engine (FAIRNESS F7, COMPARATORS.md, mmdbbench#335).

The rule is written once: the MEAN recall over the bindings of an operation is at least `data.RECALL_FLOOR` against the exact top-10, recall@10 (top-100, recall@100, for CM12) (amendment of 2026-12-19, second; the dense lane's `select_operating_point` reads a mean recall too). The worst
binding is recorded beside it and never judged on its own. An approximate index answers at the breadth its effort knob sets (pgvector
`hnsw.ef_search`, ArcadeDB `efSearch`, SurrealDB the second number of `<|k,ef|>`, LadybugDB `efs`, MongoDB `numCandidates`, Qdrant `hnsw_ef`, ArangoDB `nProbe`), and an engine's
default can be too small for the real corpus (pgvector at 40 read 0.80, 0.50 and 0.50 on 1,000,000 cases). So, before any timed cell, `qualify` walks a ladder of efforts per
operation and picks the smallest one whose mean recall over all parameter bindings of that operation reaches the floor. CM12 asks for 100 neighbours, so it walks a
ladder of its own against the exact top-100 (recall@100, the same floor), without the rungs under 100 where the knob is a candidate list (ArangoDB's nProbe counts lists, not candidates). The same values as the dense lane's beam sweep
(`dense_beam.EF_LIST`, `dense_beam.nprobe_values`) are the rungs, extended upward; the choice reads recall only, never a time.

The record of an operation (`forms_<engine>.json`, `forms[op]["effort"]`, and on every timed row as `effort`):

    mode        "ladder" (searched), "follows" (CM07 takes the value of CM01, its vector step), "exact" (the engine searches exactly: no ladder), "no_knob" (approximate, no
                documented effort setting), "exact_form" (this operation's vector step is the exact form on an engine that has a knob elsewhere)
    knob        the setting's name
    floor       the recall floor
    ladder      the rungs
    rule        "mean" (a record without it was walked under the first rule, the minimum over the bindings: `cross_model_verdict.py` reads it again under the mean)
    steps       [{value, recall_min, recall_mean, bindings}] for every rung tried, in order (the walk stops at the first rung whose mean reaches the floor)
    chosen      the rung applied (the first whose mean reached the floor; when none did, the rung with the best mean recall, and the cell stays `wrong`)
    reached     whether the mean recall at `chosen` reaches the floor
    best_recall the best mean recall over the rungs
    chosen_recall_mean, chosen_recall_min   the mean and the worst binding at `chosen`
    readback    the value the engine reports after `set_effort` (and `readback_at_run` on the timed row)
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import cross_model_data as data  # noqa: E402
import dense_beam  # noqa: E402
import table_core as core  # noqa: E402

# The dense lane's beam values (50, 100, 200, 400), continued upward: the real corpus needs more than the stand-in did.
EXTRA_RUNGS = (800, 1600, 3200)
VECTOR_OPS = ("CM01", "CM02", "CM03", "CM04", "CM07", "CM12")  # the operations with a vector step


def ef_ladder(default=None, cap=None):
    """Ascending HNSW-style rungs: the engine's default (when it has one below the dense lane's list), the dense lane's `EF_LIST`, then `EXTRA_RUNGS`; every value above `cap` (the
    engine's own maximum) is dropped and the cap itself is the last rung."""
    vals = set(dense_beam.ef_values()) | set(EXTRA_RUNGS)
    if default:
        vals.add(int(default))
    if cap:
        vals = {v for v in vals if v < cap} | {int(cap)}
    return sorted(vals)


def nprobe_ladder(default, nlists):
    """ArangoDB's IVF: the dense lane's multiples of the default nProbe (`dense_beam.nprobe_values`), then a probe of every list (the exact end of the ladder)."""
    return sorted(set(dense_beam.nprobe_values(default, nlists)) | {int(nlists)})


class EffortMixin:
    """The effort protocol of an engine class. A class with an approximate vector step sets `EFFORT_KNOB`, `EFFORT_OPS` (the operations whose vector step is the approximate form),
    `effort_ladder()`, `_apply_effort(v)` (a no-op when the value only enters the statements it builds) and `_read_effort()` (the value as the engine, or the statement it will be sent,
    holds it). An exact engine sets `EFFORT_NA` instead."""

    EFFORT_KNOB = None
    EFFORT_IS_CANDIDATES = True  # the knob is the length of a candidate list, so no rung under the answer's k is tried
    EFFORT_NA = ""
    EFFORT_OPS = ()
    EFFORT_FOLLOWS = {"CM07": "CM01"}  # the write operation whose vector step is the read operation's
    effort = None

    def effort_ladder(self):
        raise NotImplementedError

    def _apply_effort(self, v):
        pass

    def _read_effort(self):
        raise NotImplementedError

    def set_effort(self, v):
        v = int(v)
        self.effort = v
        self._apply_effort(v)
        got = int(self._read_effort())
        if got != v:
            raise RuntimeError(
                f"{self.EFFORT_KNOB} read back {got}, not {v}: the cell would stamp an effort it did not run"
            )
        return got


def _recall(seeds, exact):
    return len(set(seeds) & set(exact)) / len(exact) if exact else 1.0


def judge(recalls, floor=None):
    """The one recall verdict of an operation: (ok, mean, worst, note) from the recalls of its bindings (each binding once per pass; a cell with several passes gives the
    per-pass means to `mean_of_passes` first). The mean must reach the floor; the worst binding is returned for the record and never fails on its own."""
    floor = data.RECALL_FLOOR if floor is None else floor
    if not recalls:
        return False, 0.0, 0.0, "no recall was measured"
    mean, worst = math.fsum(recalls) / len(recalls), min(recalls)
    ok = mean >= floor
    return ok, mean, worst, "" if ok else f"mean recall {mean:.3f} (worst binding {worst:.2f}) is under {floor}"


def judge_passes(passes, floor=None):
    """`judge` for a timed cell that runs the same bindings in several passes: the recall of every binding is counted once per pass (a list of lists), each pass gives its mean,
    and the figure is the mean of those means; the worst is the lowest single recall of any binding in any pass. Returns (ok, mean, worst, note)."""
    floor = data.RECALL_FLOOR if floor is None else floor
    passes = [p_ for p_ in passes if p_]
    if not passes:
        return judge([], floor)
    mean = math.fsum(math.fsum(p_) / len(p_) for p_ in passes) / len(passes)
    worst = min(r for p_ in passes for r in p_)
    ok = mean >= floor
    return ok, mean, worst, "" if ok else f"mean recall {mean:.3f} (worst binding {worst:.2f}) is under {floor}"


def describe(eng, op):
    """The record of an operation that has no ladder, or None when the engine has a ladder for it."""
    knob = getattr(eng, "EFFORT_KNOB", None)
    if op in getattr(eng, "EFFORT_EXACT_OPS", ()):
        return {"mode": "exact_form", "knob": knob, "note": "the vector step of this operation is the exact form"}
    if getattr(eng, "EFFORT_NA", "") and knob is None:
        mode = "exact" if getattr(eng, "EFFORT_EXACT", True) else "no_knob"
        return {"mode": mode, "knob": None, "note": eng.EFFORT_NA}
    if op in getattr(eng, "EFFORT_OPS", ()) or op in getattr(eng, "EFFORT_FOLLOWS", {}):
        return None
    return {"mode": "exact_form", "knob": knob, "note": "the vector step of this operation is the exact form"}


def choose(eng, op, method, params, golden, floor=None):
    """Walk the ladder of `eng` for `op` with the engine's own form `method`, on every binding, against the exact top-k of the golden file (10, and 100 for CM12); recall only, no timing."""
    floor = data.RECALL_FLOOR if floor is None else floor
    ladder = list(eng.effort_ladder())
    if eng.EFFORT_IS_CANDIDATES:  # a candidate list shorter than the answer cannot hold it
        ladder = [v for v in ladder if v >= data.op_k(op)]
    rec = {"mode": "ladder", "rule": "mean", "knob": eng.EFFORT_KNOB, "floor": floor, "ladder": ladder, "steps": []}
    best = None
    for v in ladder:
        eng.set_effort(v)
        recalls = []
        try:
            for i, b in enumerate(params[op]):
                core.arm_query(op, method, eng)  # one query of the search, under the cap of one query (#846)
                try:
                    r = getattr(eng, method)(b)
                finally:
                    core.disarm_query()
                recalls.append(_recall(list(r["seeds"]), golden[op][i]["exact"]))
        except Exception as ex:  # noqa: BLE001  the form itself fails (not a recall question): the form check that follows reports it
            rec.update(mode="error", error=f"{type(ex).__name__}: {ex}"[:300])
            if core.stopped_outcome(fallback="error") == "out of memory":
                rec["outcome"] = "out of memory"
            return rec
        step = {
            "value": v,
            "recall_min": min(recalls),
            "recall_mean": math.fsum(recalls) / len(recalls),
            "bindings": len(recalls),
        }
        rec["steps"].append(step)
        if best is None or step["recall_mean"] > best["recall_mean"]:
            best = step
        if step["recall_mean"] >= floor:
            break
    reached = rec["steps"][-1]["recall_mean"] >= floor
    chosen = rec["steps"][-1] if reached else best
    rec.update(
        chosen=chosen["value"],
        reached=reached,
        best_recall=best["recall_mean"],
        chosen_recall_mean=chosen["recall_mean"],
        chosen_recall_min=chosen["recall_min"],
    )
    rec["readback"] = eng.set_effort(chosen["value"])
    return rec


def _no_knob_cm02(eng, method, params, golden, exact, floor=None):
    """CM02 on an engine whose index form takes no effort setting (#883): the documented filtered index form runs once on every binding against the exact top-10; it stays when
    the mean recall reaches the floor, else the exact form runs. The record says which."""
    floor = data.RECALL_FLOOR if floor is None else floor
    recalls = []
    try:
        for i, b in enumerate(params["CM02"]):
            core.arm_query("CM02", method, eng)
            try:
                r = getattr(eng, method)(b)
            finally:
                core.disarm_query()
            recalls.append(_recall(list(r["seeds"]), golden["CM02"][i]["exact"]))
    except Exception as ex:  # noqa: BLE001  the form itself fails: the form check that follows reports it
        rec = {"mode": "error", "knob": None, "error": f"{type(ex).__name__}: {ex}"[:300]}
        if core.stopped_outcome(fallback="error") == "out of memory":
            rec["outcome"] = "out of memory"
        return rec
    ok, mean, worst, note = judge(recalls, floor)
    rec = {
        "mode": "no_knob",
        "knob": None,
        "floor": floor,
        "note": getattr(eng, "EFFORT_NA", ""),
        "chosen_recall_mean": mean,
        "chosen_recall_min": worst,
    }
    if not ok:
        rec.update(
            mode="exact_fallback",
            method=exact,
            note=f"the filtered index form has no effort setting and reaches {mean:.3f}, under {floor}: the exact form runs",
        )
    return rec


def qualify_effort(eng, op, forms, params, golden):
    """The effort record of one operation, applied to `eng` (the value stays set for the form check that follows). None when the engine has no vector step for it."""
    from cross_model_cells import forms_of  # the cells module imports this one only inside functions

    if op not in VECTOR_OPS or op not in params:
        return None
    exact = getattr(eng, "CM02_EXACT", None)
    if op == "CM02" and exact and hasattr(eng, exact) and not getattr(eng, "EFFORT_KNOB", None):
        return _no_knob_cm02(eng, forms_of(eng, op)[0], params, golden, exact)
    d = describe(eng, op)
    if d is not None:
        return d
    follows = getattr(eng, "EFFORT_FOLLOWS", {}).get(op)
    if follows and op not in eng.EFFORT_OPS:
        prior = forms.get(follows)
        if prior is None:
            return None
        src = prior.get("effort") or {}
        if (
            src.get("mode") != "ladder"
        ):  # no rung to follow: the default effort has no recall floor, so it is never taken instead
            lost = "out of memory" in (src.get("outcome"), prior.get("outcome"))
            return {
                "mode": "error",
                "knob": eng.EFFORT_KNOB,
                "from": follows,
                "outcome": "out of memory" if lost else "error",
                "error": f"no search effort from {follows}: {src.get('error') or prior.get('error') or prior.get('outcome')}"[
                    :300
                ],
            }
        rec = {
            **{
                k: src[k]
                for k in (
                    "knob",
                    "floor",
                    "chosen",
                    "reached",
                    "best_recall",
                    "rule",
                    "chosen_recall_mean",
                    "chosen_recall_min",
                )
                if k in src
            },
            "mode": "follows",
            "from": follows,
        }
        rec["readback"] = eng.set_effort(rec["chosen"])
        return rec
    rec = choose(eng, op, forms_of(eng, op)[0], params, golden)
    exact = getattr(eng, "CM02_EXACT", None)
    if op == "CM02" and rec.get("mode") == "ladder" and not rec["reached"] and exact and hasattr(eng, exact):
        # the one rule of CM02 (#883): the documented filtered index form with the ladder, and the exact form when no rung reaches the floor; the record says which one runs
        rec = {
            **rec,
            "mode": "exact_fallback",
            "method": exact,
            "note": "no rung of the ladder reaches the floor with the filtered index form: the exact form runs",
        }
    return rec


def needs_effort(eng, op):
    """True when `op` runs an approximate vector step on an engine with an effort knob: its form must carry an effort record."""
    return (
        bool(getattr(eng, "EFFORT_KNOB", None))
        and op in VECTOR_OPS
        and (op in eng.EFFORT_OPS or op in eng.EFFORT_FOLLOWS)
    )


def apply(eng, rec):
    """Set the recorded effort on an engine opened for a timed cell; returns the value the engine reports (None when nothing is set)."""
    if not rec or rec.get("mode") not in ("ladder", "follows"):
        return None
    return eng.set_effort(rec["chosen"])
