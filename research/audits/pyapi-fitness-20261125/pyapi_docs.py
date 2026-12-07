"""The documentation each arm gets: its own quickstart-sized official documentation, copied as it is in the documentation sources (no
rewriting except the Asciidoc attribute substitution of the ArcadeDB pages, which the rendered site does too), with the source, the commit,
the date, the sha256 and the size. The size rule: the pages that stand for "quickstart" and "transactions" of each library, within 0.8 to 1.25
times the size of the ArcadeDB pair on `main`.

  pyapi_docs.py fetch              download the baseline sources at their pinned commits into RAW (network, curl)
  pyapi_docs.py build              write docs/<doc>.txt and docs/MANIFEST.json for sqlite3, duckdb and ladybug
  pyapi_docs.py arcadedb LABEL SHA [REPO]   write docs/arcadedb-LABEL.txt from `git show SHA:docs/...` and record it in the manifest
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.expanduser("~/build-scratch/pyapi-fitness/docs-raw")
OUT = os.path.join(HERE, "docs")
MANIFEST = os.path.join(OUT, "MANIFEST.json")
ADB_REPO = os.path.expanduser("~/repos/humemai/arcadedb-python")
ADB_PAGES = [("quickstart", "docs/modules/ROOT/pages/quickstart.adoc"), ("transactions", "docs/modules/ROOT/pages/how-to/transactions.adoc")]
SOURCES = {
    "duckdb-overview.md": "https://raw.githubusercontent.com/duckdb/duckdb-web/c53d1db49ed9869e8a43df1f16d1d1053367745c/docs/2.0/clients/python/overview.md",
    "duckdb-dbapi.md": "https://raw.githubusercontent.com/duckdb/duckdb-web/c53d1db49ed9869e8a43df1f16d1d1053367745c/docs/2.0/clients/python/dbapi.md",
    "duckdb-transactions.md": "https://raw.githubusercontent.com/duckdb/duckdb-web/c53d1db49ed9869e8a43df1f16d1d1053367745c/docs/2.0/sql/statements/transactions.md",
    "lbug-python.mdx": "https://raw.githubusercontent.com/LadybugDB/ladybug-docs/2a9f439aaa5d34b4c486790917a5d478cd13e707/src/content/docs/client-apis/python.mdx",
    "lbug-transaction.md": "https://raw.githubusercontent.com/LadybugDB/ladybug-docs/2a9f439aaa5d34b4c486790917a5d478cd13e707/src/content/docs/cypher/transaction.md",
    "sqlite3.rst": "https://raw.githubusercontent.com/python/cpython/40533a46d2dcef742cd56d6e4098da23c813a518/Doc/library/sqlite3.rst",
}
# sqlite3: line ranges of Doc/library/sqlite3.rst (1-based, inclusive): intro and Tutorial, How-to placeholders, How-to connection context manager,
# Explanation transaction control. The sections are whole, in page order.
SQLITE_RANGES = [("introduction and tutorial", 23, 248), ("how-to: placeholders", 2015, 2079), ("how-to: the connection as a context manager", 2359, 2410),
                 ("how-to: row factories", 2460, 2559), ("explanation: transaction control", 2607, 2718)]
BASELINES = {
    "sqlite3": {"title": "sqlite3 (Python standard library), Python 3.12 documentation",
                "origin": "https://docs.python.org/3.12/library/sqlite3.html; source python/cpython branch 3.12 commit 40533a46d2dcef742cd56d6e4098da23c813a518, file Doc/library/sqlite3.rst",
                "parts": [("sqlite3.rst", None)]},
    "duckdb": {"title": "DuckDB 2.0 documentation: Python client overview, Python DB API, Transactions",
               "origin": "https://duckdb.org/docs/2.0/clients/python/overview, .../dbapi, https://duckdb.org/docs/2.0/sql/statements/transactions; source duckdb/duckdb-web commit c53d1db49ed9869e8a43df1f16d1d1053367745c",
               "parts": [("duckdb-overview.md", None), ("duckdb-dbapi.md", None), ("duckdb-transactions.md", None)]},
    "ladybug": {"title": "LadybugDB documentation: Python client API, Transactions",
                "origin": "https://docs.ladybugdb.com/client-apis/python and https://docs.ladybugdb.com/cypher/transaction; source LadybugDB/ladybug-docs commit 2a9f439aaa5d34b4c486790917a5d478cd13e707",
                "parts": [("lbug-python.mdx", None), ("lbug-transaction.md", None)]},
}


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def fetch():
    os.makedirs(RAW, exist_ok=True)
    for name, url in SOURCES.items():
        subprocess.run(["curl", "-sS", "-m", "60", "-fL", "-o", os.path.join(RAW, name), url], check=True)
        print(name, os.path.getsize(os.path.join(RAW, name)))


def part_text(name):
    raw = open(os.path.join(RAW, name), encoding="utf-8").read()
    if name != "sqlite3.rst":
        return [(name, raw)]
    lines = raw.split("\n")
    return [(f"sqlite3.rst: {title}, lines {a} to {b}", "\n".join(lines[a - 1:b]) + "\n") for title, a, b in SQLITE_RANGES]


def load_manifest():
    return json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {"built": None, "docs": {}}


def save_manifest(m):
    os.makedirs(OUT, exist_ok=True)
    with open(MANIFEST, "w") as f:
        json.dump(m, f, indent=1)


def render(pages):
    return "".join(f"===== Documentation page: {label} =====\n{text}\n" for label, text in pages)


def build():
    m = load_manifest()
    for arm, spec in BASELINES.items():
        pages = []
        sources = []
        for name, _ in spec["parts"]:
            raw = open(os.path.join(RAW, name), "rb").read()
            sources.append({"file": name, "url": SOURCES[name], "sha256_of_source_file": sha256(raw), "chars": len(raw.decode("utf-8"))})
            pages += part_text(name)
        text = render(pages)
        path = os.path.join(OUT, f"{arm}.txt")
        os.makedirs(OUT, exist_ok=True)
        open(path, "w", encoding="utf-8").write(text)
        m["docs"][arm] = {"title": spec["title"], "origin": spec["origin"], "fetched": datetime.date.today().isoformat(), "sources": sources,
                          "file": f"docs/{arm}.txt", "chars": len(text), "sha256": sha256(text.encode("utf-8"))}
    m["built"] = datetime.datetime.now().isoformat(timespec="seconds")
    save_manifest(m)
    for arm, d in m["docs"].items():
        print(arm, d["chars"], d["sha256"][:16])


def git_show(repo, sha, path):
    return subprocess.run(["git", "-C", repo, "show", f"{sha}:{path}"], check=True, capture_output=True).stdout.decode("utf-8")


def antora_attributes(text):
    attrs, inside = {}, False
    for line in text.split("\n"):
        if line.strip() == "attributes:":
            inside = True
            continue
        if inside:
            if line and not line.startswith(" "):
                break
            mm = re.match(r"\s+([A-Za-z0-9_-]+):\s*(.*?)\s*$", line)
            if mm and not line.strip().startswith("#"):
                attrs[mm.group(1)] = mm.group(2)
    return attrs


def arcadedb(label, sha, repo=ADB_REPO):
    sha = subprocess.run(["git", "-C", repo, "rev-parse", sha], check=True, capture_output=True).stdout.decode().strip()
    attrs = antora_attributes(git_show(repo, sha, "docs/antora.yml"))
    pages, sources = [], []
    for name, path in ADB_PAGES:
        raw = git_show(repo, sha, path)
        text = re.sub(r"\{([A-Za-z0-9_-]+)\}", lambda mm: attrs.get(mm.group(1), mm.group(0)), raw)
        pages.append((f"{name} ({path})", text))
        sources.append({"path": path, "commit": sha, "sha256_of_source_file": sha256(raw.encode("utf-8")), "chars_raw": len(raw), "chars_substituted": len(text)})
    text = render(pages)
    out = os.path.join(OUT, f"arcadedb-{label}.txt")
    os.makedirs(OUT, exist_ok=True)
    open(out, "w", encoding="utf-8").write(text)
    left = sorted(set(re.findall(r"\{[A-Za-z0-9_-]+\}", text)))
    m = load_manifest()
    m["docs"][f"arcadedb-{label}"] = {"title": "ArcadeDB Python bindings: Quickstart and Transactions pages", "origin": f"https://github.com/ArcadeData/arcadedb-python commit {sha}",
                                      "fetched": datetime.date.today().isoformat(), "sources": sources, "attributes_substituted": attrs, "unsubstituted_left": left,
                                      "file": f"docs/arcadedb-{label}.txt", "chars": len(text), "sha256": sha256(text.encode("utf-8"))}
    save_manifest(m)
    print(label, sha, len(text), "unsubstituted:", left)


def main():
    cmd = sys.argv[1]
    if cmd == "fetch":
        fetch()
    elif cmd == "build":
        build()
    elif cmd == "arcadedb":
        arcadedb(sys.argv[2], sys.argv[3], *(sys.argv[4:5]))
    else:
        raise SystemExit("usage: fetch | build | arcadedb LABEL SHA [REPO]")


if __name__ == "__main__":
    main()
