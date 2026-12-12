#!/usr/bin/env python3
"""Count the database operations that five agent-memory frameworks issue, from their source code at pinned commits.

Reads source text only: nothing is imported, installed or run. The script fetches each listed file from
raw.githubusercontent.com at the pinned commit into a cache directory, matches every store call against the
pattern table below, and writes one row per (framework, operation class) with the call-site count and the
line numbers. The candidate rule of the pre-registration (docs/preregistration-draft.md, "Cross-model") is applied to these rows by `--candidates`.

Usage:
    uv run --no-project python -I count_memory_ops.py --cache DIR --tsv memory-ops.tsv --md memory-ops.md
    uv run --no-project python -I count_memory_ops.py --cache DIR --check ../preregistration-draft.md
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import urllib.request
from pathlib import Path

# The pins. A release tag where the project has one; LangMem has no tag, so its main commit of 2026-11-16.
PINS = {
    "mem0": ("mem0ai/mem0", "94c3fe9f238f3dbf29c9ce98643bd71eb13077cd", "v2.2.1"),
    "Graphiti": ("getzep/graphiti", "b22ae9eb76e7caeb285396f1838c85ef1c35494e", "v0.32.1"),
    "Letta": ("letta-ai/letta", "1131535716e8a31c9a437f8695e25ac98f203a24", "0.16.8"),
    "LangMem": ("langchain-ai/langmem", "4beb9c36a40953f09357e5b2dd62ecc726f22d13", "main 2026-11-16"),
    "Cognee": ("topoteretes/cognee", "c78a56ff4a705a6f46090a1fe6a3a9737f45e17b", "v1.6.11"),
}

# The files read per framework: the module behind the public add and search calls, and the store calls they reach.
FILES = {
    "mem0": ["mem0/memory/main.py"],
    "Graphiti": [
        "graphiti_core/graphiti.py",
        "graphiti_core/search/search.py",
        "graphiti_core/search/search_utils.py",
        "graphiti_core/utils/maintenance/node_operations.py",
        "graphiti_core/utils/maintenance/edge_operations.py",
        "graphiti_core/utils/bulk_utils.py",
    ],
    "Letta": [
        "letta/services/tool_executor/core_tool_executor.py",
        "letta/services/passage_manager.py",
        "letta/services/message_manager.py",
        "letta/services/block_manager.py",
        "letta/services/agent_manager.py",
    ],
    "LangMem": ["src/langmem/knowledge/tools.py", "src/langmem/knowledge/extraction.py"],
    "Cognee": [
        "cognee/modules/retrieval/utils/brute_force_triplet_search.py",
        "cognee/modules/retrieval/utils/node_edge_vector_search.py",
        "cognee/modules/retrieval/graph_completion_retriever.py",
        "cognee/modules/retrieval/chunks_retriever.py",
        "cognee/modules/retrieval/bm25_retriever.py",
        "cognee/modules/retrieval/hybrid_retriever.py",
        "cognee/tasks/storage/add_data_points.py",
        "cognee/tasks/storage/index_data_points.py",
        "cognee/tasks/storage/index_graph_edges.py",
        "cognee/modules/retrieval/lexical_retriever.py",
    ],
}

# Engine-neutral operation classes. `store` classes are what a database answers; `app` classes are computed in the
# framework after the store returns; `other` is a raw query call whose text this script does not parse.
CLASSES = {
    "vec_topk": ("store", "vector", "vector top-k"),
    "fts": ("store", "text", "full-text (BM25) search in the store"),
    "graph_expand": ("store", "graph", "neighbourhood or path expansion from seed nodes"),
    "graph_project": ("store", "graph", "load of a whole or filtered subgraph into the application"),
    "scan": ("store", "record", "filtered list or last-N read"),
    "get": ("store", "record", "read by id"),
    "insert": ("store", "write", "insert or batch insert"),
    "upsert": ("store", "write", "write by key that inserts or replaces"),
    "update": ("store", "write", "update of a record or an edge property"),
    "delete": ("store", "write", "delete"),
    "fusion_app": ("app", "-", "rank fusion in the application"),
    "rerank_app": ("app", "-", "rerank in the application"),
    "bm25_app": ("app", "-", "BM25 scoring in the application"),
    "other": ("other", "-", "raw query call, text not parsed"),
}

# (regex, classes). One line counts once per pattern. Definitions (`def`, `async def`) and comments never count.
PATTERNS: dict[str, list[tuple[str, tuple[str, ...]]]] = {
    "mem0": [
        (r"\bvector_store\.search\(", ("vec_topk",)),
        (r"\bentity_store\.search(_batch)?\(", ("vec_topk",)),
        (r"\bvector_store\.keyword_search\(", ("fts",)),
        (r"\bscore_and_rank\(", ("fusion_app",)),
        (r"\breranker\.rerank\(", ("rerank_app",)),
        (r"\bvector_store\.get\(", ("get",)),
        (r"\b(vector_store|entity_store)\.list\(", ("scan",)),
        (r"\bdb\.(get_last_messages|get_history)\(", ("scan",)),
        (r"\b(vector_store|entity_store)\.insert\(", ("insert",)),
        (r"\bdb\.(add_history|batch_add_history|save_messages)\(", ("insert",)),
        (r"\b(vector_store|entity_store)\.update\(", ("update",)),
        (r"\b(vector_store|entity_store)\.delete\(", ("delete",)),
    ],
    "Graphiti": [
        (r"\b(edge|node|community)_similarity_search\(", ("vec_topk",)),
        (r"\b(edge|node|episode|community)_fulltext_search\(", ("fts",)),
        (r"\b(edge|node)_bfs_search\(", ("graph_expand",)),
        (r"\b(get_mentioned_nodes|get_episodes_by_mentions|get_communities_by_nodes)\(", ("graph_expand",)),
        (r"\bretrieve_episodes\(", ("scan",)),
        (r"\b(EntityNode|EntityEdge|EpisodicNode|EpisodicEdge|CommunityNode|SagaNode)\.get_by_uuids?\(", ("get",)),
        (r"\brrf\(", ("fusion_app",)),
        (r"\b(maximal_marginal_relevance|node_distance_reranker|episode_mentions_reranker)\(", ("rerank_app",)),
        (r"\bcross_encoder\.rank\(", ("rerank_app",)),
        (r"\badd_nodes_and_edges_bulk\(", ("upsert",)),
        (r"\.save\(\s*(self\.)?(clients\.)?driver\b", ("upsert",)),
        (r"\w\.(expired_at|invalid_at)\s*=(?!=)", ("update",)),
        (r"\.delete\(\s*(self\.)?(clients\.)?driver\b|\bdelete_by_uuids\(|\bremove_episode\(", ("delete",)),
        (r"\bdriver\.execute_query\(", ("other",)),
    ],
    "Letta": [
        # Turbopuffer, when enabled, answers vector and BM25 in one call (search_mode="hybrid").
        (r"\btpuf_client\.query_\w+\(", ("vec_topk", "fts")),
        # The SQL path: pgvector ORDER BY distance LIMIT (letta/services/helpers/agent_manager_helper.py).
        (r"\bbuild_(agent_|source_)?passage_query\(", ("vec_topk",)),
        (r"\bget_messages_by_ids_async\(|\bsession\.get\(", ("get",)),
        (
            r"\btpuf_client\.insert_\w+\(|\bcreate_many_messages_async\(|\binsert_passage\(|\bsession\.add(_all)?\(",
            ("insert",),
        ),
        (r"\bsession\.merge\(|\bcreate_or_update_block_async\(", ("upsert",)),
        (r"\bupdate_block_async\(|\bupdate_memory_if_changed_async\(", ("update",)),
        (r"\btpuf_client\.delete_\w+\(|\bsession\.delete\(", ("delete",)),
        (r"\bsession\.execute\(", ("other",)),
    ],
    "LangMem": [
        # LangGraph BaseStore.search(namespace, query=..., limit=...): semantic search inside one namespace.
        (r"\bstore\.a?search\(", ("vec_topk",)),
        (r"\bstore\.a?get\(", ("get",)),
        (r"\bstore\.a?put\(", ("upsert",)),
        (r"\bstore\.a?delete\(", ("delete",)),
    ],
    "Cognee": [
        (r"\bvector_engine\.(search|batch_search)\(", ("vec_topk",)),
        (r"\bproject_neighborhood_from_db\(", ("graph_expand",)),
        (r"\bproject_graph_from_db\(|\bgraph_engine\.get_graph_data\(", ("graph_project",)),
        (r"^class BM25\w*Retriever\b", ("bm25_app",)),
        (
            r"\bgraph_engine\.add_(nodes|edges)\w*\(|\bvector_engine\.(index_data_points|create_data_points)\(",
            ("insert",),
        ),
        (r"\bgraph_engine\.attach_(node|edge)_source_refs\(", ("update",)),
        (r"\bvector_engine\.delete\w*\(|\bgraph_engine\.delete_\w+\(", ("delete",)),
        (r"\bgraph_engine\.(query|get_\w+)\(", ("other",)),
    ],
}

DEF_RE = re.compile(r"^\s*(async\s+)?def\s+(\w+)")
# Followed calls: bare `name(` and `self.name(` only, so `some_dict.get(` never links to a method named `get`.
STR_RE = re.compile(r'"(?:[^"\\]|\\.)*"' + "|" + r"'(?:[^'\\]|\\.)*'")  # one-line string literals
CALL_RE = re.compile(r"(?:(?<![\w.])|(?<=\bself\.))([A-Za-z_]\w*)\(")


def count(src: dict[str, dict[str, str]]):
    """Return (sites, funcs). sites[(fw, cls)] = [(path, line)]. funcs[(fw, path, function)] = the classes that one call
    of the function issues: its own call sites plus, transitively, those of every function it calls that is defined in
    the files read (bare and `self.` calls, matched by name, so a name defined twice merges both bodies)."""
    sites: dict[tuple[str, str], list[tuple[str, int]]] = {}
    own: dict[tuple[str, str, str], set[str]] = {}
    calls: dict[tuple[str, str, str], set[str]] = {}
    for fw, files in src.items():
        pats = [(re.compile(rx), cls) for rx, cls in PATTERNS[fw]]
        for rel, text in files.items():
            stack: list[tuple[int, str]] = []  # (indent, name) of the enclosing defs
            in_doc = False  # inside a triple-quoted block: prose, never a call
            for no, line in enumerate(text.splitlines(), 1):
                body = line.lstrip()
                quotes = body.count('"""') + body.count("'''")
                if in_doc or (quotes == 1 and not body.startswith(("def ", "async def "))):
                    in_doc = in_doc != (quotes % 2 == 1)
                    continue
                if not body or body.startswith("#") or quotes >= 2 and body[:3] in ('"""', "'''"):
                    continue
                indent = len(line) - len(body)
                if not body.startswith((")", "]", "}")):  # a closing bracket continues the statement above
                    while stack and indent <= stack[-1][0]:
                        stack.pop()
                m = DEF_RE.match(line)
                if m:
                    stack.append((indent, m.group(2)))
                    own.setdefault((fw, rel, m.group(2)), set())
                    continue
                func = stack[-1][1] if stack else "<module>"
                calls.setdefault((fw, rel, func), set()).update(CALL_RE.findall(STR_RE.sub('""', line)))
                for rx, classes in pats:
                    if rx.search(line):
                        for c in classes:
                            sites.setdefault((fw, c), []).append((rel, no))
                            own.setdefault((fw, rel, func), set()).add(c)
    by_name: dict[tuple[str, str], list[tuple[str, str, str]]] = {}
    for key in own:
        by_name.setdefault((key[0], key[2]), []).append(key)
    funcs: dict[tuple[str, str, str], set[str]] = {}
    for key in own:
        seen, todo, acc = {key}, [key], set()
        while todo:
            k = todo.pop()
            acc |= own.get(k, set())
            for name in calls.get(k, ()):
                for callee in by_name.get((k[0], name), []):
                    if callee not in seen:
                        seen.add(callee)
                        todo.append(callee)
        if acc:
            funcs[key] = acc
    return sites, funcs


