"""Harness audit of a regression sweep: per set, compare the run headers (minus the engine stamp) and the answers of arm A (old) and B (new)."""
import re, sys, glob, os, collections

ab = sys.argv[1]
num = re.compile(r"\d+(\.\d+)?")
for d in sorted(glob.glob(os.path.join(ab, "*-jdk*"))):
    s = os.path.basename(d)
    hdr = collections.defaultdict(set)
    ans = collections.defaultdict(lambda: collections.defaultdict(set))
    stamps = collections.defaultdict(set)
    nruns = collections.Counter()
    for f in glob.glob(os.path.join(d, "*.txt")):
        arm = os.path.basename(f).split(".")[0]
        nruns[arm] += 1
        lines = open(f, errors="replace").read().splitlines()
        h = lines[0] if lines else ""
        m = re.search(r"buildNumber = (\w+)", h)
        stamps[arm].add(m.group(1)[:10] if m else "?")
        hdr[arm].add(re.sub(r"engine jar stamp: version = \S+ buildNumber = \w+ \| ", "", h))
        for ln in lines[1:]:
            if not ln.startswith("RESULT") and "answer" not in ln and "check" not in ln and "differs" not in ln and "expected" not in ln:
                continue
            # answer-bearing parts: 'answer X', 'check X ok', 'N counted', 'differs', '(expected N)'
            key = num.sub("<N>", ln.split(" median ")[0].split(" p50 ")[0].split(" in p50")[0])[:70]
            parts = re.findall(r"answer \S+|check \S+ \S+|\d+ counted|\d+ rows|expected \d+|differs|answers ok|ok$", ln)
            if parts:
                ans[key][arm].add(" ".join(parts))
    same_hdr = hdr["old"] == hdr["new"] and len(hdr["old"]) == 1
    print(f"== {s}: runs A={nruns['old']} B={nruns['new']} stamps A={sorted(stamps['old'])} B={sorted(stamps['new'])} header(minus stamp) identical across all runs: {same_hdr}")
    if not same_hdr:
        for arm in ("old", "new"):
            for x in sorted(hdr[arm]):
                print(f"   {arm}: {x[:300]}")
    diff = 0
    for key, by in ans.items():
        if by["old"] != by["new"] or len(by["old"]) > 1:
            diff += 1
            print(f"   ANSWER DIFF {key!r}: A={sorted(by['old'])[:3]} B={sorted(by['new'])[:3]}")
    print(f"   answer-bearing figures: {len(ans)}, differing or unstable: {diff}")
