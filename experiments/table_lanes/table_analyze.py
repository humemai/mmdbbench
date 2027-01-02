"""Verdicts per cell from the rows of a study (PREREG sections 8 to 10). Pure functions over rows; no engine, no host."""

import math
import os
import statistics
import sys

import table_core as core
import table_tpcc as tpcc
import row_provenance

sq = core.sq

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bounded_class as bc  # noqa: E402
from vector_lane import verdict as vv  # noqa: E402  (one implementation of the mixed-load figure and the A/A verdict)


PASS_ID = None  # the identity of a mixed pass (mixed_pass.py `analyze`); None reads the per-lane pass, whose rows carry no `mixed_pass`


ANSWERED = core.ANSWERED


def valid(rows, mode):
    return [
        r
        for r in rows
        if r.get("mode") == mode and r.get("valid") and r.get("outcome") in ANSWERED and r.get("metrics")
    ]


def by_cell(rows):
    out = {}
    for r in rows:
        out.setdefault(core.cell_id(r), []).append(r)
    return out


def solo_stats(rows):
    """Per cell figures for the schedule: peak memory, bytes per second, busy cores, heat, wall time (medians of the valid solo runs)."""
    out = []
    for cid, rs in sorted(by_cell(valid(rows, "solo")).items()):

        def med(key, default=0.0):
            v = [r.get(key) for r in rs if r.get(key) is not None]
            return statistics.median(v) if v else default

        wall = med("wall_s", 1.0)
        cpu, io = core.cpu_and_io(rs)
        heat = (
            (med("temp_max_c", None) or 0) - (med("temp_start_c", None) or 0)
            if any(r.get("temp_max_c") is not None for r in rs)
            else cpu
        )
        # the admission figure of the shared queue is a peak, not a median: the largest of (client maxrss plus server container peak) over the valid solo runs (#378)
        # a server inside the driver's scope (`scoped_server`) is in the scope's peak and in no figure of its own (#1112)
        peak = max(
            (
                (r.get("cgroup_peak_mib") or 0.0)
                if r.get("scoped_server")
                else (r.get("maxrss_mib") or 0.0) + (r.get("server_mem_peak_mib") or 0.0)
                for r in rs
            ),
            default=0.0,
        )
        out.append(
            {
                "id": cid,
                "rss": peak,
                "io_rate": io / max(wall, 1e-6),
                "cores": cpu / max(wall, 1e-6),
                "heat": heat,
                "wall": wall,
            }
        )
    return out


def engine_versions(rows):
    """{backend: sorted engine versions} over the valid runs of the given rows."""
    out = {}
    for r in rows:
        if r.get("valid") and r.get("engine_version"):
            out.setdefault(r["backend"], set()).add(r["engine_version"])
    return {b: sorted(v) for b, v in out.items()}


def _table_log(row, name):
    v = (row.get("metrics") or {}).get(name)
    return None if v is None or not v > 0 else math.log(v)


def _table_index(row):
    return core.run_index(row["metrics"])


def own_invalid(row):
    """True for a run that is invalid for the cell's own reason (a crash, a wrong answer, settings that differ), not the host's (foreign load, heat) and not a first
    memory end that the queue repeats at the full cap: the runs `shared_queue.MAX_OWN_INVALID` counts."""
    if row.get("valid") or row.get("valid") is None:
        return False
    return not str(row.get("invalid_reason") or "").startswith((*sq.HOST_REASONS, sq.MEMORY_END_PREFIX))


def run_figure_of(row):
    """The figure the queue's spread rule reads of a valid run: None for a run that did not answer (over the limit, not finished, out of memory, wrong), so the
    spread rule is off for a cell with such a run among its first runs (#878)."""
    return core.run_figure(row) if row.get("outcome") in ANSWERED else None


RELEVANCE = (
    "ndcg_cut_10",
    "recall_100",
)  # the scores of the text lane's scored classes (T02, T08), on their rows beside `metrics` (#857)


