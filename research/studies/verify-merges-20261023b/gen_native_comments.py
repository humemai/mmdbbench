# REMOVE WHEN: see mvn_job.sh. Writes comment-10630.md and comment-10624.md from logs/ (run by native_finish2.sh after score.py).
import re, os, json, glob, hashlib, subprocess
N = os.path.dirname(os.path.abspath(__file__)); L = N + "/logs"; R = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python")
rd = lambda p: open(p, errors="replace").read() if os.path.exists(p) else ""
def doc(tag):
    p = f"{L}/openapi-{tag}.json"
    if not os.path.exists(p): return None
    raw = open(p, "rb").read(); hd = rd(p[:-5] + ".hdr").splitlines()[:1]
    try: d = json.loads(raw)
    except Exception: return dict(tag=tag, status=hd, size=len(raw), paths=None, ops=None, sha=None)
    P = d.get("paths", {}); ops = sum(1 for v in P.values() for k in v if k in ("get", "put", "post", "delete", "patch", "head", "options"))
    return dict(tag=tag, status=hd[0] if hd else "?", size=len(raw), paths=len(P), ops=ops, sha=hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16])
D = {t: doc(t) for t in ("merge-native", "merge-jvm21", "merge-jvm25", "parent-jvm21", "before-native-snapshot", "before-native-26.10.2")}
row = lambda t: "n/a (not run)" if not D[t] else f"{D[t]['size']} bytes, {D[t]['paths']} paths, {D[t]['ops']} operations, sha256[:16] {D[t]['sha']}"
img = rd(L + "/native-image-info.txt").strip(); pom = subprocess.run(["git", "-C", R, "show", "a9d0dd382e:native/pom.xml"], capture_output=True, text=True).stdout
march = sorted(set(re.findall(r"-march=[\w.-]+", rd(L + "/native-build.log"))))
same = D["merge-native"] and D["merge-jvm21"] and D["merge-native"]["sha"] == D["merge-jvm21"]["sha"]
c = f"""Verified on a single native image built from `a9d0dd382e` (contains `486af00a9f`), GraalVM CE per the pom, through the merge's own `native/scripts/build-native-docker.sh`, run in docker; compared with the JVM server distribution of `486af00a9f` (JDK 21 and 25) and with the released 26.10.2 and 26.11.1-SNAPSHOT native images (the "before").
- `GET /api/v1/openapi.json`, normalized JSON (sorted keys): native from the merge: {row('merge-native')}; JVM server JDK 21: {row('merge-jvm21')}; JDK 25: {row('merge-jvm25')}; JVM parent `04cfdd9693`: {row('parent-jvm21')}. Native equals JVM: {same}.
- Before: 26.10.2-native: {row('before-native-26.10.2')}; 26.11.1-SNAPSHOT-native: {row('before-native-snapshot')}.
- Not run here: the PR's `exercise.sh` addition and the JVM unit test beyond the module build (see SCORE.md for `Issue10573OpenApiNativeReflectionTest` on JDK 21 and 25).
"""
open(N + "/comment-10630.md", "w").write(c)
c = f"""Verified on the image built from `a9d0dd382e` (same build as #10630).
- The pom of the merge: `native.march` {re.findall(r'<native.march>([^<]*)</native.march>', pom)} (amd64 profile pins the value), build arg `-march=${{native.march}}`. The native-image command line of the build (from the Maven log) contains: {march}.
- Image: {img or 'not built'}. It started and served `GET /api/v1/openapi.json` (see #10630 line). Untimed: no claim on what the baseline costs or gains; the compatibility-versus-v3 timing study is separate.
"""
open(N + "/comment-10624.md", "w").write(c)
