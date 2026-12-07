"""Every statement-level error of the ArcadeDB cells in the finished fitness study (before and after waves, all models, all attempts), grouped by construct.
A statement-level error is an exception raised by running one statement through db.command or db.query (parser, function, schema, parameter errors).
Reads the committed run files of the fitness study; writes errors.json (each error with its statement) and prints the groups.
  uv run --no-project --python 3.12 python pyapi_page_errors.py
"""
import collections
import gzip
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FIT = os.path.join(os.path.dirname(HERE), "pyapi-fitness-20261125")
SQL_HEAD = r"(?is)^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|MATCH|TRAVERSE|BEGIN|COMMIT|MOVE|TRUNCATE|LET|RETURN|EXPLAIN|OPTIONAL)\b"


def load(name):
    with gzip.open(os.path.join(FIT, "results", name + ".gz"), "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def script_of(reply):
    blocks = re.findall(r"```([A-Za-z0-9_+-]*)[ \t]*\n(.*?)```", reply or "", re.S)
    pick = [b for t, b in blocks if t.lower() in ("python", "py", "python3")] or [b for t, b in blocks if t == ""]
    return pick[0] if pick else ""


def failing_statement(script, tail):
    """The SQL text of the call on the traceback line of attempt.py (best effort: the first SQL-looking string from that line on)."""
    lines = [int(n) for n in re.findall(r'File "[^"]*attempt\.py", line (\d+)', tail)]
    src = script.split("\n")
    for n in reversed(lines):
        chunk = "\n".join(src[n - 1:n + 6])
        for m in re.finditer(r"(?s)(?:[rfb]{0,2})(\"\"\"|'''|\"|')(.*?)(?<!\\)\1", chunk):
            if re.match(SQL_HEAD, m.group(2)):
                return " ".join(m.group(2).split())
    return None


def kind(sig, tail):
    text = tail + "\n" + str(sig)
    if re.search(r"CommandSQLParsingException|QuerySyntaxError|\[syntax_error\]", text):
        return "parse"
    if "Unknown function" in text:
        return "unknown function"
    if re.search(r"SchemaException|SchemaError", text):
        return "schema"
    if re.search(r"placeholder", text):
        return "parameters"
    if re.search(r"ArcadeDBError|TransactionError|QueryError|CommandError|DatabaseOperationException|CommandExecutionException|com\.arcadedb", text):
        return "other engine"
    return None


def collect():
    scored, att = load("scored.jsonl"), {(a["eid"], a["attempt"]): a for a in load("attempts.jsonl")}
    out = []
    for r in scored:
        if not r["cell"].startswith("arcadedb") or r["result"] != "exception":
            continue
        k = kind(r["error_sig"], r["stderr_tail"])
        if not k:
            continue
        script = script_of(att[(r["eid"], r["attempt"])]["reply"])
        msg = re.search(r"(?m)^[A-Za-z]*(?:Error|Exception): (.*)$", r["stderr_tail"])
        out.append({"cell": r["cell"], "model": r["model"], "task": r["task"], "attempt": r["attempt"], "kind": k, "message": (msg.group(1) if msg else r["error_sig"]),
                    "statement": failing_statement(script, r["stderr_tail"])})
    return out


def shape(stmt):
    if not stmt:
        return "(statement not recovered)"
    s = re.sub(r"'[^']*'|\"[^\"]*\"", "'x'", stmt)
    s = re.sub(r"\{[^{}]*\}|#\d+:\d+", "{rid}", s)
    s = re.sub(r"\b\d+\b", "N", s)
    return s


if __name__ == "__main__":
    errs = collect()
    json.dump(errs, open(os.path.join(HERE, "errors.json"), "w"), indent=1)
    print(len(errs), "statement-level errors;", dict(collections.Counter(e["kind"] for e in errs)), "statement recovered for", sum(1 for e in errs if e["statement"]))
    g = collections.defaultdict(list)
    for e in errs:
        head = " ".join(shape(e["statement"]).split()[:3]).upper()
        det = re.search(r"(missing \w+ at '[^']*'|no viable alternative at input '[^']{0,40}'|mismatched input '[^']*'|Unknown function name '[^']*'|Type with name '[^']*' was not found)", e["message"] + " " + str(e["statement"]))
        g[(e["kind"], head, det.group(1)[:60] if det else e["message"][:90])].append(e)
    for k, v in sorted(g.items(), key=lambda kv: -len(kv[1])):
        print(len(v), "|", k[0], "|", k[1], "|", k[2], "\n      e.g.", (v[0]["statement"] or v[0]["message"])[:200])
