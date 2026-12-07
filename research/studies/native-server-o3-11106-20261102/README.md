<!-- REMOVE WHEN: the table is posted on ArcadeData/arcadedb#11106 and OPEN-ITEMS row 108 is closed. Prepared 2026-11-02 02:5x KST. Nothing here has run yet. -->
# native-server-o3-11106: the native SERVER image at -O3 vs -O2 (ArcadeData/arcadedb#11106, issue #11070)

**Question.** #11070 measured `-O3` against `-O2` on the embedded native library of the Python bindings (warm geomean 0.736, library 1.62x larger, image generation 1.45x longer). PR #11106 sets `-O3` for the native image that `native/pom.xml` builds, which is the SERVER binary of the native Docker image. We promised on #11070 and in the PR body to measure that server image before the maintainers merge: image size, image build time, startup to first query, and an HTTP query mix on pinned cores.

**Who it serves.** Users of `arcadedata/arcadedb:<v>-native` (server over HTTP); the size cost lands on every pull of that image.

## Arms (ratio = B / A; > 1 = -O3 worse; ops/s figures scored with `--higher-is-better`)

- **A** native server image built from `SHA_A` = 40ae8c6edf (ArcadeData/arcadedb main, the PR base; no `-O` flag, so GraalVM's default `-O2`). Tag `arcadedb:11106-o2-local`.
- **B** the same from `SHA_B` = 965186c68f (the PR head, `native.opt` = `-O3`). Tag `arcadedb:11106-o3-local`. The only diff to A is `native/pom.xml` and `docs/native-image.md`.
- Pins live in `version.conf` only. If the PR head moves with a change to `native/pom.xml`, re-pin `SHA_B`, rebuild B, delete `ab/` and re-run; a docs-only move needs nothing. Merges of main into the PR branch are not followed (aa6e15859b, 2026-11-02 03:1x KST, brought in #11105's CI fix and #11103): A and B stay exactly one pom change apart, which is the question.

## Builds (`build.sh A|B`, MEASURE-QUEUE lines `s11106-build-A/B`, untimed heavy, 20 GB container cap each)

- Upstream's own route: the builder image `arcadedb-native-builder:<pom pin>-amd64` (25.0.2, already on the laptop), the same `./mvnw -Pnative -pl :arcadedb-native -am -DskipTests -Dnative.static=true package` docker run as `native/scripts/build-native-docker.sh` step 2, then that script with `--skip-binary-build --no-e2e` to make the shipped scratch image. Default `-march` of the pom (x86-64-v3 on amd64, as the published image).
- Both arms alike, in native-image's CI mode as upstream CI builds: `--cpuset-cpus 8-15`, `-m 20g`, `-e CI=true`, no forced builder heap (native-image sizes it, about 75% of the container), `--parallelism=4`. Three A builds with a forced `-J-Xmx` (12g with 8 threads, 13g and 16g with 4) ran out of heap in [6/8] Compiling methods (`build-A/run1-oom.log`, `run2-oom-13g.log`, `run3-oom-16g.log`), while upstream's nightly CI build of the same image size (about 360k reachable methods) passes with 12.66 GB in CI mode (`$CI set to 'true'`, 4 threads, Peak RSS 15.63 GB, 10 min 22 s, run 41262174379). Peak RSS of both arms is reported on #11106.
- Image staging (2026-11-02 amendment): upstream's script step 3 needs `docker buildx` (the Dockerfile uses `COPY --chmod`), which this laptop lacks, so `stage.sh A|B` (MEASURE line `s11106-stage`) builds each image with the legacy builder `FROM` the published `arcadedata/arcadedb:26.11.1-SNAPSHOT-native-amd64` (pinned by id `388daa1895...`: same scratch layout, directories, CA bundle, user and entrypoint) with only the arm's binary and config copied over. Both arms share the base, so the A/B is fair; the image size is not meaningful (the base keeps its own binary in a lower layer), so `binary_mib` is the size figure. The first CI-mode A build itself succeeded (image generation 6 min 21 s, Peak RSS 14.55 GB) and failed only at staging.
- Each build refuses unless its log reports `optimization level: 2` (A) or `3` (B). `result.txt`: `build_wall_s` (whole Maven reactor + image), `image_generation_s` (native-image's own "Finished generating" time), `binary_mib`, `image_mib`, image id, binary sha256.
- The build times are ONE build per arm, run back to back in the same lane (A first, so B starts with a warm Maven repository; native-image's generation time is not affected by that). They are reported as single measurements, not as a ratio with an interval.

## Timed A/B (`run_ab.sh`, timed queue line `native-server-o3-11106-20261102 OUT=ab`)

- The harness of `../server-jvm-native-ab-20261022/` (laptop run, recall floor 0.70) with both arms native: `srvrun.py` differs from its source only in the docstring and the arm lines (`arms.txt` records the diff). Same workload and checks: container start to `/api/v1/ready`, `create database`, first `SELECT 1`, batch ingest (200,000 documents, 20,000 vertices + 100,000 edges), 20,000 SQL INSERT commands, lookups, aggregation, Cypher, 20,000 x 128-d vectors with top-10 search, and 1/4/8-client throughput; 9 CHECK ok lines per run.
- Fairness as in the source study: same cpuset (6,7), `-m 4g --memory-swap 4g`, client on cores 4,5, fresh container per run, identical request bodies from fixed seeds (cache in `$WORK/cache`), ABBA, round 0 dropped, rounds 0..12 then +2 while a figure has < 10 clean pairs (cap 20), `ab.py --noise`. No insub rounds. About 67 s per run, so about 45-60 min.
- Gate: the timed line is held by `skip/native-server-o3-11106-20261102@ab` until `smoke.sh` (MEASURE line `s11106-smoke`, NIGHT_DRY, cores 12-15) passes on the two built images and deletes the marker.

## What gets posted (one comment on #11106, whatever the result)

Build table (binary MiB, image MiB, image generation s, wall s, per arm) and the timed table from `ab/summary.txt` (medians per arm, ratio with 95% interval, clean pairs). Numbers checked with `tools/numcheck.py` against `build-*/result.txt` and `ab/summary.txt`. If the server gain is small or negative while the binary grows a lot, say so plainly and offer to keep `-O2` for the server (the property makes that a one-line change). End with an offer (re-run on another head or GraalVM version, arm64 on request).
