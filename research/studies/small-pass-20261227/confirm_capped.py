"""The bookkeeping of the label `confirm-capped` (humemai/mmdbbench#794): find every load and query check that passed its limit, keep its first outcome, say which
command runs next, and write the two outcomes side by side. It runs no database: run_ab.sh runs the commands, through the paths of the data labels.

usage: confirm_capped.py list <work_root>          read only: what would be repeated
       confirm_capped.py fast-cores                the cpus of the fast cores, or exit 4 when the claim does not hold all of them
       confirm_capped.py plan <work_root> <out>    add what is found to <out>/state.json and copy its files to <out>/before/<lane>/
       confirm_capped.py next <out>                one action, or nothing: `load <lane> <name>`, `followup <lane> <unit>`, `check <lane> <step> <name>`
       confirm_capped.py done <out> <exit code>    record what the last action left
       confirm_capped.py report <out>              confirmed.json and the table; exit 1 when a repeat did not end with an outcome
"""

import glob
import json
import os
import shutil
import sys
import time

LANES = ("table", "document", "kv", "lifecycle", "ts", "text", "graph", "graph_lsqb", "graph_snb", "graph_snb_bi", "cross_model")
OVER = "over cap"


def read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write(path, obj):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".tmp", path)


def work_of(root, lane):
    return os.path.join(root, lane, "work")


def unit_of(name):
    """The engine a follow-up runs for: in the text lane `<engine>.<config>.<dataset>`, with and without its `.vec` store."""
    return name.removesuffix(".vec")


def over_forms(entry):
    return [t.get("form") for t in entry.get("tried", []) if t.get("status") == OVER]


def outcome_of(entry):
    out = entry.get("outcome", "?")
    capped = ", ".join(map(str, over_forms(entry)))
    if out == OVER:
        return f"{out} (form {capped})" if capped else out
    if entry.get("form"):
        out += f" (form {entry['form']})"
    if capped:
        out += f", form {capped} over cap"
    return out


def item(lane, kind, name, key, source, first):
    return {
        "id": f"{lane}/{kind}/{name}/{key}",
        "lane": lane,
        "kind": kind,
        "name": name,
        "unit": unit_of(name),
        "key": key,
        "source": source,
        "first": first,
        "second": None,
        "seconds": None,
        "started": None,
        "removed": False,
    }


def followers(lane, forms, key):
    """The cross-model operations that never ran because `key`, whose search effort they take, was stopped (CM07 takes CM01's)."""
    if lane != "cross_model":
        return []
    return [
        k
        for k, e in forms.items()
        if (e.get("effort") or {}).get("from") == key and (e.get("effort") or {}).get("mode") == "error"
    ]


def find(root):
    """(items, lines about records with another outcome)."""
    items, other = [], []
    for lane in LANES:
        work = work_of(root, lane)
        for path in sorted(glob.glob(os.path.join(work, "load_over_cap_*.json"))):
            rec = read(path)
            if rec.get("outcome", OVER) == OVER:
                items.append(item(lane, "load", rec["name"], "load", path, OVER))
            else:
                other.append(f"{lane} {rec['name']} load: {rec['outcome']}")
        for path in sorted(glob.glob(os.path.join(work, "forms_*.json"))):
            name = os.path.basename(path)[len("forms_") : -len(".json")]
            forms = read(path)
            for key, entry in forms.items():
                if entry.get("outcome") == OVER or over_forms(entry):
                    items.append(item(lane, "query", name, key, path, outcome_of(entry)))
                    for k in followers(lane, forms, key):
                        items.append(item(lane, "query", name, k, path, f"not run: it takes the effort of {key}"))
        for path in sorted(glob.glob(os.path.join(work, "check_over_cap_*.json"))):
            rec = read(path)
            if rec.get("outcome", OVER) == OVER:
                items.append(item(lane, "check", rec["name"], rec["step"], path, OVER))
            else:
                other.append(f"{lane} {rec['name']} {rec['step']}: {rec['outcome']}")
    return items, other


def label(it):
    if it["kind"] == "load":
        return "load vectors" if it["name"].endswith(".vec") else "load"
    return it["key"]


def show(items, other):
    print(f"passed its limit: {len(items)}")
    for it in items:
        print(f"  {it['lane']}  {it['unit']}  {label(it)}  {it['first']}")
    for line in other:
        print(f"  not repeated: {line}")


def fast_cores(sysfs="/sys/devices"):
    def cpus(text):
        out = []
        for part in filter(None, text.strip().split(",")):
            lo, _, hi = part.partition("-")
            out += range(int(lo), int(hi or lo) + 1)
        return sorted(set(out))

    def listed(path):
        try:
            with open(path, encoding="ascii") as f:
                return cpus(f.read())
        except FileNotFoundError:
            return None

    fast = listed(f"{sysfs}/cpu_core/cpus") or listed(f"{sysfs}/system/cpu/online")
    cores = {tuple(listed(f"{sysfs}/system/cpu/cpu{c}/topology/thread_siblings_list")) for c in fast}
    held = cpus(os.environ.get("HUMEM_HOST_CPUS", ""))
    claimed = os.environ.get("HUMEM_HOST_CPU", "")
    text = ",".join(map(str, fast))
    if not set(fast) <= set(held) or not (claimed == "all" or (claimed and float(claimed) >= len(cores))):
        print(
            f"refused: the claim does not hold all fast cores (cpus {text}, {len(cores)} physical): "
            f"HUMEM_HOST_CPUS='{os.environ.get('HUMEM_HOST_CPUS', '')}' HUMEM_HOST_CPU='{claimed}'",
            file=sys.stderr,
        )
        return 4
    print(text)
    return 0


