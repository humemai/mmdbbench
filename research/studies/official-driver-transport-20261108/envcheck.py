"""REMOVE WHEN: the study (README.md here) is reported or dropped. envcheck.py ARM WANT_INIT_SHA|- : run inside the arm's own environment (uvrun.sh): prints one `ENV {json}` line and exits 1 when the installed arcadedb driver is not the one the
arm is pinned to. Witness 1: sha256 of the installed arcadedb_driver/__init__.py (a different file in the X wheel and in the T wheel, although both say version 0.4.0). Witness 2: the `transport` parameter of
ArcadeDBServer.__init__ (only the prototype has it). Witness 3: direct_url.json, the path the wheel was installed from. Arm L has no driver at all."""
import hashlib
import importlib.metadata as md
import inspect
import json
import sys

arm, want = sys.argv[1], sys.argv[2]
rec = {"arm": arm, "python": sys.version.split()[0]}
try:
    import arcadedb_driver as ad
    rec["driver_version"] = md.version("arcadedb-driver")
    rec["init_sha"] = hashlib.sha256(open(ad.__file__, "rb").read()).hexdigest()
    rec["option_in_signature"] = "transport" in inspect.signature(ad.ArcadeDBServer.__init__).parameters
    du = md.distribution("arcadedb-driver").read_text("direct_url.json")
    rec["direct_url"] = json.loads(du).get("url") if du else None
except ImportError:
    rec["driver_version"] = None
rec["httpx"] = md.version("httpx")
ok = (want == "-" and rec["driver_version"] is None) or (
    want != "-" and rec.get("init_sha") == want and rec["driver_version"] == "0.4.0" and rec["option_in_signature"] == (arm == "T"))
rec["ok"] = ok
print("ENV " + json.dumps(rec))
sys.exit(0 if ok else 1)
