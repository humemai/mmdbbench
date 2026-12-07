# phase 6 wrapper around vector_check.py: runs it, then prints the image's exec step timers and (if ARCADEDB_NATIVE_SAMPLE is set) its stack-sample counts.
import json, os, runpy, sys
orig = os._exit
def ex(code):
    try:
        from arcadedb_embedded._native import lib
        if lib.loaded():
            print("DIAG_TIMERS", json.dumps(lib.diag().get("exec_timers_ns")), flush=True)
            if os.environ.get("ARCADEDB_NATIVE_SAMPLE"):
                print("SAMPLES", lib.call("arcadedb_n_sample_dump"), flush=True)
    except Exception as e:  # pragma: no cover
        print("DIAG_ERR", e, flush=True)
    orig(code)
os._exit = ex
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vector_check.py"), run_name="__main__")
