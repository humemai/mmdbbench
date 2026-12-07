"""Build AUDIT.md from AUDIT.template.md: every measured number is read from raw/*.jsonl or raw/*.md, none is typed here."""

import json
import re

D = "$REPOS/humemai/mmdbbench/.notes/bench/bindings-audit-20261124"
R = f"{D}/raw"


def sig3(x):
    if x >= 1000:
        return f"{int(round(x, -2 if x < 100000 else -3)):,}"
    return f"{int(round(x))}"


def load(path):
    return [json.loads(line) for line in open(path)]


cost = {w: load(f"{R}/cost-{w}.jsonl") for w in ("jvm", "native")}
batch = {w: load(f"{R}/batch-ab-{w}.jsonl") for w in ("jvm", "native")}
fresh = {w: next(d for d in cost[w] if d["what"] == "fresh_process_ms") for w in cost}
rows = {(w, d["wal"]): d for w in cost for d in cost[w] if d["what"] == "rows_per_second"}
upd = {w: next(d for d in cost[w] if d["what"] == "sql_update_delete_20000_seconds") for w in cost}
read = {w: next(d for d in cost[w] if d["what"] == "read_100000_seconds") for w in cost}

# ---- tally of defaults over the libraries of the three groups (classification written here, counted here)
LIBS = {
    "sqlite3": "implicit", "apsw": "auto", "duckdb": "auto", "ladybug": "auto", "lancedb": "auto", "chromadb": "auto",
    "surrealdb": "auto", "pyoxigraph": "auto", "rocksdict": "auto", "lmdb": "no-write-outside",
    "psycopg 3": "implicit", "asyncpg": "auto", "SQLAlchemy Core": "implicit", "python-oracledb": "implicit",
    "mysql-connector-python": "implicit", "PyMySQL": "implicit", "pyodbc": "implicit",
    "neo4j driver": "auto", "falkordb": "auto", "redis-py": "auto", "pymongo": "auto", "qdrant-client": "auto",
    "weaviate-client": "auto",
}
tally = {k: sum(1 for v in LIBS.values() if v == k) for k in ("auto", "implicit", "no-write-outside")}
assert sum(tally.values()) == len(LIBS) == 23, tally

# ---- cost tables
def cost_md():
    out = ["| WAL flush, rows per arm | package | one tx | bare writes (auto) | `with db.transaction()` per row | one tx / bare |",
           "|---|---|---|---|---|---|"]
    for wal in ("no", "yes_nometadata", "yes_full"):
        for w in ("jvm", "native"):
            d = rows[(w, wal)]
            f = lambda k: f"{sig3(d[k]['median'])} ({sig3(d[k]['min'])} to {sig3(d[k]['max'])})"
            out.append(f"| {wal}, {d['n']} | {w} | {f('tx1')} | {f('auto')} | {f('txrow')} | {d['tx1']['median'] / d['auto']['median']:.1f} |")
    return "\n".join(out)


def save_md():
    out = ["| WAL flush, rows per arm | package | `save()` of a new document, one tx | `save()` bare (auto) | one tx / bare |", "|---|---|---|---|---|"]
    for wal in ("no", "yes_nometadata", "yes_full"):
        for w in ("jvm", "native"):
            d = rows[(w, wal)]
            out.append(f"| {wal}, {d['n']} | {w} | {sig3(d['save_tx1']['median'])} | {sig3(d['save_auto']['median'])} | {d['save_tx1']['median'] / d['save_auto']['median']:.1f} |")
    return "\n".join(out)


def batch_md():
    out = ["| package | arm | off, median s | on, median s | ratio on/off, median (range of 11 pairs) | control off/off, median (range) |", "|---|---|---|---|---|---|"]
    for w in ("jvm", "native"):
        for d in batch[w]:
            out.append(f"| {w} | {d['what']} | {d['off_median_s']} | {d['on_median_s']} | {d['ratio_on_over_off_median']} ({d['ratio_range'][0]} to {d['ratio_range'][1]}) | {d['control_off_over_off_median']} ({d['control_range'][0]} to {d['control_range'][1]}) |")
    return "\n".join(out)


