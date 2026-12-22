"""The acknowledgement log, and the invariants INV1 to INV8 of the kill and continue test (design 3.11) against the model.

The client appends the operation number to a side file with one unbuffered `os.write` on a descriptor opened `O_APPEND`, only after the engine returned success.
Nothing here is buffered by Python, and nothing is synced: a process kill leaves the operating system's file cache intact, which is the property the log needs. After a
restart the engine's state is read back as {id: version} and `diagnose` finds which prefix of the issued order it equals.
"""

import os

import lifecycle_data as data

TORN_WINDOW = 8  # a torn operation is looked for among the last operations issued
INV6_RECALL_FLOOR = 0.90  # decided 2026-12-07 (PREREG section 5): the tolerance "fixed beforehand" of INV6 (recall of the filtered top-10 against the exact answer over the present set)


class AckLog:
    """One life's side file. Lines: `<operation number>` after an acknowledged operation, `R <p>` after a restart that resumes at operation p."""

    def __init__(self, path):
        self.path = path
        self.fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)

    def ack(self, no):
        os.write(self.fd, b"%d\n" % no)

    def restart(self, resume):
        os.write(self.fd, b"R %d\n" % resume)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def read_acks(path):
    """The segments of the log: [(resume, [acked operation numbers])], the first with resume 0."""
    segs = [[0, []]]
    if os.path.exists(path):
        with open(path) as fh:
            for ln in fh:
                ln = ln.strip()
                if ln.startswith("R "):
                    segs.append([int(ln[2:]), []])
                elif ln:
                    segs[-1][1].append(int(ln))
    return [(r, a) for r, a in segs]


def acked_count(path):
    """The operations that count as acknowledged for the next kill: the larger of the prefix the last restart check found present (`resume`) and the highest
    acknowledgement written since (a loss is counted once: operations already found lost are not lost again by the next kill)."""
    resume, acks = read_acks(path)[-1]
    return max(resume, (max(acks) + 1) if acks else 0)


def contiguous(path):
    """True if every segment acknowledged its operations in order without a hole (single writer)."""
    return all(not acks or acks == list(range(acks[0], acks[0] + len(acks))) for _, acks in read_acks(path))


def diagnose(model, state, acked, issued):
    """Match an engine's state {id: version} to the prefixes of the issued order. `acked` is the number of operations acknowledged, `issued` the number sent (the
    operation in flight at the kill is `issued` minus `acked`). Returns {"prefix": p or None, ...}: for a prefix p, `lost_ops` = acked - p when p < acked and
    `unacked_present` = p - acked when p > acked; otherwise the kind of break (`torn` at an operation, or `gap`) and what differs."""
    issued = min(issued, len(model.ops))
    dig = model.digest_of(state)
    ks = sorted(k for k in model.by_digest.get(dig, []) if k <= issued)
    ks = [k for k in ks if model.after(k) == state]
    out = {"prefix": None, "acked": acked, "issued": issued, "state_rows": len(state)}
    if ks:
        if acked in ks:
            p = acked
        elif any(k > acked for k in ks):
            p = min(k for k in ks if k > acked)
        else:
            p = max(ks)
        out.update(
            {
                "prefix": p,
                "lost_ops": max(0, acked - p),
                "lost_writes": max(0, model.writes_after[acked] - model.writes_after[p]),
                "unacked_present": max(0, p - acked),
                "equal_prefixes": len(ks),
            }
        )
        return out
    for j in range(issued - 1, max(-1, acked - TORN_WINDOW - 1), -1):
        eff = model.effect(j)
        if len(eff) < 2:
            continue
        base = model.after(j)
        diff = {i for i in (set(state) | set(base)) if state.get(i) != base.get(i)}
        full = {i for i, v in eff.items() if base.get(i) != v}
        if diff and diff <= set(eff) and diff != full:
            out.update({"torn_op": j, "torn_part": len(diff), "torn_of": len(full)})
            break
    want = model.after(acked)
    out["missing"] = sum(1 for i in want if i not in state)
    out["extra"] = sum(1 for i in state if i not in want)
    out["stale"] = sum(1 for i, v in want.items() if i in state and state[i] != v)
    out["lost_rows"] = out["missing"] + out["stale"]
    out["lost_ops"] = None
    return out


WINDOW_SLACK_MS = 100.0  # the engine's flush clock starts at its commit and the harness's at the acknowledgement it reads afterwards: a lost operation may be this much older than the window


# INV5 as registered: a row of a deleted id that is present counts, whatever the age of its delete
INV5_RULE_ORIGINAL = "original"
INV5_RULE_WINDOW = "2026-12-12"  # amendment of 2026-12-12 (#660): a delete acknowledged inside the class window is a lost write (INV2), not a returned row
INV5_RULES = (INV5_RULE_ORIGINAL, INV5_RULE_WINDOW)
# INV2 as registered: a clean prefix whose oldest lost operation is older than a time window plus the slack fails
INV2_RULE_ORIGINAL = "original"
INV2_RULE_AGE = "2026-12-22"  # amendment of 2026-12-22 (#915): such a loss is reported (age and flag), not failed: a flush interval is how often a flush starts, not a maximum age
INV2_RULES = (INV2_RULE_ORIGINAL, INV2_RULE_AGE)
INV2_AGE_LIMIT = 10  # times the window: an older loss still fails, a slow flush does not explain it
OLDER_THAN_WINDOW = "older than its documented window"  # the flag on a row, a verdict, and a printed table


