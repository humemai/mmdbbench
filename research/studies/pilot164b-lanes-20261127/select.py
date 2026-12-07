#!/usr/bin/env python3
"""select.py [--write]: the targets of the new pilot of humemai/mmdbbench#164, picked by a written rule from the solo rows of the comparator rerun (read
2026-11-27, inputs/cmp-solo-20261127.tar). Standard library only; reads the tar without unpacking it. Prints every candidate with the first screen it
failed and the picks; --write also writes targets.json (the kit's only source of targets).

THE RULE (fixed before any run of this pilot; PREREG.md section 2)
  E1  a cell of the rerun's solo claims (study cmp-small-2612-s-20261125-b4) with a PASS line and a clean row (rc 0); overlay (multipass) cells are
      not cells of this kind and are left out.
  E2  memory cap of the row at most 12 GiB (a compare lane).
  E3  median solo wall at least 60 s.
  E4  mean busy cores at most 1.5 (cpu time of all containers over wall time): a compare lane has 2 cpus.
  E5  at least 2 solo runs, and (largest - smallest) / median wall at most 2 percent.
  E6  median wall at most 1200 s (host time: one such target costs 3 runs of it in each of 6 rounds).
  Class (the rule of the first pilot's select_cells.py): durability strict -> disk I/O; relaxed (l2, oltp) or (l3d, search) -> cache and latency;
  relaxed (l1tpc, olap) or (l2, olap) -> memory bandwidth; every other relaxed cell -> compute.
  Pick: per class at most 2 cells, of different engine arms, shortest median wall first.
"""
import hashlib
import json
import re
import statistics as st
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TAR = HERE / "inputs" / "cmp-solo-20261127.tar"
PHASE_P = HERE / "inputs" / "cmp-phaseP-walls-20261127.txt"
STUDY = "cmp-small-2612-s-20261125-b4"
CAP_GIB, MIN_WALL, MAX_CORES, MAX_SPREAD, MAX_WALL, PER_CLASS = 12, 60, 1.5, 0.02, 1200, 2
LINE = re.compile(r"^PASS (\S+/\S+?/\S+?/\S+?)( strict)?( multipass)? rep=(\d) rc=0 t=(\d+)s")
CLASSES = ("compute", "memory bandwidth", "disk I/O", "cache and latency")


def klass(lane, workload, strict):
    if strict:
        return "disk I/O"
    if (lane, workload) in (("l2", "oltp"), ("l3d", "search")):
        return "cache and latency"
    if (lane, workload) in (("l1tpc", "olap"), ("l2", "olap")):
        return "memory bandwidth"
    return "compute"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_tar():
    walls, rows, images = {}, [], {}
    with tarfile.open(TAR) as tf:
        for m in tf.getmembers():
            parts = m.name.split("/")
            if not m.isfile() or len(parts) < 3 or parts[0] != STUDY:
                continue
            claim = parts[1]
            if parts[-1] == "SUMMARY.txt":
                for line in tf.extractfile(m).read().decode().splitlines():
                    g = LINE.match(line)
                    if g and not g.group(3):
                        walls.setdefault((g.group(1), bool(g.group(2))), {})[claim] = int(g.group(5))
            elif parts[-1] == "image-ids.json":
                images[claim] = json.loads(tf.extractfile(m).read())
            elif parts[-1].endswith(".jsonl"):
                for line in tf.extractfile(m).read().decode().splitlines():
                    if line.strip():
                        rows.append((claim, json.loads(line)))
    return walls, rows, images


