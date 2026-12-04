"""The acknowledgement log, and the invariants L1 to L8 of the kill and continue test (design 3.10) against the model.

The client appends the operation number to a side file with one unbuffered `os.write` on a descriptor opened `O_APPEND`, only after the engine returned success.
Nothing here is buffered by Python, and nothing is synced: a process kill leaves the operating system's file cache intact, which is the property the log needs. After a
restart the engine's state is read back as {id: version} and `diagnose` finds which prefix of the issued order it equals.
"""
import os

import ll_data as data

TORN_WINDOW = 8          # a torn operation is looked for among the last operations issued
L6_RECALL_FLOOR = 0.90   # PLACEHOLDER: the tolerance "fixed beforehand" of L6 (recall of the filtered top-10 against the exact answer over the present set)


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
        out.update({"prefix": p, "lost_ops": max(0, acked - p), "lost_writes": max(0, model.writes_after[acked] - model.writes_after[p]),
                    "unacked_present": max(0, p - acked), "equal_prefixes": len(ks)})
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


def check_invariants(model, state, content_bad, ledger, acked, issued, klass, opened, native=None, vector=None):
    """The invariants L1 to L8 for one restart. Every entry is {"status": "pass"|"fail"|"result"|"does not apply"|"no check", ...}.

    state: {id: version} read back; content_bad: ids whose stored parts disagree with their own version (L4); ledger: (a, b);
    opened: {"ok": bool, "s": seconds, "manual": bool}; native: {"status": "ok"|"fail"|"no check", "form": text} (L7); vector: None, or the dict of `check_vector` (L6)."""
    d = diagnose(model, state, acked, issued)
    p = d["prefix"]
    r = {}
    r["L1"] = {"status": "pass" if opened["ok"] and not opened.get("manual") else "fail", "open_s": opened.get("s"),
               "note": "" if opened["ok"] else "needs manual step: " + str(opened.get("error", ""))[:200]}
    lost_ops = d.get("lost_ops")
    lost = d["lost_writes"] if p is not None else d["lost_rows"]
    strict = klass == "strict"
    r["L2"] = {"status": ("pass" if not lost else "fail") if strict else "result", "lost_writes": lost, "lost_suffix_ops": lost_ops if p is not None else None,
               "class": klass}
    r["L3"] = {"status": "pass" if p is not None else "fail", "prefix": p, "note": "" if p is not None else
               ("torn at operation %d" % d["torn_op"] if "torn_op" in d else f"not a prefix: {d['missing']} missing, {d['extra']} extra, {d['stale']} stale")}
    a, b = ledger
    ledger_ok = a + b == data.LEDGER_TOTAL and (p is None or a == model.ledger_a(p))
    torn = len(content_bad) + (1 if "torn_op" in d else 0) + (0 if ledger_ok else 1)
    r["L4"] = {"status": "pass" if torn == 0 else "fail", "torn": torn, "bad_rows": len(content_bad), "ledger_ok": ledger_ok}
    if p is not None:
        back = []
    else:
        hi = model.inserted_hi(d["issued"])
        gone, ref_a, ref_i = {i for i in state if i < hi}, model.after(acked), None
        ref_i = set(model.after(d["issued"]))
        back = sorted(i for i in gone if i not in ref_a and i not in ref_i)
    r["L5"] = {"status": "pass" if not back else "fail", "returned": len(back), "ids": back[:5]}
    if vector is None:
        r["L6"] = {"status": "does not apply", "note": "no vector model"}
    else:
        r["L6"] = {"status": "pass" if vector["ok"] else "fail", **vector}
    r["L7"] = ({"status": "no check", "note": "the engine has no native integrity check and no scan was run"} if native is None else
               {"status": {"ok": "pass", "fail": "fail"}.get(native["status"], native["status"]), "form": native.get("form"), "detail": native.get("detail")})
    r["L8"] = {"status": "result", "unacked_present": d.get("unacked_present") if p is not None else None}
    return {"invariants": r, "diagnosis": d}


def failures(inv):
    """The invariants that failed (a `result` is never a failure; relaxed L2 is a result)."""
    return sorted(k for k, v in inv["invariants"].items() if v["status"] == "fail")


def check_vector(search, live, qs, filters, exact, k=10, floor=L6_RECALL_FLOOR, deleted=()):
    """L6 and the recall probe. `search(q, k, court_type)` returns ids; `live` the set of ids present; `exact(qi)` the exact top-k ids over the present set.
    A search that returns an id outside `live` is `wrong`; a deleted id that returns is counted separately (design 3.10: `wrong`)."""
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
    return {"ok": bad_ids == 0 and (rec is None or rec >= floor), "recall_at_10": rec, "not_live_returned": bad_ids, "deleted_returned": dead, "floor": floor}
