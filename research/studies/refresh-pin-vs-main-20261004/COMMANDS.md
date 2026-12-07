# Exact commands (2026-10-04, laptop, in order)

Scratch root `S=~/build-scratch/refresh` (real disk). Notes dir `N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/refresh-pin-vs-main-20261004`. Repo HEAD `5a6db49afe`, tree clean, never modified.

## 1. Sources and jar directories

```sh
cd ~/repos/humemai/arcadedb-embedded-python
git archive HEAD bindings/python pom.xml | tar -x -C $S/src          # build source (both wheels)
git archive HEAD benchmarks/experiments | tar -x -C $S/exp           # lane code mounted at /work
# pin jars: the pinned upstream image's lib (86 jars, engine buildNumber 417314c18)
cid=$(docker create arcadedata/arcadedb@sha256:ccb0ad1f6e5298ee6b63e837b7da37b3c96da6e58b2179c2ad81644d3814cf44)
docker cp $cid:/home/arcadedb/lib/. $S/jars-pin-417314c18/ && docker rm $cid
# new jars: ~/build-scratch/jars-98a1fd8134 as provided (see PROOFS.md for its caveats)
```

## 2. Wheels (build.sh with an explicit jar dir; builds on cores 12-15)

`$S/shim/docker` wraps `docker build` with `--cpuset-cpus 12-15 --memory 6g --memory-swap 6g` and drops `--pull`.

```sh
cd $S/src/bindings/python
PATH=$S/shim:$PATH taskset -c 12-15 bash scripts/build.sh linux/amd64 3.12 $S/jars-pin-417314c18   # -> build-pin.log
mv dist/arcadedb_embedded-26.10.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl $S/wheels/pin/
PATH=$S/shim:$PATH taskset -c 12-15 bash scripts/build.sh linux/amd64 3.12 ~/build-scratch/jars-98a1fd8134   # -> build-new.log
mv dist/arcadedb_embedded-26.10.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl $S/wheels/new/
```

## 3. Arm images (same base, only the wheel differs)

```sh
docker tag sha256:e6c85a25a9b8d86574799acddfb931fb1612ca994a1d9fa63217c81c8f368fa6 refresh-arcadedb:base   # dbbench:arcadedb as of 2026-09-18
# $S/img-<arm>/Dockerfile: FROM refresh-arcadedb:base; pip install --no-deps --force-reinstall <wheel>; pip check
cp $S/wheels/pin/*.whl $S/img-pin/ && docker build --cpuset-cpus 12-15 --memory 4g --memory-swap 4g -t refresh-arcadedb:pin $S/img-pin
cp $S/wheels/new/*.whl $S/img-new/ && docker build --cpuset-cpus 12-15 --memory 4g --memory-swap 4g -t refresh-arcadedb:new $S/img-new
```

## 4. Engine proofs (the engine prints its own build)

```sh
docker run --rm --cpuset-cpus 12-15 -m 2g -e ARCADEDB_HEAP=1g -v $N/engine_proof.py:/proof.py:ro refresh-arcadedb:pin python /proof.py   # -> proof_pin.txt
docker run --rm --cpuset-cpus 12-15 -m 2g -e ARCADEDB_HEAP=1g -v $N/engine_proof.py:/proof.py:ro refresh-arcadedb:new python /proof.py   # -> proof_new.txt
```

## 5. Timed cells (cores 0-3 only)

```sh
cd $N
python3 -u refresh_ab.py --cells docs_oltp_sf0.01 --reps 1 --resume                     # check run, became rep 1
python3 -u refresh_ab.py --resume --reps 3 --cells docs_oltp_sf0.01,docs_oltp_sf0.1,graph_oltp_sf1,graph_oltp_micro,ts_native_ts100,...
# requeue.sh stopped that queue right after ts_native_ts100 new r1 (coordinator: documents analytics first) and relaunched:
python3 -u refresh_ab.py --resume --reps 3 --cells docs_olap_tpch1,ts_native_ts100,dense_fp32_tiny,dense_int8_tiny,sparse_int8_tiny,sparse_fp32_tiny,e2_hybrid_50k,graph_olap_sf1_gav,graph_olap_sf1_nogav
```

Then, after the coordinator's 15:16 and 06:19Z messages:

```sh
setsid nohup python3 -u side_sampler.py &      # side_env.jsonl: every 2 s load1, cpu0-3 scaling_cur_freq, ACPI profile,
                                               # container names, cpu0-3 busy jiffies + our cgroup usage_usec (from 06:18:23Z)
bash requeue2.sh   # restarted the driver after docs_olap_tpch1 new r2 so rows carry env_start/env_end
                   # (load1, cpu0-3 clock, containers, powerprofilesctl get) and each pass logs a PASS line
bash requeue3.sh   # restarted it again after docs_olap_tpch1 new r3 with the profile-aware resume
                   # (rows count as done only under the current profile; balanced runs get run ids *_balanced;
                   # the driver exits if the profile changes during a pass):
python3 -u refresh_ab.py --resume --reps 3 --cells docs_olap_tpch1,docs_oltp_sf0.1,graph_oltp_sf1,sparse_int8_tiny,sparse_fp32_tiny,ts_native_ts100,dense_fp32_tiny,dense_int8_tiny,e2_hybrid_50k,graph_olap_sf1_gav,graph_olap_sf1_nogav,docs_oltp_sf0.01,graph_oltp_micro
```

The profile switch (power-saver to balanced, done by the user) falls between side samples at 06:19:13.9Z and 06:19:15.96Z; `refresh_ab.row_profile()` classifies rows without their own snapshot by timestamp against `SWITCH_UTC = 2026-10-04T06:19:14`.

Each run is one container, exactly what `runner.run_cell()` launches for an embedded arm except the cpuset, the cap, the label, and the mount source:

```sh
docker run -d --label refresh-ab=1 --name rf-<arm>-<cell>-r<rep> \
  --cpuset-cpus 0-3 --memory 8g --memory-swap 8g \
  -e ARCADEDB_ENGINE_COMMIT=<arm's engine buildNumber> -e BENCH_DURABILITY=relaxed -e ARCADEDB_HEAP=4g \
  -e RUN_LABEL=rf_<cell>_<arm>_r<rep> -e BENCH_IMAGE=refresh-arcadedb:<arm> <cell env, e.g. -e BENCH_TPC_SF=1 -e BENCH_OLAP_ITER=5> \
  -v $S/exp/benchmarks/experiments:/work -w /work -v ~/bench-data:/data:ro \
  refresh-arcadedb:<arm> python <lane>.py --backend <backend> --workload <wl> --scale <scale> --out /work/results/raw/rf_<cell>_<arm>_r<rep>.json
# overlay cells instead: -e BENCH_MP_BACKEND=<backend> -e BENCH_MP_SCALE=tiny -e PROBE_OUT=/work/results/mp/<run_id>.json ... python -u sparse_multipass_driver.py
```

Per-cell env and scale are in `refresh_ab.py` CELLS. Peak anon memory is sampled from `/sys/fs/cgroup/system.slice/docker-<id>.scope/memory.stat` every 0.25 s.

## 6. Published gaps and tables

```sh
cd ~/repos/humemai/arcadedb-embedded-python/benchmarks/experiments
python3 memo_bottlenecks.py --triage                                     # stock: LIVE September page, scales pooled -> triage_full.txt (all 55 rows)
python3 $N/triage_by_scale_full.py results/web_benchmarks_next.json > $N/triage_oct_by_scale.json   # October pin 417314c18, per scale
cd $N && python3 analyze.py > tables.md                                  # also writes verdicts.json
```
