# every sendto payload of the probe (request head and body), shipped vs branch, in order, session id normalised. usage: wire_compare.py TRACE_A TRACE_B
import re, sys
def sends(path):
    out = []
    for l in open(path):
        m = re.search(r'sendto\(\d+, "(.*)", (\d+), ', l)
        if m: out.append(re.sub(r"AS-[0-9a-f-]+", "AS-<session>", m.group(1)))
    return out
a, b = sends(sys.argv[1]), sends(sys.argv[2])
same = [x == y for x, y in zip(a, b)]
print("sendto payloads (head and body of every request): shipped %d, branch %d; identical in order: %d of %d" % (len(a), len(b), sum(same), len(same)))
for x, y, s in zip(a, b, same):
    if not s: print("DIFF\n", x, "\n", y)