def state_path(out):
    return os.path.join(out, "state.json")


def keep(out, lane, path):
    """Copy a file as the first run left it, once."""
    dst = os.path.join(out, "before", lane, os.path.basename(path))
    if not os.path.exists(dst) and os.path.exists(path):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(path, dst + ".tmp")
        os.replace(dst + ".tmp", dst)


def plan(root, out):
    state = read(state_path(out)) or {"root": root, "items": [], "ran": [], "current": None}
    state["current"], state["failed"] = None, []
    found, _ = find(root)
    known = {it["id"] for it in state["items"]}
    for it in found:
        # what a repeat of this label produced ran with the fast cores to itself already
        if it["id"] in known or [it["lane"], it["unit"]] in state["ran"]:
            continue
        keep(out, it["lane"], it["source"])
        keep(out, it["lane"], os.path.join(work_of(root, it["lane"]), f"qualified_on_{it['name']}.json"))
        state["items"].append(it)
    write(state_path(out), state)
    return 0


def store_of(root, lane, name):
    work = work_of(root, lane)
    if lane != "text":
        return os.path.join(work, "store", name)
    backend, config, dataset, *vec = name.split(".")
    return os.path.join(work, "store", dataset, f"{backend}.{config}" + (".vec" if vec else ""))


def newer(path, since):
    return os.path.exists(path) and os.path.getmtime(path) >= since


def load_outcome(root, it, rc):
    """What the repeat of a load left, or None when it did not end."""
    rec_path = os.path.join(work_of(root, it["lane"]), f"load_over_cap_{it['name']}.json")
    done = os.path.join(store_of(root, it["lane"], it["name"]), "load.json")
    since = it["started"] - 1  # file times are coarser than time.time()
    if newer(rec_path, since):
        return read(rec_path).get("outcome", OVER), None
    if newer(done, since):
        info = read(done)
        bad = info.get("digest_ok") is False or info.get("counts_equal_manifest") is False
        return ("error (the loaded state differs)" if bad else "loaded"), info.get("build_s")
    if rc is None:
        return None
    return f"error (exit {rc}, no store and no record)", None


def end(it, second, seconds=None):
    it["second"], it["seconds"] = second, seconds
    if it["kind"] == "load" and ".tpcc_" in it["name"]:  # a TPC-C store has no check before the timed cells: nothing follows its load
        it["followed"] = True
    print(f"{it['lane']} {it['unit']} {label(it)}: first {it['first']}, second {second}", file=sys.stderr)


def forms_path(root, lane, unit):
    return os.path.join(work_of(root, lane), f"forms_{unit}.json")


def settle_queries(root, items):
    """A query whose entry was removed and is back has ended."""
    for it in items:
        if it["kind"] == "query" and it["second"] is None and it["removed"]:
            entry = read(forms_path(root, it["lane"], it["unit"]), {}).get(it["key"])
            if entry is not None:
                end(it, outcome_of(entry))


def remove_entries(out, root, lane, unit, items):
    """Take the entries to repeat out of the forms file, in one step. An interruption before `removed` is on file finds the first entries still there, or gone."""
    path = forms_path(root, lane, unit)
    todo = [it for it in items if it["kind"] == "query" and it["second"] is None and not it["removed"]]
    loaded_vec = any(it["name"].endswith(".vec") and it["second"] == "loaded" for it in items)
    forms = read(path)
    if forms is not None:
        keys = [it["key"] for it in todo if it["key"] in forms]
        # the check of a text engine without its hybrid store wrote T08 as `not run`
        if loaded_vec and (forms.get("T08") or {}).get("outcome") == "not run":
            keys.append("T08")
        if keys:
            keep(out, lane, path)
            write(path, {k: v for k, v in forms.items() if k not in keys})
        # the graph lane's forms of a query in progress: an old one would skip the form that is to be repeated
        partial = os.path.join(work_of(root, lane), f"qualify_partial_{unit}.json")
        old = read(partial)
        if old and any(k in old for k in keys):
            keep(out, lane, partial)
            write(partial, {k: v for k, v in old.items() if k not in keys})
    for it in todo:
        it["removed"] = True


