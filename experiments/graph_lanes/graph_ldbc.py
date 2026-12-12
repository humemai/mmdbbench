"""The loader of the pinned LDBC SNB Interactive v1 files into the five tables of the graph lanes (humemai/mmdbbench#330, data of #340).

Input: the unpacked `social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter` folder of `datasets/manifest.json` (id `ldbc-snb-sf1`, the archive pinned by
SHA-256; `experiments/tools/check_snb_counts.py` counts what is inside it). Output: a data root of `graph_data` (`load/*.csv` and `inputs.json`) whose generator record
says `kind: ldbc`, the archive name, the selection rule and the row count of every table.

Mapping (every column is read from the file of the pinned archive; the files are `|` separated with a header):

    person     dynamic/person_0_0.csv                  id, firstName, `place` (the city id, 9th column) -> person(id, first_name, city)
    knows      dynamic/person_knows_person_0_0.csv     Person.id|Person.id|creationDate, one row per friendship -> BOTH directions (the lane's hop is one join on `src`)
    message    dynamic/post_0_0.csv, comment_0_0.csv   id and `creator` -> message(id, creator); a post and a comment are both messages (their ids do not overlap)
    tag        static/tag_0_0.csv                      id
    has_tag    dynamic/post_hasTag_tag_0_0.csv, comment_hasTag_tag_0_0.csv -> has_tag(message, tag)

The free text of a post or a comment may hold any character, so `creator` is read from the END of the line (post: 3rd from the right, comment: 4th), as
`check_snb_counts.py` does for its foreign keys.

Selection (`--max-persons N`, for a run where the full graph does not fit, e.g. a CI job): the N persons with the most friends (ties by id), the friendships between
them, the messages they wrote, the tags of those messages. The rule is deterministic, so the same N gives the same data root. Without it the whole graph is loaded
(SF1: 9,892 persons, 180,623 friendships, 3,055,774 messages). A selection is not a scale factor: the row says `selection` and a figure from it is never called SF1.
"""

import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_data as data  # noqa: E402

ARCHIVE = "social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter"
SEP = "|"


def _lines(path):
    with open(path, encoding="utf-8", newline="") as fh:
        it = iter(fh)
        header = next(it).rstrip("\n").split(SEP)
        for line in it:
            yield header, line.rstrip("\n")


def read_snb(snb):
    """The five tables of the whole graph, as lists of tuples (the first name as text, all else integers)."""
    dyn, sta = os.path.join(snb, "dynamic"), os.path.join(snb, "static")
    person = []
    for h, line in _lines(os.path.join(dyn, "person_0_0.csv")):
        c = line.split(SEP)
        assert h[0] == "id" and h[1] == "firstName" and h[8] == "place", f"person_0_0.csv: unexpected header {h}"
        person.append((int(c[0]), c[1], int(c[8])))
    knows = []
    for h, line in _lines(os.path.join(dyn, "person_knows_person_0_0.csv")):
        a, b, s = (int(x) for x in line.split(SEP))
        knows += [(a, b, s), (b, a, s)]
    message = []
    for fname, right, col in (("post_0_0.csv", 3, "creator"), ("comment_0_0.csv", 4, "creator")):
        for h, line in _lines(os.path.join(dyn, fname)):
            assert h[-right] == col, f"{fname}: column {-right} is {h[-right]!r}, not {col!r}"
            c = line.split(SEP)
            message.append((int(c[0]), int(c[-right])))
    tag = [(int(line.split(SEP)[0]),) for _, line in _lines(os.path.join(sta, "tag_0_0.csv"))]
    has_tag = []
    for fname in ("post_hasTag_tag_0_0.csv", "comment_hasTag_tag_0_0.csv"):
        for _, line in _lines(os.path.join(dyn, fname)):
            a, b = line.split(SEP)
            has_tag.append((int(a), int(b)))
    return {"person": person, "knows": knows, "message": message, "tag": tag, "has_tag": has_tag}


def select(tables, max_persons):
    """The induced subgraph of the `max_persons` persons with the most friends (ties by id): friendships among them, their messages, the tags of those messages."""
    deg = {}
    for a, _, _ in tables["knows"]:
        deg[a] = deg.get(a, 0) + 1
    keep = set(sorted((p for p, _, _ in tables["person"]), key=lambda p: (-deg.get(p, 0), p))[:max_persons])
    message = [m for m in tables["message"] if m[1] in keep]
    mids = {m for m, _ in message}
    has_tag = [r for r in tables["has_tag"] if r[0] in mids]
    tags = {t for _, t in has_tag}
    return {
        "person": [r for r in tables["person"] if r[0] in keep],
        "knows": [r for r in tables["knows"] if r[0] in keep and r[1] in keep],
        "message": message,
        "tag": [r for r in tables["tag"] if r[0] in tags],
        "has_tag": has_tag,
    }


def build(snb, root, max_persons=None):
    """Write the data root: `load/*.csv` in the layout of `graph_data`, sorted so the same input gives the same bytes, and `inputs.json`."""
    from table_core import make_manifest

    tables = read_snb(snb)
    if max_persons:
        tables = select(tables, max_persons)
    os.makedirs(os.path.join(root, data.LOAD), exist_ok=True)
    for t, cols in data.TABLES.items():
        with open(os.path.join(root, data.LOAD, t + ".csv"), "w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(cols)
            w.writerows(sorted(tables[t]))
    man = make_manifest(root, [f"{data.LOAD}/{t}.csv" for t in data.TABLES])
    man["generator"] = {
        "kind": "ldbc",
        "name": "graph_ldbc.build",
        "archive": ARCHIVE,
        "selection": {"max_persons": max_persons} if max_persons else "all",
        "note": "the pinned LDBC SNB Interactive v1 SF1 files (datasets/manifest.json, ldbc-snb-sf1) mapped to the five tables; a selection is not SF1",
    }
    man["tables"] = {t: {"rows": len(r)} for t, r in tables.items()}
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man
