"""Rehearsal of a resumed chain, no network: a copy of a real run directory is continued against the stub model over the mock transport.
  PYAPI_RUN=<copy of the run directory> PYAPI_LEDGER=<copy of the ledger> PYAPI_AFTER_STAND_IN=1 python pyapi_resume_test.py MODEL WAVE [MAX_SAMPLE]
The copy is never the real run directory: the script refuses a directory that is not named run-resume-test."""
import argparse
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyapi_run as R  # noqa: E402


def main():
    if os.path.basename(R.RUN.rstrip("/")) != "run-resume-test":
        raise SystemExit("refuse: PYAPI_RUN must be a directory named run-resume-test")
    model, wave = sys.argv[1], sys.argv[2]
    max_sample = int(sys.argv[3]) if len(sys.argv) > 3 else None
    stub = R.Stub(R.RUN)
    ns = argparse.Namespace(model=model, wave=wave, cpus="12-15", dry_run=False, max_sample=max_sample, round=1)
    R.cmd_chain(ns, client=R.stub_client(stub), poll=0)
    scored = R.jsonl(R.P("scored.jsonl"))
    import collections
    print("scored attempts by round:", dict(sorted(collections.Counter(r["attempt"] for r in scored if r["model"] == model).items())))
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
