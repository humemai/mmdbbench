#!/usr/bin/env python3
"""capacity.py: how many lanes can run in parallel on the mini and on the laptop, an ESTIMATE from the host profiles, the captured topologies and the kit's hours (hours.json). Nothing is measured.

  capacity.py report --kit ../mini-ab-lanes-20261114 --hours generated/hours.json      print the table (markdown)
  capacity.py --selftest

READ THIS AS AN ESTIMATE UNTIL E1 AND E2 HAVE RUN. What the numbers rest on: the profile (lanes, cpus, idle partners), the captured topology (core types, L2 clusters, L3 size), the kit's per-process
seconds of the laptop gate2 run with its ASSUMED mini slowdown (x1.5) and gate wait (10 s) for the mini and x1.0 / 0 s for the laptop, and ASSUMED core speeds (P 2.5 GHz with turbo off, E 1.8 GHz: kit README).
  compare lanes: the profile's compare lanes (a lane = 2 cores of one type, the partner cores idle).
  extra E-core lanes (mini only, UNTESTED lane type, needs its own A/A): one lane per L2 cluster of the bulk cores whose remaining cluster cores are idle (not sys, not another lane).
  bulk and resource locks: one bw_heavy and one io_heavy holder per host; whether a bw_heavy job may sit beside compare lanes is E2L's question (profile bw_beside_compare).
  speedup: the kit's makespan of the nine candidate studies on 1 lane divided by the makespan on N lanes (same overheads: start tickets, jitter, offsets): the laptop's existing single lane has none of those overheads, so
  the laptop's gain over its EXISTING lane is the ratio of the 'one laptop lane' queue to the N-lane makespan, and it can be below 1 (the lane model costs more than it gains when a process lasts 1 to 12 s)."""
import json
import os
import re
import sys
import tomllib

P_GHZ, E_GHZ = 2.5, 1.8        # ASSUMED (kit README): a mini P thread with turbo off, an E core


def parse_list(s):
    out = []
    for part in str(s).split(","):
        part = part.strip()
        if part:
            a, _, b = part.partition("-")
            out += list(range(int(a), int(b or a) + 1))
    return out


def facts(fx):
    """From a capture_topology dump: {l2: {cpu: tuple}, l3_kib, types, smt_pairs, cpus}"""
    l2, l3_kib, cpus = {}, 0, set()
    for k, v in fx.items():
        m = re.fullmatch(r"sys/devices/system/cpu/cpu(\d+)/cache/index(\d+)/level", k)
        if not m:
            continue
        c, idx = int(m.group(1)), m.group(2)
        base = f"sys/devices/system/cpu/cpu{c}/cache/index{idx}/"
        cpus.add(c)
        if v.strip() == "2":
            l2[c] = tuple(parse_list(fx.get(base + "shared_cpu_list", str(c))))
        if v.strip() == "3" and c == min(cpus | {c}):
            size = fx.get(base + "size", "0K").strip()
            l3_kib = max(l3_kib, int(re.sub(r"\D", "", size) or 0) * (1024 if size.endswith("M") else 1))
    types = {}
    for name, t in (("cpu_core", "P"), ("cpu_atom", "E")):
        for c in parse_list(fx.get(f"sys/devices/{name}/cpus", "")):
            types[c] = t
    sibs = {tuple(parse_list(v)) for k, v in fx.items() if k.endswith("topology/thread_siblings_list")}
    return {"l2": l2, "l3_kib": l3_kib, "types": types, "smt_pairs": sorted(s for s in sibs if len(s) > 1), "n_cores": len(sibs)}


def e_lane_slots(lanes, fx_facts):
    """One extra lane per L2 cluster of the bulk cores whose other cluster cores are free (not a sys, compare or other lane cpu)."""
    used = {c for x in lanes if x["class"] in ("compare", "sys") for c in parse_list(x["cpus"])} | {c for x in lanes if x["class"] == "compare" for c in parse_list(x.get("idle", ""))}
    bulk = {c for x in lanes if x["class"] == "bulk" for c in parse_list(x["cpus"])}
    seen, slots = set(), []
    for c in sorted(bulk):
        cl = fx_facts["l2"].get(c, (c,))
        if cl in seen:
            continue
        seen.add(cl)
        free = [x for x in cl if x in bulk and x not in used]
        if len(free) == len(cl) and len(cl) >= 4 and fx_facts["types"].get(c) == "E":
            slots.append(list(cl[:2]))
    return slots


def host_row(name, profile, fx_dump, rows):
    prof = tomllib.load(open(profile, "rb"))
    lanes = prof["lane"]
    f = facts(fx_dump)
    cmp_ = [x for x in lanes if x["class"] == "compare"]
    e_slots = e_lane_slots(lanes, f) if name == "mini" else []
    one, n = rows["1"][0], len(cmp_)
    nlane = rows[str(n)][0] if str(n) in rows else None
    out = {"host": name, "turbo": prof["host"].get("turbo"), "compare_lanes": n, "cpus_per_lane": len(parse_list(cmp_[0]["cpus"])), "idle_partner_cpus": sum(len(parse_list(x.get("idle", ""))) for x in cmp_),
           "forbidden": len(parse_list(prof["host"].get("forbidden_cpus", ""))), "l3_mib": f["l3_kib"] / 1024, "l2_clusters": len({v for v in f["l2"].values()}), "e_lane_extra": e_slots,
           "locks": prof.get("locks", {}), "bw_beside_compare": prof.get("exclusion", {}).get("bw_beside_compare"), "kit_one_lane_h": one, "kit_n_lanes_h": nlane,
           "kit_speedup": round(one / nlane, 2) if nlane else None}
    out["effective_lanes"] = round(n + sum(1 / (P_GHZ / E_GHZ) for _ in e_slots), 2)
    return out


