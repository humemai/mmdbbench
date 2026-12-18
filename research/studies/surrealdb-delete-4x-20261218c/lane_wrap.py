"""lane_wrap.py <experiments_dir> <runner args...>: run the real runner.py of that checkout, replacing only the surrealdb_graph_server server_image with $SURREAL_IMAGE
and its client image with $CLIENT_IMAGE when they are set. Nothing in the checkout is edited. (From the 3.3.4 study of 2026-10-23, humemai/arcadedb-embedded-python#483.)"""

import os
import sys

exp = os.path.abspath(sys.argv[1])  # before the chdir
os.chdir(exp)
sys.path.insert(0, exp)
import runner  # noqa: E402

img = os.environ.get("SURREAL_IMAGE")
if img:
    runner.BACKENDS["surrealdb_graph_server"]["server_image"] = img
client = os.environ.get("CLIENT_IMAGE")
if client:
    runner.BACKENDS["surrealdb_graph_server"]["image"] = client
sys.argv = ["runner.py"] + sys.argv[2:]
runner.main()