def candidates():
    walls, rows, images = read_tar()
    out = []
    for (label, strict), by_claim in sorted(walls.items()):
        lane, scale, backend, workload = label.split("/")
        mine = [(c, r) for c, r in rows if c in by_claim and r.get("rc") == 0 and r.get("lane") == lane and str(r.get("scale")) == scale
                and r.get("backend") == backend and r.get("workload") == workload and (r.get("durability_class") == "strict") == strict]
        if not mine:
            continue
        w = [by_claim[c] for c in sorted(by_claim)]
        med = st.median(w)
        cores = [r["cpu_usec_sum"] / 1e6 / by_claim[c] for c, r in mine if r.get("cpu_usec_sum")]
        caps = {r.get("mem_cap") for _, r in mine}
        last_claim, row = mine[-1]
        out.append({"label": label + (" strict" if strict else ""), "lane": lane, "scale": scale, "backend": backend, "workload": workload,
                    "durability": "strict" if strict else "relaxed", "klass": klass(lane, workload, strict), "solo_walls_s": w, "wall_s": med,
                    "spread": (max(w) - min(w)) / med, "cores": round(st.median(cores), 3) if cores else None,
                    "cap_gib": max(int(x[:-1]) for x in caps), "engine_version": row.get("engine_version"),
                    "server_image_ref": row.get("server_image_ref"), "images": images.get(last_claim, {}), "claims": sorted(by_claim)})
    return out


def screen(c):
    if c["cap_gib"] > CAP_GIB:
        return "E2 cap over 12 GiB"
    if c["wall_s"] < MIN_WALL:
        return "E3 wall under 60 s"
    if c["cores"] is None or c["cores"] > MAX_CORES:
        return "E4 cores over 1.5"
    if len(c["solo_walls_s"]) < 2 or c["spread"] > MAX_SPREAD:
        return "E5 spread over 2 percent (or one run)"
    if c["wall_s"] > MAX_WALL:
        return "E6 wall over 1200 s"
    return None


def pick(cands):
    picks = []
    for k in CLASSES:
        seen = []
        for c in sorted((c for c in cands if c["klass"] == k and screen(c) is None), key=lambda c: (c["wall_s"], c["label"])):
            if c["backend"] not in seen and len(seen) < PER_CLASS:
                seen.append(c["backend"])
                picks.append(c)
    return picks


def target_id(c):
    return c["backend"] + "." + c["workload"] + (".strict" if c["durability"] == "strict" else "")


def phase_p():
    """Wall of each cell on compare2 in the rerun's phase P (one run each). Disclosed in the registration, used by no rule."""
    out = {}
    for line in PHASE_P.read_text(encoding="utf-8").splitlines():
        g = LINE.match(line)
        if g and not g.group(3):
            out[g.group(1) + (" strict" if g.group(2) else "")] = int(g.group(5))
    return out


def main():
    cands = candidates()
    print(f"inputs: {TAR.name} sha256 {sha(TAR)}; {PHASE_P.name} sha256 {sha(PHASE_P)}")
    print(f"candidates with a solo PASS line and a clean row: {len(cands)}")
    print(f"{'cell':52s} {'class':18s} solo walls s         median spread% cores cap  verdict")
    for c in sorted(cands, key=lambda c: (CLASSES.index(c["klass"]), c["wall_s"])):
        v = screen(c)
        if c["wall_s"] >= MIN_WALL:
            print(f"{c['label']:52s} {c['klass']:18s} {str(c['solo_walls_s']):20s} {c['wall_s']:6.0f} {c['spread'] * 100:6.2f} {c['cores'] or 0:5.2f} "
                  f"{c['cap_gib']:3d}g {v or 'eligible'}")
    print(f"(cells under 60 s, not listed: {sum(1 for c in cands if c['wall_s'] < MIN_WALL)})")
    picks = pick(cands)
    pp = phase_p()
    print("\nPICKS")
    for c in picks:
        r = pp.get(c["label"])
        print(f"  {target_id(c):44s} {c['klass']:18s} median solo {c['wall_s']:.0f} s; seen before the rule was written (phase P, one run on compare2): "
              f"{'none' if r is None else f'{r} s, ratio {r / c['wall_s']:.3f}'}")
    print(f"sum of the median solo walls of the picks: {sum(c['wall_s'] for c in picks):.0f} s")
    if "--write" in sys.argv:
        doc = {"rule": "select.py", "input_sha256": sha(TAR), "targets": [dict(c, id=target_id(c), phase_p_wall_s=pp.get(c["label"])) for c in picks]}
        (HERE / "study" / "targets.json").write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("wrote study/targets.json")


if __name__ == "__main__":
    main()
