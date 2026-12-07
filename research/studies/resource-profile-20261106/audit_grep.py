import os, re, sys
base = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros"
CATS = {
 "wall": r"perf_counter|time\.time\(\)|monotonic|nanoTime|currentTimeMillis|\bpc\(\)",
 "cpu": r"process_time|ru_utime|ru_stime|RUSAGE|getrusage|os\.times|ThreadMXBean|getProcessCpuTime|cpu_s|utime",
 "rss_peak": r"VmHWM|ru_maxrss|maxrss|peak_rss|rss_peak",
 "rss_now": r"VmRSS|rss_open|rss_end|rss_pre|rss_close|rss_after|psutil",
 "smaps": r"smaps|RssAnon|RssFile|Pss|anon_mib|file_mib|memory\.stat",
 "heap": r"totalMemory|freeMemory|MemoryMXBean|getHeapMemoryUsage|GC\.heap|heap_used|heap_committed|jcmd|maxMemory",
 "gc": r"GarbageCollectorMXBean|getGarbageCollectorMXBeans|getCollectionCount|getCollectionTime|gc_count|gc_ms|Xlog:gc|-verbose:gc|gc_pause",
 "disk": r"getsize|du -s|du -sb|st_size|db_bytes|disk_mib|disk_bytes|dir_size|FileUtils\.sizeOf",
 "io": r"read_bytes|write_bytes|/proc/self/io|/io\b|io_read|io_write|iostat",
 "load": r"loadavg|getloadavg|runnable|procs_running",
 "temp_thr": r"pkg_c|throttle|thermal|scaling_cur_freq|cpufreq",
 "threads": r"num_threads|Threads:|threading\.active_count|ThreadMXBean|thread_count|/task\b",
 "fds": r"/proc/self/fd|num_fds|/fd\b|open_files",
 "page_cache": r"Cached|page.?cache|drop_caches|fadvise|vmtouch|cachestat",
}
SKIP = ("dry_report", "synth", "selftest", "shapes", "docs_numbers", "make_issue", "score_ref", "jvgap")
for s in sys.argv[1:]:
    d = os.path.join(base, s)
    hits = {}
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if not x.startswith(("dry", "out", "ab", "__pycache__", "log", "results", "prog", ".venv", "jv-int8", "lance-ref", "lucene", "issue", "proposal", "jvector", "ref"))] if root == d else [x for x in dirs if not x.startswith(("dry", "out", "__pycache__", "log", "results"))]
        for f in files:
            if not f.endswith((".py", ".sh", ".java")) or f.startswith(SKIP):
                continue
            p = os.path.join(root, f)
            try:
                lines = open(p, errors="replace").read().split("\n")
            except Exception:
                continue
            for i, l in enumerate(lines, 1):
                ls = l.strip()
                if ls.startswith("#") or ls.startswith('"""') or ls.startswith("//") or f.startswith("score"):
                    continue
                for c, pat in CATS.items():
                    if re.search(pat, l):
                        hits.setdefault(c, []).append(f"{os.path.relpath(p, d)}:{i}")
    print("==", s)
    for c in CATS:
        h = hits.get(c, [])
        print(f"  {c:10s} {len(h):3d} {', '.join(h[:3])}")