def report(kit, hours_json):
    h = json.load(open(hours_json))
    fxdir = os.path.join(kit, "fixtures")
    mini = host_row("mini", os.path.join(kit, "profiles/mini.toml"), json.load(open(fxdir + "/mini-topology.json")), h["nine_studies_mini_speed"])
    lap = host_row("laptop", os.path.join(kit, "profiles/laptop.toml"), json.load(open(fxdir + "/laptop-topology.json")), h["nine_studies_laptop_speed"])
    lap["existing_lane_h"] = h["nine_studies_laptop_speed"]["laptop1"][0]
    lap["gain_over_existing_lane"] = round(lap["existing_lane_h"] / lap["kit_n_lanes_h"], 2)
    lines = ["ESTIMATE, not a measurement: it stands until E1 (lanes valid at N) and E2 (cell classes beside) have run. Hours are the kit's, by script, for the nine candidate PR studies (planned rounds).", "",
             "| | mini (i9-12900HK, turbo off) | laptop (Ultra X9 388H, turbo on) |", "|---|---|---|",
             f"| compare lanes of 2 cores each, partners idle | {mini['compare_lanes']} (P pairs, {mini['idle_partner_cpus']} idle SMT siblings) | {lap['compare_lanes']} (E cores in two L2 clusters, {lap['idle_partner_cpus']} idle partners) |",
             f"| cores that are not ours | none (solo takes all P threads when no lane runs) | {lap['forbidden']} (the owner's P cores 0-3) |",
             f"| extra E-core lane (UNTESTED lane type) | {len(mini['e_lane_extra'])}: cpus {mini['e_lane_extra']} | 0 (the LP-E cores have no L3 and are the bulk lane) |",
             f"| L3 shared by the compare lanes | {mini['l3_mib']:.0f} MiB | {lap['l3_mib']:.0f} MiB |",
             f"| bulk and resource locks | one bw_heavy and one io_heavy holder; bw_heavy beside compare lanes allowed: {mini['bw_beside_compare']} until E2L says otherwise | same |",
             f"| effective lanes (E lane at {E_GHZ}/{P_GHZ} of a P lane) | {mini['effective_lanes']} | {lap['effective_lanes']} |",
             f"| kit makespan of the nine studies, 1 lane to N lanes (N = the host's compare lanes) | {mini['kit_one_lane_h']} h to {mini['kit_n_lanes_h']} h, speedup {mini['kit_speedup']}x | {lap['kit_one_lane_h']} h to {lap['kit_n_lanes_h']} h, speedup {lap['kit_speedup']}x |",
             f"| against the host's existing single timed lane | the mini has none for these studies | the laptop's existing lane needs {lap['existing_lane_h']} h: {lap['gain_over_existing_lane']}x (below 1 means no gain) |", "",
             "Reading: the mini supports three compare lanes in this layout and the kit's model gives them about the speedup in the table (an upper bound: it assumes the lanes do not disturb each other, which E1 and E2L test). "
             "The laptop supports two compare lanes, but the kit's lane overheads (start tickets, jitter, offsets) cost about as much as the second lane gains when processes last 1 to 12 s, so its lanes pay off for longer units, not for these glue studies."]
    return "\n".join(lines), mini, lap


def selftest():
    k = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../mini-ab-lanes-20261114")
    mini_fx = json.load(open(k + "/fixtures/mini-topology.json"))
    f = facts(mini_fx)
    assert f["l3_kib"] == 24576 and f["n_cores"] == 14 and len(f["smt_pairs"]) == 6 and f["types"][0] == "P" and f["types"][12] == "E", f
    prof = tomllib.load(open(k + "/profiles/mini.toml", "rb"))["lane"]
    assert e_lane_slots(prof, f) == [[12, 13]], e_lane_slots(prof, f)            # cluster 16-19 holds the sys cores: no second E lane
    rows = {"1": (7.31, 11.73), "2": (4.04, 6.46), "3": (2.74, 4.34), "laptop1": (1.86, 3.01)}
    m = host_row("mini", k + "/profiles/mini.toml", mini_fx, rows)
    assert m["compare_lanes"] == 3 and m["kit_speedup"] == round(7.31 / 2.74, 2) and m["effective_lanes"] == round(3 + 1.8 / 2.5, 2) and m["l3_mib"] == 24 and m["idle_partner_cpus"] == 6
    lap = host_row("laptop", k + "/profiles/laptop.toml", json.load(open(k + "/fixtures/laptop-topology.json")), {"1": (3.69, 5.89), "2": (2.06, 3.25), "laptop1": (1.86, 3.01)})
    assert lap["compare_lanes"] == 2 and lap["forbidden"] == 4 and lap["e_lane_extra"] == [] and lap["kit_speedup"] == round(3.69 / 2.06, 2)
    assert parse_list("4-7,10") == [4, 5, 6, 7, 10]
    print("capacity selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["report"]:
        def opt(n):
            return argv[argv.index(n) + 1]
        print(report(opt("--kit"), opt("--hours"))[0])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