def deletes_in_window(model, ids, acked, klass, window, ack_ages_ms):
    """The ids of `ids` whose last removal is an acknowledged operation (index below `acked`) that lies inside the class window: only a `bounded` class has one. A time window
    is read from the acknowledgement ages (age at most the window plus `WINDOW_SLACK_MS`, as INV2 does), a count window from the operation's distance to `acked`. A window
    that is a size, has no time bound, is not verified, or a delete without a recorded age is not inside it, so the id stays an INV5 candidate."""
    kind, value = window or ("unverified", None)
    if klass != "bounded" or kind not in ("time", "count") or not ids:
        return []
    want, last = set(ids), {}
    for j in range(min(acked, len(model.ops))):
        for i, v in model.effect(j).items():
            if i in want and v is None:
                last[i] = j
    out = []
    for i, j in last.items():
        if kind == "time":
            age = (ack_ages_ms or {}).get(j)
            inside = age is not None and age <= value + WINDOW_SLACK_MS
        else:
            inside = acked - j <= value
        if inside:
            out.append(i)
    return sorted(out)


def judge_inv2(klass, lost, lost_ops, prefix, window=None, ages_ms=None, rule=INV2_RULE_ORIGINAL):
    """INV2 per class (design 3.11). At `strict` the lost count must be 0. At `bounded` the lost operations must be the last ones before the kill (a state that is not a prefix of
    the issued order has lost something from before the window) and must fit the engine's disclosed window where the harness can check it: a time (every lost operation was
    acknowledged within the window before the kill, plus `WINDOW_SLACK_MS`) or a count of transactions; a window that is a size, has no time bound or is not verified cannot be
    checked, so the count is printed and `window_fits` is None. Returns the INV2 entry; `window_fits` is True, False or None.
    Under `INV2_RULE_AGE` a state that is a prefix and does not fit a TIME window is not a failure: `window_fits` stays False, the status is `result` and `older_than_window`
    is True, up to `INV2_AGE_LIMIT` times the window; an older loss fails. A count window is a number of transactions that a slow host does not stretch, so it is judged as before."""
    if rule not in INV2_RULES:
        raise ValueError(f"INV2 has no rule {rule!r}")
    out = {"class": klass, "lost_writes": lost, "lost_suffix_ops": lost_ops if prefix is not None else None}
    if klass == "strict":
        out["status"] = "pass" if not lost else "fail"
        out["lost_age_ms_max"] = max(ages_ms) if ages_ms else None
        return out
    if klass != "bounded":
        raise ValueError(f"INV2 has no rule for the class {klass!r}")
    kind, value = window or ("unverified", None)
    fits = None
    if lost:
        if prefix is None:
            fits = False
        elif kind == "time" and ages_ms:
            fits = max(ages_ms) <= value + WINDOW_SLACK_MS
        elif kind == "count" and lost_ops is not None:
            fits = lost_ops <= value
        elif kind == "none":
            fits = False  # an engine that syncs at every commit has no window: any lost acknowledged operation is a failure
    out.update(
        {
            "window": [kind, value],
            "window_fits": fits,
            "lost_age_ms_max": max(ages_ms) if ages_ms else None,
            "status": "fail" if fits is False else "pass",
        }
    )
    if (
        rule == INV2_RULE_AGE
        and fits is False
        and kind == "time"
        and prefix is not None
        and max(ages_ms) <= INV2_AGE_LIMIT * value
    ):
        out.update({"status": "result", "older_than_window": True})
    return out


