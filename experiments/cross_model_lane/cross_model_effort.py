"""The search effort of the cross-model lane's vector step: one recall operating point for every engine (FAIRNESS F7, COMPARATORS.md, mmdbbench#335).

The rule is written once: recall@10 of at least `data.RECALL_FLOOR` against the exact top-10. An approximate index answers at the breadth its effort knob sets (pgvector
`hnsw.ef_search`, ArcadeDB `efSearch`, SurrealDB the second number of `<|k,ef|>`, LadybugDB `efs`, MongoDB `numCandidates`, Qdrant `hnsw_ef`, ArangoDB `nProbe`), and an engine's
default can be too small for the real corpus (pgvector at 40 read 0.80, 0.50 and 0.50 on 1,000,000 cases). So, before any timed cell, `qualify` walks a ladder of efforts per
operation and picks the smallest one whose recall@10 reaches the floor for ALL parameter bindings of that operation. The same values as the dense lane's beam sweep
(`dense_beam.EF_LIST`, `dense_beam.nprobe_values`) are the rungs, extended upward; the choice reads recall only, never a time.

The record of an operation (`forms_<engine>.json`, `forms[op]["effort"]`, and on every timed row as `effort`):

    mode        "ladder" (searched), "follows" (CM07 takes the value of CM01, its vector step), "exact" (the engine searches exactly: no ladder), "no_knob" (approximate, no
                documented effort setting), "exact_form" (this operation's vector step is the exact form on an engine that has a knob elsewhere)
    knob        the setting's name
    floor       the recall floor
    ladder      the rungs
    steps       [{value, recall_min, recall_mean, bindings}] for every rung tried, in order (the walk stops at the first rung that reaches the floor)
    chosen      the rung applied (the first that reached the floor; when none did, the rung with the best minimum recall, and the cell stays `wrong`)
    reached     whether `chosen` reaches the floor on all bindings
    best_recall the best minimum recall over the rungs
    readback    the value the engine reports after `set_effort` (and `readback_at_run` on the timed row)
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import cross_model_data as data  # noqa: E402
import dense_beam  # noqa: E402

# The dense lane's beam values (50, 100, 200, 400), continued upward: the real corpus needs more than the stand-in did.
EXTRA_RUNGS = (800, 1600, 3200)
VECTOR_OPS = ("CM01", "CM02", "CM03", "CM04", "CM07")  # the operations with a vector step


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


def describe(eng, op):
    """The record of an operation that has no ladder, or None when the engine has a ladder for it."""
    knob = getattr(eng, "EFFORT_KNOB", None)
    if getattr(eng, "EFFORT_NA", "") and knob is None:
        mode = "exact" if getattr(eng, "EFFORT_EXACT", True) else "no_knob"
        return {"mode": mode, "knob": None, "note": eng.EFFORT_NA}
    if op in getattr(eng, "EFFORT_OPS", ()) or op in getattr(eng, "EFFORT_FOLLOWS", {}):
        return None
    return {"mode": "exact_form", "knob": knob, "note": "the vector step of this operation is the exact form"}


def choose(eng, op, method, params, golden, floor=None):
    """Walk the ladder of `eng` for `op` with the engine's own form `method`, on every binding, against the exact top-10 of the golden file; recall only, no timing."""
    floor = data.RECALL_FLOOR if floor is None else floor
    ladder = list(eng.effort_ladder())
    rec = {"mode": "ladder", "knob": eng.EFFORT_KNOB, "floor": floor, "ladder": ladder, "steps": []}
    best = None
    for v in ladder:
        eng.set_effort(v)
        recalls = []
        try:
            for i, b in enumerate(params[op]):
                r = getattr(eng, method)(b)
                recalls.append(_recall(list(r["seeds"]), golden[op][i]["exact"]))
        except Exception as ex:  # noqa: BLE001  the form itself fails (not a recall question): the form check that follows reports it
            rec.update(mode="error", error=f"{type(ex).__name__}: {ex}"[:300])
            return rec
        step = {
            "value": v,
            "recall_min": min(recalls),
            "recall_mean": sum(recalls) / len(recalls),
            "bindings": len(recalls),
        }
        rec["steps"].append(step)
        if best is None or step["recall_min"] > best["recall_min"]:
            best = step
        if step["recall_min"] >= floor:
            break
    reached = rec["steps"][-1]["recall_min"] >= floor
    chosen = rec["steps"][-1] if reached else best
    rec.update(chosen=chosen["value"], reached=reached, best_recall=best["recall_min"])
    rec["readback"] = eng.set_effort(chosen["value"])
    return rec


def qualify_effort(eng, op, forms, params, golden):
    """The effort record of one operation, applied to `eng` (the value stays set for the form check that follows). None when the engine has no vector step for it."""
    from cross_model_cells import forms_of  # the cells module imports this one only inside functions

    if op not in VECTOR_OPS or op not in params:
        return None
    d = describe(eng, op)
    if d is not None:
        return d
    follows = getattr(eng, "EFFORT_FOLLOWS", {}).get(op)
    if follows and op not in eng.EFFORT_OPS:
        src = (forms.get(follows) or {}).get("effort")
        if not src or src.get("mode") != "ladder":
            return None
        rec = {
            **{k: src[k] for k in ("knob", "floor", "chosen", "reached", "best_recall")},
            "mode": "follows",
            "from": follows,
        }
        rec["readback"] = eng.set_effort(rec["chosen"])
        return rec
    return choose(eng, op, forms_of(eng, op)[0], params, golden)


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
