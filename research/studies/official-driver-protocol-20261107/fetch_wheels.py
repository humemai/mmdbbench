"""fetch_wheels.py WHEELDIR 'PROJECT VERSION FILENAME SHA256' ...: download each wheel from the PyPI JSON API's own URL and refuse any file whose sha256 differs from the pin."""
import hashlib
import json
import os
import sys
import urllib.request

d = sys.argv[1]
for spec in sys.argv[2:]:
    project, version, filename, want = spec.split()
    dest = os.path.join(d, filename)
    if os.path.exists(dest) and hashlib.sha256(open(dest, "rb").read()).hexdigest() == want:
        print("have", filename)
        continue
    meta = json.load(urllib.request.urlopen("https://pypi.org/pypi/%s/%s/json" % (project, version)))
    files = [f for f in meta["urls"] if f["filename"] == filename]
    if not files:
        raise SystemExit("PyPI has no file %s for %s %s" % (filename, project, version))
    if files[0]["digests"]["sha256"] != want:
        raise SystemExit("PyPI serves another sha256 for %s: %s (pin %s)" % (filename, files[0]["digests"]["sha256"], want))
    body = urllib.request.urlopen(files[0]["url"]).read()
    got = hashlib.sha256(body).hexdigest()
    if got != want:
        raise SystemExit("downloaded %s has sha256 %s, pin %s" % (filename, got, want))
    with open(dest + ".part", "wb") as f:
        f.write(body)
    os.replace(dest + ".part", dest)
    print("fetched", filename, got)