def fresh_md():
    out = ["| | import `arcadedb` | create database | first query |", "|---|---|---|---|"]
    for w in ("jvm", "native"):
        d = fresh[w]
        out.append(f"| {w} | {d['import_median']:.0f} ms ({d['import_range'][0]:.0f} to {d['import_range'][1]:.0f}) | {d['create_db_median']:.0f} ms ({d['create_range'][0]:.0f} to {d['create_range'][1]:.0f}) | {d['first_query_median']:.1f} ms ({d['first_range'][0]:.1f} to {d['first_range'][1]:.1f}) |")
    return "\n".join(out)


def group_a_table():
    lines = open(f"{R}/group-A-embedded.md").read().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("| measurement |"))
    end = next(i for i in range(start, len(lines)) if not lines[i].startswith("|"))
    return "\n".join(lines[start:end])


def memory_table():
    lines = open(f"{R}/memory-tasks.md").read().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("| task |"))
    end = next(i for i in range(start, len(lines)) if not lines[i].startswith("|"))
    return "\n".join(lines[start:end])


# ---- pre-registered study cost (assumptions stated, prices from the claude-api skill table cached 2026-11-03)
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}
TASKS, LIBS_N, SAMPLES = 30, 4, 5
IN_TOK, OUT_TOK = 16_000, 4_500  # per task attempt incl. one repair round: docs prefix 7k + task + error text; code and thinking output


def study_md():
    out = ["| model | attempts | input tokens | output tokens | cost, USD |", "|---|---|---|---|---|"]
    total = 0.0
    for model, (pin, pout) in PRICE.items():
        n = TASKS * LIBS_N * SAMPLES
        c = n * (IN_TOK * pin + OUT_TOK * pout) / 1e6
        total += c
        out.append(f"| {model} | {n} | {n * IN_TOK / 1e6:.1f} M | {n * OUT_TOK / 1e6:.1f} M | {c:.0f} |")
    out.append(f"| all three | {3 * TASKS * LIBS_N * SAMPLES} | | | {total:.0f} |")
    pilot_n = 6 * LIBS_N * 3
    pc = pilot_n * (IN_TOK * PRICE["claude-sonnet-5-5"][0] + OUT_TOK * PRICE["claude-sonnet-5-5"][1]) / 1e6
    return "\n".join(out), pilot_n, pc, total


study_table, pilot_n, pilot_cost, study_total = study_md()
sonnet_full = TASKS * LIBS_N * SAMPLES * (IN_TOK * PRICE["claude-sonnet-5-5"][0] + OUT_TOK * PRICE["claude-sonnet-5-5"][1]) / 1e6

subs = {
    "COST_TABLE": cost_md(),
    "SAVE_TABLE": save_md(),
    "BATCH_TABLE": batch_md(),
    "FRESH_TABLE": fresh_md(),
    "GROUP_A_TABLE": group_a_table(),
    "MEMORY_TABLE": memory_table(),
    "STUDY_TABLE": study_table,
    "PILOT_N": str(pilot_n),
    "PILOT_COST": f"{pilot_cost:.1f}",
    "SONNET_FULL": f"{sonnet_full:.0f}",
    "STUDY_TOTAL": f"{study_total:.0f}",
    "N_AUTO": str(tally["auto"]),
    "N_IMPLICIT": str(tally["implicit"]),
    "N_NOWRITE": str(tally["no-write-outside"]),
    "N_LIBS": str(len(LIBS)),
    "JVM_UPD_AUTO": f"{upd['jvm']['update']['auto'] * 1000:.0f}",
    "JVM_UPD_TX": f"{upd['jvm']['update']['tx'] * 1000:.0f}",
    "NAT_UPD_AUTO": f"{upd['native']['update']['auto'] * 1000:.0f}",
    "NAT_UPD_TX": f"{upd['native']['update']['tx'] * 1000:.0f}",
    "JVM_DICTS": f"{read['jvm']['list_of_dicts'] * 1000:.0f}",
    "JVM_ARROW": f"{read['jvm']['arrow'] * 1000:.0f}",
    "NAT_DICTS": f"{read['native']['list_of_dicts'] * 1000:.0f}",
    "NAT_ARROW": f"{read['native']['arrow'] * 1000:.0f}",
}

text = open(f"{D}/AUDIT.template.md").read()
for k, v in subs.items():
    text = text.replace("{{" + k + "}}", v)
left = re.findall(r"\{\{[A-Z_]+\}\}", text)
assert not left, left
open(f"{D}/AUDIT.md", "w").write(text)
print("AUDIT.md written,", len(text.splitlines()), "lines")
