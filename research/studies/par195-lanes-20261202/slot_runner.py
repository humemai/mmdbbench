#!/usr/bin/env python3
"""slot_runner.py TREE LOCK RUNNER-ARGS...: one cell in one slot, through the frozen tree's runner.main().

The one change from `python3 runner.py`: the runner's one-per-host lock is replaced by the slot's own lock file, because pair_driver.py holds the
host's real lock for the whole claim and starts at most one runner per slot. The runner's orphan sweep leaves the other slot's containers alone: they
carry the pid of a live process whose command line contains `runner.py`, as this file's name does."""
import os
import sys

tree, lock = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
if os.environ.get("PAR_PIDFILE"):
    with open(os.environ["PAR_PIDFILE"], "w") as fh:
        fh.write(str(os.getpid()))
sys.argv = [os.path.join(tree, "runner.py")] + sys.argv[3:]
sys.path.insert(0, tree)
os.chdir(tree)
import runner  # noqa: E402

runner.lock_paths = lambda: [lock]
if __name__ == "__main__":
    sys.exit(runner.main())
