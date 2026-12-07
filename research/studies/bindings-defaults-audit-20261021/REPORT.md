# Bindings defaults audit (2026-10-21, agent report saved by the main session)

Probes: PyPI wheel 26.10.2, JPype 1.7.1, Corretto 25.0.4.1, jvector 4.0.1, cpuset 12,13, untimed; scripts in probes/. Repo state origin/main 782c50fa8c.

BROKEN
- B1 jackson-*.jar excluded (scripts/jar_exclusions.txt:24) while server mode ships GetOpenApiHandler: GET /api/v1/openapi.json -> 500 NoClassDefFoundError com/fasterxml/jackson/databind/Module. Excluded in 91ce3a9290 (2026-07-05, "embedded-unused"); server mode restored in 0f2b41f755 (2026-08-01) without re-gating the exclusions.

SHOULD
- S1 snappy excluded (:25): server CompressedBodyDecoder and PostPrometheusReadHandler reference it; unverified (probe hit 404 first).
- S2 polyglot engine enabled while the JS stack is excluded: "GraalPolyglotEngine: no languages found" warning at the first SQL command; DEFINE FUNCTION ... LANGUAGE js fails; WarnInterpreterOnly (jvm.py:590) dead; -Darcadedb.polyglotEngineEnabled=false removes the warning (verified).
- S3 SQL CREATE INDEX defaults (quantization NONE, addHierarchy false) differ from the helper's (INT8, true; core.py:1327,1335); vectors.md:326 says INT8 is the default: docs fix; best value NEEDS-AB.
- S4 logs and hs_err are cwd-relative (./log, jvm.py:611-616): every process creates ./log; a read-only cwd prints stack traces.
- S5 (low) commons-math3 excluded, jvector ScoreTracker$TwoPhaseTracker needs it; latent (engine passes threshold 0.0f).
- S6 (low) jpype1>=1.5.0 floor untested (check the dependency-floors CI job); Dockerfile.build uv pip (PR #392).
- S7 (low) XML entity limits off globally (jvm.py:549).

NEEDS-AB: CDS archive missing in the jlinked JRE (first-open latency, RSS); SQL-path vector defaults; GC choice, periodic uncommit, ExitOnOutOfMemoryError (fault probe; with the heap default #403).

OK: --add-modules=jdk.incubator.vector present, jvector uses PanamaVectorizationProvider (f32 species 256); PRODUCT works (3k and 20k vectors, 0 errors); compact headers, native access, add-opens; shutdown (sys.exit, Ctrl-C roll back and close; os._exit recovers via WAL); SIGTERM SIGSEGV known (jpype#1497, documented); embedded engine defaults; server mode binds loopback; threads/fds/tmp normal.
