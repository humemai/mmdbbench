"""summarize_isolation.py [DIR]: one table of results/isolation/*.json (counts per engine / writer / scan / isolation level)."""
import glob, json, os, sys
d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "isolation")
print("| unit | wheel | iso | scan | writer | status | scans | partial (m % C != 0) | per rep | uncommitted | invisible | noncontig | regressed |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for f in sorted(glob.glob(os.path.join(d, "*.json"))):
    r = json.load(open(f)); s = r["summary"]
    print(f"| {os.path.basename(f)[:-5]} | {r['wheel']} | {r['iso']} | {r['scan']} | {r['writer']} | {r['status']} | {s['scans']} | {s['partial_chunk']} ({100.0 * s['partial_chunk'] / max(1, s['scans']):.3f} %) | {s['per_rep_partial']} | {s['uncommitted_visible']} | {s['committed_invisible']} | {s['noncontiguous']} | {s['regressed']} |")
    if r["void"]: print("  VOID:", r["void"])
