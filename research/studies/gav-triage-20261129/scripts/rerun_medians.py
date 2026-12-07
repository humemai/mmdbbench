"""rerun_medians.py: arm medians (rounds 1..11) of the three sweep plan-cache figures in the rerun, and slow-mode runs in the second database."""
import re, statistics as st
for arm in ("old", "new"):
    early, late = {}, {}
    for k in range(12):
        t = open(f"rerun-gavplancache-jdk25/{arm}.{k}.orig").read()
        l = [[float(x) for x in m.split()] for m in re.findall(r"after READY again: ([\d ]+) ms", t)]
        early[k], late[k] = l
    r = range(1, 12)
    print(arm, "early run1", st.median(early[k][0] for k in r), "| late run2", st.median(late[k][1] for k in r), "| late run5", st.median(late[k][4] for k in r),
          "| rounds 0..11 with median(late runs 2..6) >= 42 ms:", [k for k in range(12) if st.median(late[k][1:]) >= 42])