def candidates(sites, funcs, min_fw: int):
    """The rule: a store class, or a pair of models issued in one function, is a candidate when at least
    `min_fw` frameworks issue it. Order: frameworks issuing it (descending), then call sites (descending), then id."""
    fws = list(PINS)
    single = []
    for c, (kind, _model, _desc) in CLASSES.items():
        if kind != "store":
            continue
        present = [fw for fw in fws if sites.get((fw, c))]
        total = sum(len(sites.get((fw, c), [])) for fw in fws)
        single.append((c, present, total))
    single.sort(key=lambda r: (-len(r[1]), -r[2], r[0]))
    pairs: dict[tuple[str, str], dict[str, list[str]]] = {}
    for (fw, rel, func), classes in funcs.items():
        models = sorted({CLASSES[c][1] for c in classes if CLASSES[c][0] == "store"})
        for i, a in enumerate(models):
            for b in models[i + 1 :]:
                pairs.setdefault((a, b), {}).setdefault(fw, []).append(f"{rel.rsplit('/', 1)[-1]}:{func}")
    multi = sorted(pairs.items(), key=lambda kv: (-len(kv[1]), -sum(len(v) for v in kv[1].values()), kv[0]))
    return ([r for r in single if len(r[1]) >= min_fw], single, [(k, v) for k, v in multi if len(v) >= min_fw], multi)


