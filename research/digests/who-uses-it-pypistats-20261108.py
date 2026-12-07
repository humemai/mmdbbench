"""Public PyPI download statistics by operating system for our packages (pypistats.org API, mirrors excluded). Prints a markdown table.
    uv run --no-project python -I research/who-uses-it-pypistats-20261108.py > research/who-uses-it-20261108.md
Limits: the API keeps about 180 days; the category `null` is downloads that did not report an OS (some installers, for example uv, do not); downloads are not users (CI inflates Linux);
the OS is not the CPU architecture (macOS covers Intel and Apple Silicon, Linux covers x86-64 and arm64).
"""
import json, time, urllib.request, datetime
PK = ["arcadedb", "arcadedb-jvm", "arcadedb-embedded", "arcadedb-driver", "arcadedb-python"]
print("# Who downloads our packages, by operating system (generated %s)\n" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M KST"))
print("Source: pypistats.org API, mirrors excluded, about the last 180 days. `unknown` = downloads that reported no OS. Downloads are not users, and the OS is not the CPU architecture.\n")
print("| package | downloads | unknown | Linux | macOS | Windows | of the known: Linux / macOS / Windows |")
print("|---|---:|---:|---:|---:|---:|---|")
for p in PK:
    req = urllib.request.Request("https://pypistats.org/api/packages/%s/system?mirrors=false" % p, headers={"User-Agent": "humemai-check/1.0"})
    d = json.load(urllib.request.urlopen(req, timeout=20))["data"]
    t = {}
    for r in d:
        t[r["category"]] = t.get(r["category"], 0) + r["downloads"]
    tot = sum(t.values())
    lin, mac, win, unk = t.get("Linux", 0), t.get("Darwin", 0), t.get("Windows", 0), t.get("null", 0)
    kn = lin + mac + win
    share = " / ".join("%.0f%%" % (100.0 * x / kn) for x in (lin, mac, win)) if kn else "-"
    print("| %s | %d | %d | %d | %d | %d | %s |" % (p, tot, unk, lin, mac, win, share))
    time.sleep(1.5)
