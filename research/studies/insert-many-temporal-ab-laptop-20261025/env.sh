# sourced by run_ab.sh / run_one.sh / prep.sh / probe.sh / dry.sh. REMOVE WHEN: the insert-many-temporal-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS.
# Two wheels, three arms each (A as shipped, B prototype, Z = A again). A tree = the unzipped wheel; B tree = a copy of it with the patched files of patches/ (prep.sh builds it and pins every hash).
BASE=$HOME/build-scratch/insert-many-temporal-ab
PYV=3.12
NP=2.5.4                                                   # numpy in the uv cache
JPYPE=1.7.1                                                # jpype1 in the uv cache (cp312); the JVM wheel needs >= 1.5.0
WHEEL_JVM=$HOME/build-scratch/wheel-main-78e97b1cff/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl   # main CI artifact of 78e97b1cff (2026-10-25)
SHA_JVM=88ace8b0953eb4dcaa6eb8f565449ef1798dd9050ef51fb64916f0b3411ae600
WHEEL_NATIVE=$HOME/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl   # the published native preview
SHA_NATIVE=b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6
# bridge-jar build for the JVM B arm (a Java change in DocumentBatcher.java): a JDK 25 javac (the wheel's classes are Java 25 class files)
JAVAC=$HOME/build-scratch/graalvm-dev-20261021/x/graalvm-community-25.5.5-dev+1.1/bin/javac
JARTOOL=$HOME/build-scratch/graalvm-dev-20261021/x/graalvm-community-25.5.5-dev+1.1/bin/jar
# heap: JVM -Xmx4g (as the profile study); native isolate -Xmx = 80% of RAM, no -Xms (GraalVM defaults written as flags, as native-commitsize)
JVM_ARGS="-Xmx4g"
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"
PROG=$H/temporal_ab.py
WORK=$BASE/work
tree_of() { echo "$BASE/x/$1-$2"; }                        # tree_of jvm|native A|B
# tree hashes (find . -type f, no .pyc, | sort | sha256sum | sha256sum); PIN=1 ./prep.sh prints them. A = the unzipped wheel, B = A + patches/ (+ the rebuilt bridge jar for jvm)
WANT_TREE_JVM_A=6d48f7827c58e948e635699372704cf6d30a3f7eee602eeffa04be7f4b2118b7
WANT_TREE_JVM_B=119ae58019657decc446231ff45839fef5e9f55899909d165b1c3fb97bc5f001
WANT_TREE_NATIVE_A=d30480214e486880b7cfdffab8d26e31dafce4262dcde2dc67e6d61531303b84
WANT_TREE_NATIVE_B=a23d84f29ed8b77b1ac88ab4a12a684b554d6f2485b4a28cfaee804624e7e6b0
