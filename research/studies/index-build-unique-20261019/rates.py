# REMOVE WHEN: the unique-string-key CREATE INDEX slowdown (2026-10-19) is filed or dropped. python3 rates.py <ts.out> <N>: instantaneous rate at 10/50/90%.
import sys
try:
    pass
except: pass
n=int(sys.argv[2]); pts=[(float(l.split()[1]),int(l.split()[2])) for l in open(sys.argv[1]) if l.startswith("P ")]
def rate(frac):
    if not pts: return 0
    tgt=n*frac; i=min(range(len(pts)),key=lambda k:abs(pts[k][1]-tgt)); j=max(0,i-5); k=min(len(pts)-1,i+5)
    return (pts[k][1]-pts[j][1])/(pts[k][0]-pts[j][0]) if k>j else 0
print(" ".join(f"{int(f*100)}%={rate(f):.0f}/s" for f in (0.1,0.5,0.9)), [l.strip() for l in open(sys.argv[1]) if "BUILD_MS" in l])
