"""What a lane's `smoke` command checks before it may return 0 (humemai/mmdbbench: a smoke that printed a table of failures still passed).

One function for every lane: `problems(rows, expected, cell_id, stubs, errors)` returns the list of faults of a smoke run, and `finish` prints them and gives the
exit code. A fault is an expected cell with no row, an outcome that is an infrastructure failure (`cache drop failed`, `error`, `did not finish`, `not run`
on an engine that is not a declared stub, and any name not listed below), or an exception of the load or qualify step (`errors`).

Not faults: `answered`, `rewrite`, `reached` and `pass` (it worked), `cannot express` and `class unreachable` (the engine's declared gap), `wrong`,
`not reached` and `over cap` (a measured finding about the engine, not about the run), and `not run` for a backend named in `stubs`.
"""

OK_OUTCOMES = frozenset(
    {
        "answered",
        "rewrite",
        "reached",
        "pass",
        "cannot express",
        "class unreachable",
        "wrong",
        "not reached",
        "over cap",
    }
)


def _key(cell_id, row):
    try:
        return cell_id(row)
    except (KeyError, TypeError):
        return None


def servers_not_measured(rows):
    """The faults of the meter: an engine that runs in a container (its class, or on rows without one its image) and shows no CPU time of its server in any row. The memory and CPU on those rows are those of our
    client alone, and nothing else on them says so (four vector engines, until 2026-12-26)."""
    seen = {}
    faults = []
    for r in rows:
        if r.get("cpu_source") == "shared_cgroup":
            if r.get("cpu_meter_error") == "unfinished shared CPU window" and r.get("outcome") in (
                "wrong",
                "cannot express",
                "class unreachable",
                "over cap",
                "not reached",
            ):
                continue
            if (
                r.get("cpu_meter_error")
                or r.get("cpu_window_s") is None
                or r.get("cpu_window_wall_s") is None
                or "cpu_window_client_s" in r
                or "cpu_window_server_s" in r
            ):
                faults.append(f"{r.get('backend')}: invalid shared CPU measurement")
            continue
        cls = r.get("engine_class")  # the class decides: an embedded class can inherit the image of the served one
        served = cls in ("served", "composed") if cls else r.get("image") or r.get("container_image")
        if (
            served and r.get("cpu_window_client_s") is not None
        ):  # a timed part with CPU figures; no server figure beside it means that the server could not be read
            seen.setdefault(r.get("backend"), []).append(r.get("cpu_window_server_s") or 0)
    return faults + [
        f"{b}: no CPU time of its server in any of {len(v)} rows, so its container was not on the meter"
        for b, v in sorted(seen.items())
        if not any(x > 0 for x in v)
    ]


def problems(rows, expected, cell_id, stubs=(), errors=(), ok_outcomes=OK_OUTCOMES):
    """The faults of one smoke run. `rows` are the rows file, `expected` the cells the run had to cover (dicts `cell_id` can name), `stubs` the backends
    whose `not run` is declared, `errors` the lines of exceptions the run printed (load, qualify)."""
    by_cell = {}
    for r in rows:
        k = _key(cell_id, r)
        if k is not None:
            by_cell.setdefault(k, []).append(r)
    out = [*errors, *servers_not_measured(rows)]
    for c in expected:
        k = cell_id(c)
        got = by_cell.get(k)
        if not got:
            out.append(f"{k}: no row")
            continue
        for r in got:
            o = r.get("outcome", "?")
            if o in ok_outcomes or (o == "not run" and c.get("backend") in stubs):
                continue
            why = str(r.get("error") or r.get("invalid_reason") or "")[:160]
            out.append(f"{k}: {o}" + (f" ({why})" if why else ""))
    return out


def finish(found, out=print):
    """Print the faults and return the exit code of the smoke: 0 when there are none."""
    if not found:
        return 0
    out(f"\nSMOKE FAILED: {len(found)} problem(s), the outcomes above are not a pass:")
    for x in found[:40]:
        out("  " + x)
    if len(found) > 40:
        out(f"  ... and {len(found) - 40} more")
    return 1


def declared_not_run(registry, names):
    """The backends whose `not run` is declared: stubs, engines the host cannot run (`unavailable_reason`), and names the lane has no class for."""
    out = set()
    for b in names:
        c = registry.get(b)
        if (
            c is None
            or isinstance(c, str)
            or getattr(c, "STUB", False)
            or (hasattr(c, "unavailable_reason") and c.unavailable_reason())
        ):
            out.add(b)
    return out


def note(errors, msg, out=print):
    """Print an exception line of a smoke step and keep it for `problems`."""
    out(msg)
    errors.append(msg)
    return msg


def step(errors, who, what, rc, out=print):
    """A step that reports failure by its return value (`cmd_load`, `cmd_qualify`, ...) and does not raise: a non-zero return is a problem of the smoke."""
    if rc:
        note(errors, f"{who}: {what} returned {rc}", out)
    return rc
