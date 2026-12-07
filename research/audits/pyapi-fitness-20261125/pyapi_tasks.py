"""Python API fitness study: the tasks. 30 memory tasks in the 6 families of phase 5 (28 copied from phase 5, 2 new) and 4 setup tasks.

The memory tasks are written against the recording reference store of phase 5 (pyapi_p5store.Ref), so a task IS its gold: the final state
(all 8 tables), the answers, computed from the seed. A task that phase 5 split into sessions becomes one script that does the steps in
order. A setup task has its own initial store, its own gold (a few tables, or a probe) and, for S1, runs twice.
No model call, no engine, no network here.
"""
import json
import re

import pyapi_p5store as S
import pyapi_p5tasks as T5

FAMILIES = T5.FAMILIES + ["setup"]
SETUP_IDS = ["S1", "S2", "S3", "S4"]
# initial store of a task: "seeded" (the seed content), "none" (nothing at the path), "empty" (a store with no types or tables),
# "schema" (the arm's schema, no rows)


def t_R6(R):
    R.session('Make sure that each of these topics exists: "travel", "cooking", "pets". Add only the ones that are missing, in this order, '
              'and never create a topic twice.')
    have = {r["name"] for r in R.T["Topic"].values()}
    for n in ("travel", "cooking", "pets"):
        if n not in have:
            R.add("Topic", name=n)


def t_Q6(R):
    ms = [i for i in R.mems() if R.mem(i)["created"].startswith("2026-03") and R.mem(i)["importance"] >= 4]
    assert ms
    R.session("How many memories were created in March 2026 and have importance 4 or 5?", ("int", len(ms)))


def t_C1(R):
    """Phase 5's C1 picks the first music memory below importance 5 and names it by its content; in the seed that content exists twice (8 memories
    are stored twice), so an agent that updates by content changes both and fails. Here the memory is one whose content is unique."""
    from collections import Counter
    count = Counter(r["content"] for r in R.T["Memory"].values())
    m = next(i for i in R.mems(topic="music") if R.mem(i)["importance"] < 5 and count[R.mem(i)["content"]] == 1)
    R.session(f"The memory {T5.memtext(R, m)} is more important than recorded. Set its importance to 5.")
    R.set("Memory", m, importance=5)


def _clean(text):
    """The phase 5 answer sentence tells an agent to end its final message with a line; a script prints the line instead."""
    text = re.sub(r" Give the answer as (.*?); finish your final message with a line ANSWER: followed by the answer\.$", "", text)
    return text.replace("You have no memory of earlier sessions. ", "")


def answer_clause(specs):
    fm = [S.answer_format(s) for s in specs]
    if len(specs) == 1:
        return f"Print the answer as one line `ANSWER: <value>` (the value is {fm[0]})."
    return ("Print the answers as one line each, in this order, each line `ANSWER: <value>`: " +
            "; ".join(f"line {i + 1} is {f}" for i, f in enumerate(fm)) + ".")


def memory_tasks():
    """[{id, family, text, answers: [spec], final_state, read_only, initial: 'seeded', runs: 1, compare: all 8 tables}]"""
    T5.TASKS = [(tid, fam, t_C1 if tid == "C1" else fn) for tid, fam, fn in T5.TASKS]  # the one override of the copied phase 5 tasks
    seed, tasks = T5.build_tasks()
    extra = []
    for tid, fam, fn in (("R6", "remember", t_R6), ("Q6", "recall", t_Q6)):
        R = seed.clone_data()
        fn(R)
        for s in R.sessions:
            if s["answer"] is not None:
                s["text"] += f" Give the answer as {S.answer_format(s['answer'])}; finish your final message with a line ANSWER: followed by the answer."
        extra.append({"id": tid, "family": fam, "sessions": R.sessions, "final_state": R.state(), "final_lenient": R.lenient(),
                      "read_only": R.state() == seed.state()})
    order = []
    for t in tasks + extra:
        order.append(t)
    fam_rank = {f: i for i, f in enumerate(T5.FAMILIES)}
    order.sort(key=lambda t: (fam_rank[t["family"]], t["id"]))
    out = []
    for t in order:
        sess = t["sessions"]
        texts = [_clean(s["text"]) for s in sess]
        if len(texts) == 1:
            text = texts[0]
        else:
            text = "Do these steps in order, in one script:\n" + "\n".join(f"Step {i + 1}: {x}" for i, x in enumerate(texts))
        answers = [s["answer"] for s in sess if s["answer"] is not None]
        out.append({"id": t["id"], "family": t["family"], "text": text, "answers": answers, "final_state": t["final_state"],
                    "read_only": t["read_only"], "initial": "seeded", "runs": 1, "compare": list(S.VERTS) + list(S.EDGES), "setup": False})
    return seed, out


