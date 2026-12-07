#!/usr/bin/env python3
"""memwatch.py OUTPREFIX -- CMD...: run CMD (stdout/stderr pass through) and sample every second: RSS summed over CMD and all its descendants (/proc), and the cgroup of this process
(memory.current, memory.stat anon and file). At the end prints "MEMSUM ..." with the peaks and the kernel's own memory.peak / oom_kill of the cgroup, writes OUTPREFIX.mem.tsv
(epoch, rss_mb, cg_current_mb, cg_anon_mb, cg_file_mb) and exits with CMD's code. Run inside the memory-capped container: the cgroup is then the container's. stdlib only."""
import os, subprocess, sys, time
MB = 1048576.0
if "--" not in sys.argv: sys.exit("usage: memwatch.py OUTPREFIX -- CMD...")
i = sys.argv.index("--"); prefix = sys.argv[1]; cmd = sys.argv[i + 1:]
def cg_dir():
    try:
        for l in open("/proc/self/cgroup"):
            if l.startswith("0::"): return "/sys/fs/cgroup" + l.strip()[3:]
    except OSError: pass
    return "/sys/fs/cgroup"
CG = cg_dir()
def rd(name):
    try: return open(os.path.join(CG, name)).read().strip()
    except OSError: return None
def stat_kv():
    d = {}
    try:
        for l in open(os.path.join(CG, "memory.stat")): k, v = l.split(); d[k] = int(v)
    except OSError: pass
    return d
def tree_rss(root):
    kids = {}; rss = {}
    for p in os.listdir("/proc"):
        if not p.isdigit(): continue
        try:
            s = open(f"/proc/{p}/stat").read(); pp = int(s[s.rindex(")") + 2:].split()[1]); kids.setdefault(pp, []).append(int(p))
            for l in open(f"/proc/{p}/status"):
                if l.startswith("VmRSS:"): rss[int(p)] = int(l.split()[1]); break
        except (OSError, ValueError, IndexError): pass
    tot = 0; todo = [root]
    while todo:
        x = todo.pop(); tot += rss.get(x, 0); todo += kids.get(x, [])
    return tot / 1024.0
t0 = time.time(); proc = subprocess.Popen(cmd); rows = []; pk = {"rss": 0.0, "cur": 0.0, "anon": 0.0, "file": 0.0}
while True:
    rc = proc.poll()
    r = tree_rss(proc.pid); st = stat_kv(); cur = rd("memory.current"); cur = int(cur) / MB if cur and cur.isdigit() else 0.0
    an = st.get("anon", 0) / MB; fl = st.get("file", 0) / MB
    rows.append((time.time(), r, cur, an, fl))
    for k, v in (("rss", r), ("cur", cur), ("anon", an), ("file", fl)): pk[k] = max(pk[k], v)
    if rc is not None: break
    time.sleep(max(0.0, 1.0 - (time.time() - rows[-1][0])))
peak = rd("memory.peak"); ev = rd("memory.events") or ""; oom = [l.split()[1] for l in ev.splitlines() if l.startswith("oom_kill ")]
with open(prefix + ".mem.tsv", "w") as f:
    for r in rows: f.write("%.3f\t%.1f\t%.1f\t%.1f\t%.1f\n" % r)
print(f"MEMSUM rc={rc} wall_s={time.time() - t0:.1f} samples={len(rows)} peak_rss_mb={pk['rss']:.1f} peak_cg_anon_mb={pk['anon']:.1f} peak_cg_current_mb={pk['cur']:.1f} "
      f"cg_peak_mb={(int(peak) / MB if peak and peak.isdigit() else -1):.1f} cg_max={rd('memory.max')} oom_kill={oom[0] if oom else -1}", flush=True)
sys.exit(rc)
