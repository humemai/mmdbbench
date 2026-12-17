"""A query that hit its budget is a timeout, not a latency (humemai/humem.ai#232). One definition for the exporter and its tests."""

import re


def timed_out_cell(rows, field):
    """The cell a query that hit its budget is printed as, or None when the query finished.

    A run the server killed at the query budget (`<q>_server_killed` on the row) did not complete: the time on the row is the budget plus
    the kill overhead, a lower bound on a latency nobody observed (a censored observation), and it is not a latency. Printed as a number
    it reads as an engine that took 300 s, and any ratio built on it is wrong. The cell is marked `timed_out` with its `budget_s` and has
    no median, min or max, so no consumer can rank it or divide by it. The renderer prints "timed out (300 s budget)".

    A cell is a timeout when at least half of its repetitions were killed: the median is then the budget's bound, not a latency. When fewer
    were killed, the median is a completed time (the killed repetition sits above it) and the cell keeps its number. A query the loop
    abandoned after a completed cold pass (`<q>_abandoned`) did finish and is not touched: its time is a real latency."""
    if not isinstance(field, str):
        return None
    if field == "cold_first_query_ms":
        # The first query of the session is whichever query the row names; the row says whether it was cut at its budget.
        killed = [r for r in rows if str(r.get("cold_first_query_censored") or "").strip().lower() == "true"]
        if not killed or len(killed) * 2 < len(rows):
            return None
        budgets = {
            float(
                r.get(f"{r.get('cold_first_query_name')}_server_limit_s")
                or r.get(f"{r.get('cold_first_query_name')}_budget_s")
                or 0
            )
            for r in killed
        }
        return _cell(field, budgets, rows)
    stem = re.sub(r"_(?:p50|p95|p99|mean|min)?_?ms$", "", field)
    if stem == field:
        return None
    killed = [r for r in rows if str(r.get(f"{stem}_server_killed") or "").strip()]
    if not killed or len(killed) * 2 < len(rows):
        return None
    budgets = {float(r.get(f"{stem}_server_limit_s") or r.get(f"{stem}_budget_s") or 0) for r in killed}
    return _cell(field, budgets, rows)


def _cell(field, budgets, rows):
    if len(budgets) != 1 or not next(iter(budgets)):
        raise SystemExit(
            f"REFUSING: {field} was killed at budgets {sorted(budgets)}; a timed-out cell needs exactly one budget"
        )
    return {"timed_out": True, "budget_s": next(iter(budgets)), "n": len(rows)}
