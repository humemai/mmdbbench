# sourced by run_ab.sh / run_one.sh / prep.sh. REMOVE WHEN: the bulk-delete-reuse-10709-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb#10709 and folded into DECISIONS.
# TWO wheel families, never mixed in one figure: WL=native (dist arcadedb, the GraalVM native-image library, no JVM) and WL=jvm (dist arcadedb-jvm, JPype, bundled JDK 25, G1). Both are the merged-main pair of ArcadeData/arcadedb-python head e60a748617
# (2026-10-25 22:00 UTC; CI runs JVM 40238118924, native 40238118922, success; version 26.11.1.dev0), downloaded and hashed in ~/build-scratch/merged-wheels-e60a748617/. prep.sh keeps a private copy in $BASE/wheels.
# Both import as `arcadedb`, so each run puts ONE wheel tree on PYTHONPATH. The arms of a family differ only in what the churn workload does between the delete and the reload (churn_ab.py).
BASE=$HOME/build-scratch/bulk-delete-reuse-10709
MERGED=$HOME/build-scratch/merged-wheels-e60a748617
WORK=${WORK:-$BASE/work}
WHEELS="native jvm"
WHEEL_NAME_JVM=arcadedb_jvm-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl
WHEEL_NAME_NATIVE=arcadedb-26.11.1.dev0-py3-none-manylinux_2_34_x86_64.whl
WHEEL_FILE_JVM=$BASE/wheels/jvm/$WHEEL_NAME_JVM;          SRC_JVM=$MERGED/jvm/$WHEEL_NAME_JVM
WHEEL_FILE_NATIVE=$BASE/wheels/native/$WHEEL_NAME_NATIVE; SRC_NATIVE=$MERGED/native/$WHEEL_NAME_NATIVE
SHA_JVM=f4cd183562950a61725aa066412218bdccb10639e57d147556c227ac5be7f568
SHA_NATIVE=34110a839cff6f5fce4e5cad1465c5ce1b921ffe6e94657cfa6691ad63b7ec25
TREE_JVM=$BASE/x/jvm;       TREE_SHA_JVM=84698f66f9f5b02d6ab5eb01014da90db52feb8ca98f9e0c4196601fede5f31c       # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE_NATIVE=$BASE/x/native; TREE_SHA_NATIVE=eb75c557e311111d58779e456bdf635377f130928e0c8a7fbc7c4eb68159b078
PYV=3.12
NP=2.5.4                                                  # numpy and JPype are in the uv cache (every study of this laptop runs uv --offline)
JP=1.7.1
# JVM heap = the BINDINGS' DEFAULT, no heap flag: arcadedb/jvm.py adds -XX:MaxRAMPercentage=50 when nothing sets a maximum (50% of the RAM the JVM sees, about 15.2 GiB of this laptop's 30.4 GiB), no -Xms, JVM default GC (G1 on 2 cores, >= 2 GB).
JVM_HEAP_NOTE="jvm: bindings default -XX:MaxRAMPercentage=50 of the RAM the JVM sees, no -Xms, G1 (no heap flag passed)"
# NATIVE heap = the wheel's default written as an explicit flag: arcadedb/_native/lib.py adds -XX:MaximumHeapSizePercent=50 (HEAP_PERCENT = 50) of the memory the isolate sees when no -Xmx / -XX:MaximumHeapSizePercent / -XX:MaxRAM is given,
# so a run under quiet_build's systemd scope (memory limit read as the machine's RAM) and a run from the night queue would differ. The equal explicit flag is 50% of MemTotal, no -Xms (same value as the default on this machine).
# NATIVE_XMX_MB overrides it in DRY RUNS only (run_one.sh refuses it on cores 6,7).
NATIVE_XMX_MB=${NATIVE_XMX_MB:-$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)}
NATIVE_HEAP_NOTE="native: wheel default MaximumHeapSizePercent=50 written as -Xmx${NATIVE_XMX_MB}m (50% of MemTotal), no -Xms"
PROG=$H/churn_ab.py
