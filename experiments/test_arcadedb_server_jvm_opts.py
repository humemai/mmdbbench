"""ArcadeDB server arms of the lane classes follow PROTOCOL section 7: no -Xms (only -Xmx from the cell's budget) and the image's collector default cleared,
so the served and the embedded arm run one JVM configuration (review #520). Read from the source text, so it needs no Docker."""
import pathlib

HERE = pathlib.Path(__file__).parent
FILES = ["table_lanes/table_engine_arcadedb_server.py", "graph_lanes/graph_engine_arcadedb.py", "time_series_lane/time_series_engines.py",
         "key_value_lane/key_value_engines.py", "lifecycle_lane/lifecycle_engines.py"]


def test_no_initial_heap_on_the_arcadedb_server_options():
    for f in FILES:
        for n, line in enumerate((HERE / f).read_text().splitlines(), 1):
            if "rootPassword" in line and "-Xmx" in line:
                assert "-Xms" not in line, f"{f}:{n} sets -Xms on an ArcadeDB server"


def test_the_image_collector_default_is_cleared():
    for f in FILES:
        assert "ARCADEDB_OPTS_GC" in (HERE / f).read_text(), f
