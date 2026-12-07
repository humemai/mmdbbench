"""Read-only fact extraction for the CrateDB dense small timeout audit. Run: python3 -I audit_facts.py
Reads only the files in evidence/ (copied read-only from mini 2026-11-04) and prints every number the AUDIT quotes."""
import csv, json, re, statistics, pathlib
E = pathlib.Path(__file__).resolve().parent / "evidence"
r = list(csv.DictReader(open(E / "cell_row.csv")))[0]
print("== cell row (cell_row.csv)")
for k in ["run_id", "backend", "scale", "rep", "rc", "error", "ts_utc", "precell_gate_temp_c", "precell_gate_wait_s", "cpu_dma_latency_us",
          "cpuset", "heap", "server_heap", "server_mem_cap", "mem_cap", "server_cmd", "server_image", "timeout_cpu_mem",
          "timeout_phase_hint", "mem_probe_phases", "durability_class", "host_temp_c_start", "host_temp_c_end",
          "host_throttled_ms", "host_throttle_count_start", "host_throttle_count_end"]:
    print(f"{k} = {r[k]}")
for k in ["cpu_usec_sum", "server_cpu_usec", "client_cpu_usec"]:
    print(f"{k} = {r[k]}  ({int(r[k]) / 1e6:.1f} s CPU)")
for k in ["disk_load_data_mib", "disk_close_data_mib", "disk_data_mb", "server_disk_mb", "server_peak_anon_mib", "mem_load_server_owned_mib", "server_peak_mib"]:
    print(f"{k} = {r[k]}")
log = (E / "cratedb_small_r1.clientlog").read_text().splitlines()
print("\n== client log phases (cratedb_small_r1.clientlog)")
for l in log: print(l)
bd = float(re.search(r"build-done t=([\d.]+)s", "\n".join(log)).group(1))
last = max(float(m) for m in re.findall(r"post-build-running t=([\d.]+)s", "\n".join(log)))
wall = 1812.8
print(f"\nbuild-done t = {bd} s (executemany INSERT of 1,000,000 rows, CREATE TABLE inside)")
print(f"last post-build heartbeat t = {last} s")
print(f"cap = 1800 s; runner wall 1812.8 s (STATUS line)")
print(f"post-build (REFRESH TABLE + OPTIMIZE TABLE max_num_segments=1) was running at least {last} s, at most {1800 - bd:.1f} s minus container start and dataset load before the cap fired")
print(f"insert rate = {1_000_000 / bd:.0f} rows/s")
cpu_s = int(r["server_cpu_usec"]) / 1e6
print(f"server CPU {cpu_s:.0f} s over about 1800 s wall on 12 cpus = {cpu_s / 1800:.2f} cores on average ({cpu_s / 1800 / 12 * 100:.1f} percent of the pinned set)")
print(f"server data dir at build end {r['disk_load_data_mib']} MiB vs at timeout {r['disk_close_data_mib']} MiB = x{float(r['disk_close_data_mib']) / float(r['disk_load_data_mib']):.2f}")
print(f"throttled {int(r['host_throttled_ms']) / 1000:.1f} s of 1800 s = {int(r['host_throttled_ms']) / 18000:.1f} percent; throttle count delta {int(r['host_throttle_count_end']) - int(r['host_throttle_count_start'])}")
print("\n== peers, l3d small search, 2611 pin (l3d_small_rows_2611.jsonl): backend rep error build_s ingest_s index_s")
rows = [json.loads(l) for l in open(E / "l3d_small_rows_2611.jsonl")]
ok_builds = []
for x in rows:
    print(x["backend"], x["rep"], x.get("error"), x.get("build_s"), x.get("ingest_s"), x.get("index_s"), x["ts_utc"][:19])
    if x.get("build_s") and x["rep"] == 1: ok_builds.append((x["backend"], x["build_s"]))
print("rep-1 peer build_s: min", min(b for _, b in ok_builds), "max", max(b for _, b in ok_builds), "median", statistics.median(b for _, b in ok_builds))
print(f"CrateDB insert-only {bd} s is {bd / max(b for _, b in ok_builds):.2f}x the slowest peer's whole build (rep 1)")
cap = json.load(open(E / "cap_rule_2610.json"))["caps"]["l3d|small|search|"]
print("\n== cap rule l3d|small|search| (cap_rule_2610.json):", cap)
print(f"10 x ArcadeDB slowest median = {10 * cap['arcadedb_max_median_s']:.0f} s < floor 1800 s, so cap = {cap['cap_s']} s (the floor)")
print(f"cell wall {wall} s / ArcadeDB slowest median {cap['arcadedb_max_median_s']} s = {wall / cap['arcadedb_max_median_s']:.1f}x (a lower bound: censored)")