def check_invariants(
    model,
    state,
    content_bad,
    ledger,
    acked,
    issued,
    klass,
    opened,
    native=None,
    vector=None,
    window=None,
    ack_ages_ms=None,
    no_txn=False,
    inv5_rule=INV5_RULE_ORIGINAL,
    inv2_rule=INV2_RULE_ORIGINAL,
):
    """The invariants INV1 to INV8 for one restart. Every entry is {"status": "pass"|"fail"|"result"|"does not apply"|"no check", ...}.

    state: {id: version} read back; content_bad: ids whose stored parts disagree with their own version (INV4); ledger: (a, b);
    inv5_rule: `INV5_RULE_ORIGINAL` (the registered rule, for the rows recorded so far) or `INV5_RULE_WINDOW` (amendment of 2026-12-12, for the next run);
    inv2_rule: `INV2_RULE_ORIGINAL` (the registered rule) or `INV2_RULE_AGE` (amendment of 2026-12-22, for the next run);
    no_txn: the engine has no multi-statement transaction (design 3.11, #336 option A): a tear is counted and INV4 is a `result`, never a failure;
    opened: {"ok": bool, "s": seconds, "manual": bool}; native: {"status": "ok"|"fail"|"no check", "form": text} (INV7); vector: None, or the dict of `check_vector` (INV6)."""
    d = diagnose(model, state, acked, issued)
    p = d["prefix"]
    r = {}
    r["INV1"] = {
        "status": "pass" if opened["ok"] and not opened.get("manual") else "fail",
        "open_s": opened.get("s"),
        "note": "" if opened["ok"] else "needs manual step: " + str(opened.get("error", ""))[:200],
    }
    lost_ops = d.get("lost_ops")
    lost = d["lost_writes"] if p is not None else d["lost_rows"]
    ages = [ack_ages_ms[j] for j in range(p, acked) if j in ack_ages_ms] if (p is not None and ack_ages_ms) else None
    r["INV2"] = judge_inv2(klass, lost, lost_ops, p, window, ages, inv2_rule)
    r["INV3"] = {
        "status": "pass" if p is not None else "fail",
        "prefix": p,
        "note": ""
        if p is not None
        else (
            "torn at operation %d" % d["torn_op"]
            if "torn_op" in d
            else f"not a prefix: {d['missing']} missing, {d['extra']} extra, {d['stale']} stale"
        ),
    }
    a, b = ledger
    ledger_ok = a + b == data.LEDGER_TOTAL and (p is None or a == model.ledger_a(p))
    torn = len(content_bad) + (1 if "torn_op" in d else 0) + (0 if ledger_ok else 1)
    r["INV4"] = {
        "status": "pass" if torn == 0 else "fail",
        "torn": torn,
        "bad_rows": len(content_bad),
        "ledger_ok": ledger_ok,
    }
    if no_txn:
        r["INV4"].update({"status": "result", "note": "no multi-statement transaction"})
    if p is not None:
        back = []
    else:
        hi = model.inserted_hi(d["issued"])
        gone, ref_a, ref_i = {i for i in state if i < hi}, model.after(acked), None
        ref_i = set(model.after(d["issued"]))
        back = sorted(i for i in gone if i not in ref_a and i not in ref_i)
    if inv5_rule not in INV5_RULES:
        raise ValueError(f"INV5 has no rule {inv5_rule!r}")
    lost_deletes = (
        deletes_in_window(model, back, acked, klass, window, ack_ages_ms) if inv5_rule == INV5_RULE_WINDOW else []
    )
    back = [i for i in back if i not in set(lost_deletes)]
    r["INV5"] = {"status": "pass" if not back else "fail", "returned": len(back), "ids": back[:5]}
    if inv5_rule == INV5_RULE_WINDOW:
        r["INV5"]["rule"] = inv5_rule
        r["INV2"]["lost_deletes_in_window"] = len(lost_deletes)
        # the published loss sums read `lost_writes`; only a `bounded` class has a window, where INV2 already fails on a state that is not a prefix
        r["INV2"]["lost_writes"] += len(lost_deletes)
        r["INV2"]["lost_delete_ids"] = lost_deletes[:5]
        if lost_deletes and r["INV2"].get("window_fits") is None:
            r["INV2"]["window_fits"] = (
                True  # a delete is excused only when it lies inside a time or count window the harness checked, so INV2 can say it fits
            )
    if vector is None:
        r["INV6"] = {"status": "does not apply", "note": "no vector model"}
    else:
        r["INV6"] = {"status": "pass" if vector["ok"] else "fail", **vector}
    r["INV7"] = (
        {"status": "no check", "note": "the engine has no native integrity check and no scan was run"}
        if native is None
        else {
            "status": {"ok": "pass", "fail": "fail"}.get(native["status"], native["status"]),
            "form": native.get("form"),
            "detail": native.get("detail"),
        }
    )
    r["INV8"] = {"status": "result", "unacked_present": d.get("unacked_present") if p is not None else None}
    return {"invariants": r, "diagnosis": d}


def failures(inv):
    """The invariants that failed (a `result` is never a failure)."""
    return sorted(k for k, v in inv["invariants"].items() if v["status"] == "fail")


def check_vector(search, live, qs, filters, exact, k=10, floor=INV6_RECALL_FLOOR, deleted=()):
    """INV6 and the recall probe. `search(q, k, court_type)` returns ids; `live` the set of ids present; `exact(qi)` the exact top-k ids over the present set.
    A search that returns an id outside `live` is `wrong`; a deleted id that returns is counted separately (design 3.11: `wrong`)."""
    dead, bad_ids, hits, total = 0, 0, 0, 0
    deleted = set(deleted)
    for qi, (q, f) in enumerate(zip(qs, filters)):
        got = list(search(q, k, f))
        bad_ids += sum(1 for i in got if i not in live)
        dead += sum(1 for i in got if i in deleted)
        want = set(exact(qi))
        hits += len(want & set(got))
        total += len(want)
    rec = hits / total if total else None
    return {
        "ok": bad_ids == 0 and (rec is None or rec >= floor),
        "recall_at_10": rec,
        "not_live_returned": bad_ids,
        "deleted_returned": dead,
        "floor": floor,
    }