def relevance_figures(rows):
    """{score: {median, min, max}} over the counted runs that carry the scores, `judged_queries`, the number of questions scored, and `sample_sha256`, the
    identity of the scored sample; {} for a cell that has none. Runs of one cell on two samples are refused."""
    scored = [r for r in rows if all(r.get(k) is not None for k in RELEVANCE)]
    if not scored:
        return {}
    samples = {r.get("scored_sample_sha256") for r in scored}
    if len(samples) > 1:
        raise ValueError(f"the runs of one cell scored different samples: {sorted(samples, key=str)}")
    out = {"judged_queries": scored[0].get("judged_queries"), "sample_sha256": samples.pop()}
    for k in RELEVANCE:
        values = [r[k] for r in scored]
        out[k] = {"median": statistics.median(values), "min": min(values), "max": max(values)}
    return out


def _own_label(reason):
    r = str(reason or "")
    return "error" if r in ("errored", "no row") else r


def verdicts(rows, classes=None, rule=None):
    """The mixed-load figure per cell and the A/A control of the parallel pass (PREREG-vector-lane.md sections 6 and 12, the same code: `vector_lane.verdict`).

    EVERY scheduled cell is in the result (#878), with its outcome and the count of its runs per outcome (`outcomes`). A cell is read from its first finished
    runs in finish order (three by default, using the saved rule for earlier studies, `sq.runs_used`). A run that answered has a figure. A run that finished without one (over
    its limit, not finished, out of memory, cannot express, or a wrong answer) is censored: when one of the runs that are used
    is such a run the cell shows that outcome and no figure, and the spread rule does not apply. A cell whose runs were invalid for their own reason `MAX_OWN_INVALID`
    times is broken. ONE wrong run of a cell or of its copy makes it `wrong`, and `right_before_wrong` counts the runs that answered before it. A cell the pass did not run (`static` rows, or no run at all) shows
    that row's outcome or `not run`. The A/A control compares the control cell with its copy (`core.AA_SUFFIX`), permuted with all the others. Rows of more than one harness commit,
    or of more than one version or image of an engine, are refused (`row_provenance.refuse_mix`, #878)."""
    rows = [
        r for r in rows if r.get("mixed_pass") == PASS_ID or r.get("mode") != "parallel"
    ]  # only the rows of this pass (#588)
    row_provenance.refuse_mix(
        [r for r in rows if r.get("mode") == "parallel" and r.get("role", "data") == "data"], "analyse"
    )
    runs, own, par = {}, {}, {}
    # a filler (a run of a cell that already had its runs, started to keep the workers busy) is never data
    for r in sorted(
        (r for r in rows if r.get("mode") == "parallel" and r.get("role") == "data" and not r.get("extra_run")),
        key=lambda r: (
            r.get("t1") or r.get("t0", 0.0)
        ),  # the order the runs finished, as the queue read their figures (#731)
    ):
        k = core.row_key(r)
        if r.get("valid"):
            runs.setdefault(k, []).append(r)
            if r.get("outcome") in ANSWERED and r.get("metrics"):
                par.setdefault(k, []).append(r)
        elif own_invalid(r):
            own.setdefault(k, []).append(r)
    statics = {  # not a row that another mixed pass wrote
        core.row_key(r): r for r in rows if r.get("mode") == "static" and r.get("mixed_pass") in (None, PASS_ID)
    }
    extra_wrong = {}  # a filler is never data for a figure, but a wrong answer in one is still the database's
    for r in rows:
        if (
            r.get("mode") == "parallel"
            and r.get("role") == "data"
            and r.get("extra_run")
            and r.get("valid")
            and r.get("outcome") == "wrong"
        ):
            extra_wrong.setdefault(core.row_key(r), []).append(r)
    sched = rule or {}
    keys = set(runs) | set(own) | set(statics) | set(sched.get("cells", {})) | set(sched.get("needed", {}))
    cells = {}
    for key in sorted(keys):
        if key.endswith(core.AA_SUFFIX):
            continue
        rs, bad = runs.get(key, []), own.get(key, [])
        first = sq.runs_used(rs, run_figure_of, rule)  # saved schedule, or five for a study before #689 without one
        owed = sq.runs_owed([run_figure_of(r) for r in rs], rule)
        failed = sum(r.get("failed_transactions") or 0 for r in rs)  # TPC-C: transactions that never went through
        flagged = [r for r in first if r.get("window_flag")]  # a lifecycle run that answered and carries a flag (#915)
        counts = {}
        for r in rs:
            counts[r.get("outcome")] = counts.get(r.get("outcome"), 0) + 1
        for r in bad:
            lab = _own_label(r.get("invalid_reason"))
            counts[lab] = counts.get(lab, 0) + 1
        censor = [r.get("outcome") for r in first if r.get("outcome") not in ANSWERED]
        broken = len(bad) >= sq.MAX_OWN_INVALID and len(rs) < owed
        # one wrong run of the cell or of its A/A copy, used by the figure or not, ends the cell as `wrong`
        every = sorted(
            rs
            + runs.get(key + core.AA_SUFFIX, [])
            + extra_wrong.get(key, [])
            + extra_wrong.get(key + core.AA_SUFFIX, []),
            key=lambda r: r.get("t1") or r.get("t0", 0.0),
        )
        wrong_at = next((i for i, r in enumerate(every) if r.get("outcome") == "wrong"), None)
        if wrong_at is not None:
            outcome = "wrong"
        elif censor:
            outcome = censor[0]
        elif broken:
            outcome = "broken"
        elif not rs and key in statics:
            outcome = statics[key].get("outcome") or "not run"
        elif not rs:
            outcome = "not run"
        else:
            outcome = "answered"
        if outcome == "answered" and first and any(r.get("metrics") for r in first):
            names = sorted({m for r in first for m in r["metrics"]})
            fig = vv.cell_figure(
                [r for r in first if r.get("metrics")],
                index=_table_index,
                metrics=names,
                log_of=_table_log,
                value_of=lambda r, m: (r.get("metrics") or {}).get(m),
            )
            fig["resources"] = vv.resource_figures(first)
            if (
                first[0].get("clients") and "median_ms" not in names
            ):  # a timed client cell: latency is shown, and decides nothing
                tail = {k: vv.over_runs(r.get(k) for r in first) for k in ("median_ms", "p95_ms")}
                tail["ops"] = vv.over_runs(r.get("latency_samples", r.get("ops")) for r in first)
                # a p99 only when every counted run had the operations for one
                if all(r.get("p99_ms") is not None for r in first):
                    tail["p99_ms"] = vv.over_runs(r["p99_ms"] for r in first)
                fig["tail"] = {k: x for k, x in tail.items() if x}
            relevance = relevance_figures(first)
            if relevance:
                fig["relevance"] = relevance
        else:
            fig = {
                "n": 0,
                "index_mean": None,
                "index_sd": None,
            }  # a censored, wrong or unrun cell: its outcome, no figure
        mode = next((r["client_mode"] for r in rs if r.get("client_mode")), None)
        if mode:
            fig["client_mode"] = mode  # how the several clients of the cell ran (docs/multi-client.md)
        fig.update(
            {
                "outcome": outcome,
                "censored": outcome != "answered",
                "reasons": sorted(
                    {str(r.get("invalid_reason")) for r in bad}
                ),  # why the runs of a broken or wrong cell were invalid: the cell shows these, no number
                "outcomes": counts,
                "spread_over_limit": vv.spread_flag([run_figure_of(r) for r in rs], rule),
                "n_valid": len(rs),
                "n_own_invalid": len(bad),
                "runs_used": [
                    r.get("run_id") or r.get("queue_job") or r.get("job") for r in first
                ],  # a restart reuses a queue job (#733)
                "short": len(rs) < owed
                and not censor
                and wrong_at is None,  # a cell settled by a run over its limit is not short (#878)
            }
        )
        if wrong_at is not None:
            fig["right_before_wrong"] = sum(1 for r in every[:wrong_at] if r.get("outcome") in ANSWERED)
            bad_run = every[wrong_at]  # it may be a run of the copy or a filler, which nothing else here names
            fig["wrong_run"] = {
                "run": bad_run.get("run_id") or bad_run.get("queue_job") or bad_run.get("job"),
                "why": bad_run.get("answer_note"),
            }
        durability = bc.durability_of([*rs, *bad, *([statics[key]] if key in statics else [])])
        if durability:
            fig["durability"] = durability
        if key in statics and not rs:
            fig["error"] = statics[key].get("error")
            if statics[key].get("not_run_after"):  # not run: the same test failed without or with fewer clients
                fig.update(not_run_after=statics[key]["not_run_after"], short=False)
        if failed:
            fig["failed_transactions"] = failed
        if flagged:
            fig["window_flag"] = flagged[0]["window_flag"]
            fig["lost_age_ms_max"] = max(r["lost_age_ms_max"] for r in flagged)
        cells[key] = fig
    aa, aa_clients = None, []
    for key in sorted(set(runs) | set(own)):
        if key.endswith(core.AA_SUFFIX):
            orig = key[: -len(core.AA_SUFFIX)]
            control = dict(
                vv.aa_control(
                    sq.runs_used(par.get(key, []), core.run_figure, rule),
                    sq.runs_used(par.get(orig, []), core.run_figure, rule),
                    min_runs=sq.aa_min_runs(rule),
                    index=_table_index,
                ),
                cell=orig,
                copy=key,
            )
            if core.is_client_cell(key):
                aa_clients.append(control)
            else:
                aa = control
    # a control that was not run says so, never disappears (the queue may have picked it in place of the schedule's)
    for key, row in sorted(statics.items()):
        if not key.endswith(core.AA_SUFFIX) or not row.get("not_run_after"):
            continue
        orig = key[: -len(core.AA_SUFFIX)]
        if any(c and c["cell"] == orig for c in (aa, *aa_clients)):
            continue
        control = {"cell": orig, "copy": key, "n_a": 0, "n_b": 0, "verdict": "UNDECIDED", "reason": row["error"]}
        if core.is_client_cell(key):
            aa_clients.append(control)
        else:
            aa = control
    return {
        "cells": cells,
        "aa": aa,
        "aa_clients": aa_clients,
        "engine_versions": engine_versions(valid(rows, "parallel")),
    }