def render(sites, funcs, min_fw: int) -> tuple[str, str]:
    fws = list(PINS)
    tsv = ["framework\tversion\tcommit\tclass\tsites\tlines"]
    for fw in fws:
        repo, sha, label = PINS[fw]
        for c in CLASSES:
            hits = sites.get((fw, c), [])
            if hits:
                lines = ",".join(f"{rel}:{no}" for rel, no in hits)
                tsv.append(f"{fw}\t{label}\t{sha}\t{c}\t{len(hits)}\t{lines}")
    cand, single, mcand, multi = candidates(sites, funcs, min_fw)
    md = []
    md.append("| Class | Kind | " + " | ".join(fws) + " | Frameworks |")
    md.append("|---|---|" + "---|" * len(fws) + "---|")
    for c, (kind, model, _desc) in CLASSES.items():
        row = [str(len(sites.get((fw, c), []))) for fw in fws]
        n = sum(1 for fw in fws if sites.get((fw, c)))
        md.append(f"| `{c}` | {kind}, {model} | " + " | ".join(row) + f" | {n} |")
    md.append("")
    md.append(
        f"Single-model candidates (store classes issued by at least {min_fw} of {len(fws)} frameworks), in rule order:"
    )
    md.append("")
    for i, (c, present, total) in enumerate(cand, 1):
        md.append(f"{i}. `{c}`: {len(present)} frameworks ({', '.join(present)}), {total} call sites")
    md.append("")
    md.append(
        f"Cross-model candidates (two models issued in one function by at least {min_fw} frameworks), in rule order:"
    )
    md.append("")
    for i, ((a, b), per) in enumerate(mcand, 1):
        where = ", ".join(f"{fw} {len(set(v))}" for fw, v in sorted(per.items(), key=lambda kv: fws.index(kv[0])))
        md.append(f"{i}. {a} + {b}: {len(per)} frameworks (functions: {where})")
    below = [c for c, present, _t in single if 0 < len(present) < min_fw]
    md.append("")
    md.append("Store classes below the threshold: " + (", ".join(f"`{c}`" for c in below) or "none") + ".")
    return "\n".join(tsv) + "\n", "\n".join(md) + "\n"


