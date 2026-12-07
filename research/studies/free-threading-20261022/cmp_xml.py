"""cmp_xml.py DIR_A DIR_B: per test, the outcome in each parity-*-xml directory; prints the tests whose outcome differs, and the failing tests of A."""
import sys, glob, os
import xml.etree.ElementTree as ET
def load(d):
    out = {}
    for f in sorted(glob.glob(os.path.join(d, "*.xml"))):
        for tc in ET.parse(f).getroot().iter("testcase"):
            k = tc.get("classname", "") + "::" + tc.get("name", "")
            o = "passed"
            for tag in ("failure", "error", "skipped"):
                e = tc.find(tag)
                if e is not None:
                    o = tag + (": " + (e.get("message") or "")[:160].replace("\n", " ") if tag != "skipped" else "")
            out[k] = o
    return out
a, b = load(sys.argv[1]), load(sys.argv[2])
print(f"A={sys.argv[1]} tests={len(a)}  B={sys.argv[2]} tests={len(b)}")
diff = [k for k in sorted(set(a) | set(b)) if a.get(k, "missing")[:6] != b.get(k, "missing")[:6]]
print(f"outcome differs in {len(diff)} tests")
for k in diff[:40]:
    print(" ", k, "| A:", a.get(k, "missing")[:170], "| B:", b.get(k, "missing")[:170])
fa = [k for k in sorted(a) if a[k].startswith(("failure", "error"))]
print(f"failing in A: {len(fa)}")
for k in fa[:40]:
    print("   A fails:", k, "|", a[k][:150])