def _flag_note(c):
    out = f"; **{c['failed_transactions']} transactions failed**" if c.get("failed_transactions") else ""
    if c.get("window_flag"):
        out += f"; {c['window_flag']} (oldest lost {c['lost_age_ms_max']:.0f} ms)"
    return out


def aa_controls(v):
    """Every A/A control of the verdicts `v`: the one of the cells without a client count, and one per client count."""
    return [a for a in (v.get("aa"), *v.get("aa_clients", ())) if a]


def aa_summary(v):
    """The verdicts of the A/A controls in one line, for a CLI."""
    out = (f"{a.get('verdict', 'none')}" + (f" ratio {a['ratio']:.3f}" if "ratio" in a else "") for a in aa_controls(v))
    return ", ".join(out) or "none"


def table(v):
    """Markdown: the mixed-load figure of every cell (geometric mean of each metric over its first 3 or 5 valid runs), the outcome of a cell that has none, and the A/A verdict."""
    lines = [
        "| cell | outcome | runs (by outcome) | run index (mean, sd) | metrics (geometric mean) |",
        "|---|---|---|---|---|",
    ]
    for cid, c in v["cells"].items():
        mets = ", ".join(f"{m} {x['geomean']:.4g}" for m, x in c.items() if isinstance(x, dict) and "geomean" in x)
        ix = "n/a" if c["index_mean"] is None else f"{c['index_mean']:.4f}, {c['index_sd']:.4f}"
        runs = ", ".join(f"{k} {n}" for k, n in sorted((c.get("outcomes") or {}).items(), key=lambda kv: str(kv[0])))
        lines.append(
            f"| `{cid}` | {c.get('outcome', 'answered')}{' (short)' if c['short'] else ''}{_flag_note(c)} | {runs or '0'} | {ix} | {mets} |"
        )
    out = "\n".join(lines) + "\n"
    if any(tpcc.is_tpcc(cid.split("/")[-1].split("@")[0]) for cid in v["cells"]):
        out += f"\nThe `tpcc` cells: {tpcc.NOTE}.\n"
    for aa in aa_controls(v):
        out += (
            f"\nA/A control of the pass, `{aa['cell']}` against its copy: {aa['verdict']}"
            + (
                f", ratio {aa['ratio']:.3f}, 95 percent interval {aa['ci95'][0]:.3f} to {aa['ci95'][1]:.3f}, bound {aa['bound']:.1%}"
                if "ratio" in aa
                else f" ({aa.get('reason', '')})"
            )
            + "\n"
        )
    if not aa_controls(v):
        out += "\nA/A control of the pass: no copy run.\n"
    return out
