# native-preview CI (workflow design and dry run), 2026-10-22

Workflow: `.github/workflows/native-preview.yml` on branch `native-preview` of humemai/arcadedb-embedded-python (NOT on main; no merge).
Branch head at the time of writing: 9d619cdcd4 (fork tae898/arcadedb native-preview 3392089e19 + workflow commits 813a7b4a76, 768819e985, 9d619cdcd4).

## Design
- Triggers: tag push `native-v*` (build + test + publish); push to branch `native-preview` and `workflow_dispatch` (build + test only). The publish job has
  `if: push && ref startsWith refs/tags/native-v`, so a dry run can never publish. GitHub offers `workflow_dispatch` only for a workflow file on the default
  branch (`gh workflow run ... --ref native-preview` returns HTTP 404 while the file is not on main), so the branch push is the dry-run path.
- Version: tag `native-v<PEP 440 version>`; owner convention A.B.C.devN -> A.B.C -> A.B.C.postN, devN from 0, postN from 1 (first: 26.10.2.dev0, tag native-v26.10.2.dev0). Dry runs use
  the dispatch input, default 26.10.2.dev0. The engine version is the leading release segment (26.10.2), passed to preview-build.sh as ARCADEDB_ENGINE_VERSION.
  The tag must be in canonical PEP 440 form (gate), and the wheel's name and version must equal it.
- build job (ubuntu-latest, 75 min): GraalVM CE 25.4.4.1.1 from the official graalvm-ce-builds release `graal-25.4.4.1.1` (asset
  graalvm-community-jdk-25i4-25.0.4.1.1_linux-x64_bin.tar.gz, sha256 05ccbbe783210b6886ff7b08fcd0b061c5dce4852b05db87284fc0e24abb08e2 = the release digest
  and the checksum of the laptop copy), 8 GB swap, then `native-spike/scripts/preview-build.sh` itself (-march=compatibility, -J-Xmx12g, -H:-VectorAPISupport,
  fastops.mode 1, Maven Central release jars) inside `quay.io/pypa/manylinux_2_34_x86_64` (glibc 2.34). Gates: highest GLIBC_ symbol of both libraries <= 2.34;
  build_wheel.py; `auditwheel show` must say "consistent with ... manylinux_2_34_x86_64" and contain no "instruction set"/x86_64_v* text; `twine check --strict`;
  wheel name/version/tag equal the request. Artifacts: `native-wheel` (the wheel), `native-build-record` (auditwheel.txt, sha256s, build.log tail).
- test job (ubuntu-latest, 120 min): fresh runner, downloads the wheel, `uv run --no-project --python 3.12 --with <wheel> --with pytest ... python
  bindings/python/native-wheel/parity/parity_wheel.py ...` (same dependency set as chain3.sh; the harness and its alias shim now live in the repo under
  `bindings/python/native-wheel/parity/`, black-formatted copies of this folder's parity_wheel.py and alias/sitecustomize.py). Gate on the TSV: no file with a
  status (TIMEOUT/CRASH/BADXML), failed = 0, error = 0, passed > 0. Artifact `native-parity` (TSV, run log, junit XML). The gate does not demand a pass floor
  nor a NOTYET ceiling; tighten it once a green baseline exists (reference parity-native-8: 912 passed, 19 NOTYET, 161 na_jvm, 4 skipped).
- publish job: needs build+test, tags only, `environment: pypi-native` (allows native-v* tags only), job-level `permissions: id-token: write`, downloads
  `native-wheel`, checks the file name equals the tag version, `pypa/gh-action-pypi-publish@dc37677b2e1c63e2034f94d8a5b11f265b73ba33 # v1.14.2`. No token.
- Concurrency `native-preview-${{ github.ref }}`; cancel-in-progress for everything except tag runs.
- Linted with `uvx --from actionlint-py --with shellcheck-py actionlint` (1.7.12, shellcheck active): clean.
- Known risks of the first run (not testable locally): the manylinux container needs `zlib-devel`/`unzip` (installed with dnf), Maven wrapper download inside the
  container, 12 GB heap on a 16 GB runner (swap added), parity wall time on 4 cores (per-file cap 900 s), tests that need services (redis/neo4j/postgres) follow
  whatever the suite does without them.

## Publish
Review the parity result, then from a clone with the commit to release checked out (the workflow file must be in that commit):
`git tag native-v26.10.2.dev0 <sha> && git push origin native-v26.10.2.dev0`.
The first upload creates the project through the pending trusted publisher.

## Dry run (run 39729079468, push of 9d619cdcd4, 2026-10-22)
https://github.com/humemai/arcadedb-embedded-python/actions/runs/39729079468 -- conclusion: failure (test-job gate), publish skipped as designed.
- build job: success, 8 min total (image "Finished generating libarcadedb in 6m 7s" on the 4-core runner, in the manylinux_2_34 container).
  libarcadedb.so highest GLIBC_2.34, libjvector-x86_64.so GLIBC_2.14; `auditwheel show`: consistent with manylinux_2_34_x86_64, no ISA text;
  `twine check --strict` PASSED; wheel arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl; version gate passed.
- test job: parity suite ran against the installed wheel (WHEEL CHECK 26.10.2.dev1, engine 26.10.2, SOURCE_COMMIT 9d619cdcd4), 2 min of suite time:
  passed 938, failed 28, error 1, notyet 26, na_jvm 154, skipped 3, no timeout. The gate failed on failed+error > 0 (correct behaviour).
- the 29 non-passing tests, by cause (first look, from the junit logs in artifact native-parity):
  - test_bridge_fixes (3 fail) and test_server_wire_protocols (1 fail): "No JAR files found in .../arcadedb_native/jars", i.e. tests that start a JVM-path
    subprocess; likely JVM-only tests missing from NATIVE_NOT_APPLICABLE or tests needing the jars the native wheel does not ship.
  - test_sigint (3 fail): the child process prints nothing ("READY" not in ''); same JVM-path subprocess family.
  - test_dataframe_ingest (20 fail): "DID NOT RAISE TypeError", regex mismatch, "Cannot create a document" for vertices; a real behaviour difference of the
    native path or a newer pandas/polars/pyarrow than the laptop's; compare with the laptop wheel run (chain3 / parity-wheel.tsv after the library fix).
  - test_docs_examples (1 fail): installation snippet fails; test_equivalence_ladybug (1 error): `ladybug` is not installed (add it to the --with list if the
    laptop run had it).
  The source-tree reference (parity-native-8) had 912 passed, 0 failed, 0 error; the laptop wheel parity after the library fix is the number to compare with.
- artifacts of the run: native-wheel, native-build-record, native-parity (copied to scratchpad ci39729079468/parity, not to git).