def next_action(out):
    state = read(state_path(out))
    root, items = state["root"], state["items"]

    def emit(current, *words, lane, unit):
        state["current"] = current
        if [lane, unit] not in state["ran"]:
            state["ran"].append([lane, unit])
        write(state_path(out), state)
        print(*words)
        return 0

    for it in items:
        if it["kind"] == "load" and it["second"] is None and it["id"] not in state["failed"]:
            if it["lane"] == "lifecycle":
                end(it, "error (no repeat path: the kit runs no load of this lane)")
                continue
            if it["started"]:
                left = load_outcome(root, it, None)
                if left:
                    end(it, *left)
                    continue
            it["started"] = time.time()
            return emit({"id": it["id"]}, "load", it["lane"], it["name"], lane=it["lane"], unit=it["unit"])
    settle_queries(root, items)
    units = list(dict.fromkeys((it["lane"], it["unit"]) for it in items))
    for lane, unit in units:
        mine = [it for it in items if (it["lane"], it["unit"]) == (lane, unit)]
        queries = [it for it in mine if it["kind"] == "query" and it["second"] is None]
        loaded = [it for it in mine if it["kind"] == "load" and it["second"] == "loaded" and not it.get("followed")]
        if (queries or loaded) and f"{lane}/{unit}" not in state["failed"]:
            remove_entries(out, root, lane, unit, mine)
            return emit({"lane": lane, "unit": unit}, "followup", lane, unit, lane=lane, unit=unit)
    for it in items:
        if it["kind"] == "check" and it["second"] is None:
            if it["started"] and newer(it["source"], it["started"] - 1):
                end(it, read(it["source"]).get("outcome", OVER))
                continue
            it["started"] = time.time()
            return emit({"id": it["id"]}, "check", it["lane"], it["key"], it["name"], lane=it["lane"], unit=it["unit"])
    state["current"] = None
    write(state_path(out), state)
    return 0


def covered(lane, unit, loaded):
    """The check steps that the follow-up of an engine ran, as the data label did. `loaded`: its load was repeated."""
    if lane == "document":
        return {"capabilities"}
    if lane == "text":
        return {"capabilities", "durability"}
    if lane == "kv" and loaded:
        return {"integrity"}  # the lane's `load` phase ran it
    return set()


def done(out, rc):
    state = read(state_path(out))
    root, items, cur = state["root"], state["items"], state["current"]
    if "id" in cur:
        it = next(i for i in items if i["id"] == cur["id"])
        if it["kind"] == "load":
            second, seconds = load_outcome(root, it, rc)
            if second == "loaded" and rc != 0:  # the key-value lane's `load` phase runs `integrity` after it
                second = f"error (loaded, then the load phase ended with exit {rc})"
            end(it, second, seconds)
        elif os.path.exists(it["source"]) and newer(it["source"], it["started"] - 1):
            end(it, read(it["source"]).get("outcome", OVER))
        else:
            end(it, "finished" if rc == 0 else f"error (exit {rc})")
    else:
        lane, unit = cur["lane"], cur["unit"]
        mine = [it for it in items if (it["lane"], it["unit"]) == (lane, unit)]
        settle_queries(root, mine)
        if rc == 0:
            loaded = any(it["kind"] == "load" and it["second"] == "loaded" for it in mine)
            for it in mine:
                if it["kind"] == "load":
                    it["followed"] = True
                elif it["second"] is None and it["kind"] == "query":
                    end(it, "error (the check wrote no entry)")
                elif it["second"] is None and it["kind"] == "check" and it["key"] in covered(lane, unit, loaded):
                    end(it, read(it["source"]).get("outcome", OVER) if os.path.exists(it["source"]) else "finished")
        else:
            state["failed"].append(f"{lane}/{unit}")  # not again in this start; the next start goes on
            print(f"{lane} {unit}: the follow-up ended with exit {rc}", file=sys.stderr)
    state["current"] = None
    write(state_path(out), state)
    return 0


def report(out):
    state = read(state_path(out))
    rows = [
        {
            "lane": it["lane"],
            "engine": it["unit"],
            "item": label(it),
            "first": it["first"],
            "second": it["second"] or "not ended",
            "load_seconds": it["seconds"],
        }
        for it in state["items"]
    ]
    write(os.path.join(out, "confirmed.json"), rows)
    lines = ["| lane | engine | item | first outcome | second outcome | load seconds |", "|---|---|---|---|---|---|"]
    for r in rows:
        s = "" if r["load_seconds"] is None else f"{r['load_seconds']:.1f}"
        lines.append(f"| {r['lane']} | {r['engine']} | {r['item']} | {r['first']} | {r['second']} | {s} |")
    with open(os.path.join(out, "confirmed.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    bad = [r for r in rows if r["second"] == "not ended" or r["second"].startswith("error (")]
    bad += state.get("failed", [])
    return 1 if bad else 0


def main(argv):
    cmd, args = argv[0], argv[1:]
    if cmd == "list":
        show(*find(args[0]))
        return 0
    if cmd == "fast-cores":
        return fast_cores()
    if cmd == "plan":
        return plan(*args)
    if cmd == "next":
        return next_action(args[0])
    if cmd == "done":
        return done(args[0], int(args[1]))
    if cmd == "report":
        return report(args[0])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
