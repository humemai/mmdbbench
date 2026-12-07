# REMOVE WHEN: see mvn_job.sh. usage: python3 -I studio_jar.py PARENTJAR MERGEJAR > studio-jar.md : sizes (bytes), ApexCharts/ECharts files and licence headers inside each arcadedb-studio jar, scripted.
import sys, zipfile, os, re
def scan(p):
    z = zipfile.ZipFile(p); names = z.namelist(); r = {"size": os.path.getsize(p), "entries": len(names), "apex_names": [], "apex_content": [], "echarts": []}
    for n in names:
        if re.search(r"apex", n, re.I): r["apex_names"].append(n)
        if n.endswith((".js", ".css", ".html", ".md", ".txt", ".json", ".map")):
            b = z.read(n); t = b.decode("utf8", "replace")
            if re.search(r"apexcharts", t, re.I): r["apex_content"].append((n, len(re.findall(r"apexcharts", t, re.I))))
            if "echarts" in n.lower() or (n.endswith("LICENSE.txt") and re.search(r"echarts|zrender", t, re.I)):
                r["echarts"].append((n, len(b), " ".join(t[:700].split())[:480]))
            for ln in t.splitlines():
                if re.search(r"apexcharts", ln, re.I) and not n.endswith((".min.js", ".css")): r.setdefault("apex_lines", []).append((n, " ".join(ln.split())[:200]))
    return r
for tag, p in (("parent", sys.argv[1]), ("merge", sys.argv[2])):
    r = scan(p); print(f"## {tag}: {os.path.basename(p)}\n- size: {r['size']} bytes, {r['entries']} entries")
    print(f"- entries with 'apex' in the path: {len(r['apex_names'])} {r['apex_names'][:6]}")
    print(f"- text files mentioning ApexCharts: {len(r['apex_content'])} {r['apex_content'][:8]}")
    for n, ln in r.get("apex_lines", [])[:8]: print(f"  - apex mention `{n}`: {ln}")
    print(f"- ECharts files in the jar that carry ECharts code or its licence ({len(r['echarts'])}), with the first characters of each (licence header for the .LICENSE.txt):")
    for n, sz, h in r["echarts"][:12]: print(f"  - `{n}` ({sz} bytes): {h}")
    print()
a, b = os.path.getsize(sys.argv[1]), os.path.getsize(sys.argv[2]); print(f"## jar size merge - parent: {b - a:+d} bytes ({(b - a) / a * 100:+.2f}%): {a} -> {b}")
