#!/usr/bin/env python3
"""e3_thresholds.py: the laptop's replication thresholds for E3, derived from the laptop's own logged gate2 run (turbo ON). Read-only.

  e3_thresholds.py derive GATE2_ab-score.md      print the table and the thresholds
  e3_thresholds.py --selftest

E3 uses the mini pilot's rules R1 to R6 (kit README section 6) with TWO pre-registered changes for turbo on (DECISIONS #338 item 4: the laptop gives relative numbers only):
  R3L: the shared control n_ctl_point: B/A medians of the lanes within 0.04 of each other and each inside [0.96, 1.04]   (mini: 0.03 and [0.97, 1.03])
  R4L: a figure of the solo set: parallel interval width at most max(2 x solo width, 0.03)                                (mini: floor 0.02)
  R1 is read against the laptop's own gate2 intervals (same host, same cores 6,7): the strongest reproduction test that exists.
  R5 (the 70 C package gate) is replaced by the laptop's rule: at least 90 percent of pairs survive ab.py's TEMP and THROTTLE drops in the parallel run.
  The turbo-specific INFO line: per lane, the median scaling_cur_freq of the lane cpus, solo against parallel (never gating: the laptop's absolute levels are not used).
The script prints, from gate2, how far the A/A medians and the B/A widths of the solo-set figures already are from the mini's numbers, which is the evidence for the two changes.
"""
import re
import sys

SOLO_FIGS = ["n_tx_empty", "n_tx_insert", "j_ins_columns", "j_ins_arrow", "j_ins_dataframe", "n_ctl_point"]
CI = re.compile(r"([0-9.]+)\s*\[([0-9.]+),\s*([0-9.]+)\]")
MINI = {"ctl_spread": 0.03, "width_floor": 0.02}
LAPTOP = {"ctl_spread": 0.04, "width_floor": 0.03}


def parse(text):
    rows, on = {}, False
    for line in text.splitlines():
        if line.startswith("## "):
            on = line.startswith("## Verdicts")
            continue
        if not on or not line.startswith("| ") or line.startswith("| figure") or line.startswith("|---"):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) < 10:
            continue
        ba, aa = CI.search(c[6]), CI.search(c[8])
        rows[c[0].strip("`")] = {"ba": tuple(float(x) for x in ba.groups()) if ba else None, "aa": tuple(float(x) for x in aa.groups()) if aa else None, "verdict": c[9]}
    return rows


def derive(rows):
    out = []
    for f in SOLO_FIGS:
        r = rows.get(f)
        if not r or not r["ba"] or not r["aa"]:
            out.append({"figure": f, "missing": True})
            continue
        w, aw = r["ba"][2] - r["ba"][1], r["aa"][2] - r["aa"][1]
        out.append({"figure": f, "ba": r["ba"], "aa": r["aa"], "ba_width": w, "aa_width": aw, "aa_dev": abs(r["aa"][0] - 1.0),
                    "limit_mini": max(2 * w, MINI["width_floor"]), "limit_laptop": max(2 * w, LAPTOP["width_floor"])})
    return out


def md(rows):
    lines = ["| figure | gate2 B/A [CI] | width | gate2 A/A [CI] | A/A width | A/A median - 1 | R4 limit mini | R4L limit laptop |", "|---|---|---|---|---|---|---|---|"]
    for d in rows:
        if d.get("missing"):
            lines.append(f"| {d['figure']} | missing | | | | | | |")
            continue
        lines.append(f"| {d['figure']} | {d['ba'][0]:.3f} [{d['ba'][1]:.3f}, {d['ba'][2]:.3f}] | {d['ba_width']:.3f} | {d['aa'][0]:.3f} [{d['aa'][1]:.3f}, {d['aa'][2]:.3f}] | {d['aa_width']:.3f} | {d['aa_dev']:.3f} | {d['limit_mini']:.3f} | {d['limit_laptop']:.3f} |")
    got = [d for d in rows if not d.get("missing")]
    if got:
        lines.append(f"\nlargest A/A median deviation from 1.00 in gate2: {max(d['aa_dev'] for d in got):.3f} (the mini's R3 band is {MINI['ctl_spread']}, the laptop's R3L band is {LAPTOP['ctl_spread']}); "
                     f"largest A/A width: {max(d['aa_width'] for d in got):.3f} (R4 floor mini {MINI['width_floor']}, laptop {LAPTOP['width_floor']})")
    return "\n".join(lines)


def selftest():
    text = ("## Verdicts\n\n| figure | role | PR | A | B | Z | B/A | pairs | A/A | verdict | note |\n|---|---|---|---|---|---|---|---|---|---|---|\n"
            "| n_ctl_point | control | control | 17.8 | 17.7 | 17.8 | 0.992 [0.989, 0.995] | 20 | 0.998 [0.996, 1.001] | SAME |  |\n"
            "| j_ins_columns | target | #383 | 6.0 | 6.1 | 6.1 | 1.009 [0.983, 1.050] | 20 | 1.022 [0.999, 1.031] | UNRESOLVED |  |\n"
            "| other | x | x | 1 | 1 | 1 | 1.000 [0.9, 1.1] | 20 | 1.000 [0.9, 1.1] | SAME |  |\n")
    rows = parse(text)
    d = {x["figure"]: x for x in derive(rows)}
    assert abs(d["n_ctl_point"]["ba_width"] - 0.006) < 1e-9 and d["n_ctl_point"]["limit_mini"] == 0.02 and d["n_ctl_point"]["limit_laptop"] == 0.03
    assert abs(d["j_ins_columns"]["limit_mini"] - 0.134) < 1e-9 and abs(d["j_ins_columns"]["aa_dev"] - 0.022) < 1e-9
    assert d["n_tx_empty"] == {"figure": "n_tx_empty", "missing": True}
    assert "largest A/A median deviation from 1.00 in gate2: 0.022" in md(derive(rows))
    print("e3_thresholds selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["derive"] and len(argv) == 2:
        print(md(derive(parse(open(argv[1]).read()))))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
