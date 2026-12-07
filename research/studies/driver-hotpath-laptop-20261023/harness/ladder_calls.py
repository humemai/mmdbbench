# deterministic companion to the ladders: Python function calls per request (cProfile ncalls / N) for each arm of ladder2 (counts do not move with machine load)
import re, sys, os, cProfile, pstats
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ladder2.py")).read()
src = src.split("names = list(arms)")[0] + "names = list(arms)\n"
g = {"__name__": "ladder_calls", "__file__": os.path.join(os.path.dirname(os.path.abspath(__file__)), "ladder2.py")}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(compile(src, "ladder2.py", "exec"), g)
arms = g["arms"]; N = 1000
print("| arm | function calls per request (cProfile, incl. builtins) |"); print("|---|---|")
for n, f in arms.items():
    for i in range(200): f(i)
    pr = cProfile.Profile(); pr.enable()
    for i in range(N): f(300 + i)
    pr.disable()
    st = pstats.Stats(pr)
    print("| %s | %.0f |" % (n, sum(v[1] for v in st.stats.values()) / N))
