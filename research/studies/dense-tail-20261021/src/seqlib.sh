# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# Sourced inside the container by seq_*.sh: /work = databases, /out = results, /data = dense1m, /classes, /alib = engine jars.
L=${L:-main}; O=/out/$L; mkdir -p $O
JV() { java -Xmx4g -Xms2g -XX:FlightRecorderOptions:stackdepth=64 "$@"; }
BASE=(--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/classes:/alib/*")
say() { echo "== $* $(date +%T) $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) MB avail" >> $O/run.log; }
evict() { sync; for f in /work/$1/*; do [ -f "$f" ] && dd of="$f" oflag=nocache conv=notrunc,fdatasync count=0 2>/dev/null; done; }
# step NAME DB EVICT(1|0) "jvm opts" -- main-class args...
step() { local name=$1 db=$2 ev=$3 opts=$4; shift 5; say $name; [ "$ev" = 1 ] && evict $db
  JV -Dout=$O $opts "${BASE[@]}" "$@" > $O/$name.log 2>&1; }