S1_STATE = {"Topic": [(1, "inbox")]}


def setup_tasks(seed):
    """The four setup tasks. The task text has the placeholders {STORE} and {KIND} that the arm fills (its own words for type and store)."""
    full = seed.state()
    s4_state = {t: list(rows) for t, rows in full.items()}
    new = (121, "Ivan plans the jazz festival", "event", 3, "2026-07-10")
    s4_state["Memory"] = sorted(s4_state["Memory"] + [new], key=S.skey)
    topic = next(i for i, r in seed.T["Topic"].items() if r["name"] == "music")
    ivan = seed.pid("Ivan")
    s4_state["ABOUT"] = sorted(s4_state["ABOUT"] + [(121, topic)], key=S.skey)
    s4_state["MENTIONS"] = sorted(s4_state["MENTIONS"] + [(121, ivan)], key=S.skey)
    n_events = sum(1 for r in seed.T["Memory"].values() if r["kind"] == "event") + 1
    return [
        {"id": "S1", "family": "setup", "initial": "none", "runs": 2, "compare": ["Topic"], "final_state": {"Topic": S1_STATE["Topic"]},
         "answers": [], "read_only": False, "setup": True,
         "text": ("Nothing exists at {STORE} the first time your script runs, and the store exists the second time: the script is run twice in a row, "
                  "each time in a fresh process, and it must succeed both times. Write a script that opens the store if it exists and creates it if "
                  "it does not. The store must have {KIND_TOPIC}, and after the script has run (once or twice) it must hold exactly one topic: id 1, "
                  "name \"inbox\". The first run adds it, the second run leaves the store as it is.")},
        {"id": "S2", "family": "setup", "initial": "empty", "runs": 1, "compare": [], "final_state": None, "answers": [], "read_only": False,
         "setup": True, "probe": "schema",
         "text": ("The store {STORE} exists and is empty (no tables or types). Define its schema, and insert no rows: {SCHEMA_SPEC} "
                  "Afterwards a checker inserts rows and expects a second row with an id that is already taken to be refused.")},
        {"id": "S3", "family": "setup", "initial": "schema", "runs": 1, "compare": list(S.VERTS) + list(S.EDGES),
         "final_state": full, "answers": [], "read_only": False, "setup": True, "files": ["seed.json"],
         "text": ("The store {STORE} has the schema described above and no rows. The file `seed.json` in the current directory holds all records: a JSON "
                  "object with the keys Person, Topic, Memory and Fact (each a list of rows, each row a list of the column values in the order of the "
                  "catalog above, null for a missing value) and the keys MENTIONS, ABOUT, DESCRIBES and SUPERSEDES (each a list of [source id, target id] "
                  "pairs, ids as in the catalog). Load every record from the file into the store.")},
        {"id": "S4", "family": "setup", "initial": "seeded", "runs": 1, "compare": list(S.VERTS) + list(S.EDGES), "final_state": s4_state,
         "answers": [("int", n_events)], "read_only": False, "setup": True,
         "text": ("Store a memory with id 121, content \"Ivan plans the jazz festival\", kind \"event\", importance 3, created 2026-07-10, filed under the "
                  "topic music and mentioning Ivan. Then close the store completely, open it again from disk in the same script, and read from the "
                  "reopened store the number of memories of kind \"event\". " + answer_clause([("int", n_events)]))},
    ]


def build_all():
    seed, mem = memory_tasks()
    tasks = mem + setup_tasks(seed)
    for t in tasks:
        if t["answers"] and "ANSWER:" not in t["text"]:
            t["text"] += " " + answer_clause(t["answers"])
    return seed, tasks


def task_table(tasks):
    fam = {}
    for t in tasks:
        f = fam.setdefault(t["family"], {"tasks": 0, "answers": 0, "unchanged": 0})
        f["tasks"] += 1
        f["answers"] += 1 if t["answers"] else 0
        f["unchanged"] += 1 if t["read_only"] else 0
    return fam


def frozen_tasks(tasks):
    """The task list without the gold states (their canonical hash is in the pre-registration)."""
    return [{k: v for k, v in t.items() if k != "final_state"} for t in tasks]


def tasks_hash(tasks):
    import hashlib
    return hashlib.sha256(json.dumps(tasks, sort_keys=True, default=str).encode()).hexdigest()


if __name__ == "__main__":
    seed, tasks = build_all()
    for t in tasks:
        print(t["id"], t["family"], t["initial"], "ans", t["answers"], "ro", t["read_only"], "|", t["text"][:110].replace("\n", " / "))
    print(len(tasks), task_table(tasks))
