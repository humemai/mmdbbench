"""lane_wrap.py <experiments_dir> <runner args...>: run the real runner.py from that checkout, replacing only the
surrealdb_graph_server server_image with $SURREAL_IMAGE when it is set. Nothing in the checkout is edited."""
import os, sys
exp = sys.argv[1]
os.chdir(exp)
sys.path.insert(0, exp)
import runner
img = os.environ.get("SURREAL_IMAGE")
if img:
    runner.BACKENDS["surrealdb_graph_server"]["server_image"] = img
sys.argv = ["runner.py"] + sys.argv[2:]
runner.main()