def fetch(cache: Path) -> dict[str, dict[str, str]]:
    """Return {framework: {path: text}}, fetching into the cache only what is not there yet."""
    out: dict[str, dict[str, str]] = {}
    for fw, (repo, sha, _label) in PINS.items():
        out[fw] = {}
        for rel in FILES[fw]:
            dst = cache / repo.replace("/", "__") / sha / rel
            if not dst.exists():
                url = f"https://raw.githubusercontent.com/{repo}/{sha}/{rel}"
                with urllib.request.urlopen(url, timeout=60) as resp:  # noqa: S310 (fixed https host)
                    data = resp.read()
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(data)
            out[fw][rel] = dst.read_text(encoding="utf-8")
    return out


MARK_START = "<!-- memory-ops:start -->"
MARK_END = "<!-- memory-ops:end -->"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, required=True, help="directory for the fetched source files")
    ap.add_argument("--list", action="store_true", help="print line count and sha256 prefix of every fetched file")
    ap.add_argument("--min-frameworks", type=int, default=2, help="the rule's threshold (default 2 of 5)")
    ap.add_argument("--tsv", type=Path, help="write one row per (framework, class) with every line number")
    ap.add_argument("--md", type=Path, help="write the summary tables as Markdown")
    ap.add_argument("--functions-tsv", type=Path, help="write the classes one call of each function issues")
    ap.add_argument("--check", type=Path, help="fail unless this document holds the summary between the markers")
    args = ap.parse_args()
    src = fetch(args.cache)
    if args.list:
        for fw, files in src.items():
            for rel, text in files.items():
                print(fw, rel, text.count("\n"), hashlib.sha256(text.encode()).hexdigest()[:12])
    sites, funcs = count(src)
    tsv, md = render(sites, funcs, args.min_frameworks)
    if args.tsv:
        args.tsv.write_text(tsv)
    if args.md:
        args.md.write_text(md)
    if args.functions_tsv:
        rows = ["framework\tfile\tfunction\tclasses"]
        for (fw, rel, func), classes in sorted(
            funcs.items(), key=lambda kv: (list(PINS).index(kv[0][0]), kv[0][1], kv[0][2])
        ):
            rows.append(f"{fw}\t{rel}\t{func}\t{','.join(c for c in CLASSES if c in classes)}")
        args.functions_tsv.write_text("\n".join(rows) + "\n")
    if args.check:
        doc = args.check.read_text()
        inside = doc.split(MARK_START, 1)[1].split(MARK_END, 1)[0].strip() if MARK_START in doc else None
        if inside != md.strip():
            print(f"{args.check}: the counts between the markers differ from this run", file=sys.stderr)
            return 1
        print(f"{args.check}: counts match")
    if not (args.tsv or args.md or args.check or args.list):
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
