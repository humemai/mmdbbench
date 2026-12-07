import runpy, sys
if sys.argv[1] == "minclean":
    runpy.run_path("$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/regression-sweep-888b83c926-laptop-20261027-full/score.py", run_name="__main__")
sys.exit(0)
