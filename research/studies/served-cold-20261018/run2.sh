#!/bin/sh
S=/tmp/claude-1000/-home-tk-repos-humemai/444f03a5-2936-4d8a-af44-33d62a815481/scratchpad
D=$(dirname $0)
REL=arcadedata/arcadedb:26.10.2; SNAP=arcadedb-snap:sweep-a759246daa-ci
CDS="-XX:SharedArchiveFile=/arch/app.jsa -XX:+AutoCreateSharedArchive"
mkdir -p $S/arch-rel $S/arch-snap; rm -f $S/arch-rel/* $S/arch-snap/*
for i in 1 2 3 4 5; do
 python3 $D/driver.py run $REL rel-w w $S/data-rel $S/runs 1 ""
 python3 $D/driver.py run $SNAP snap-w w $S/data-snap $S/runs 1 ""
done
SCOLD_ARCH=$S/arch-rel python3 $D/driver.py run $REL rel-cds-train q $S/data-rel $S/runs 1 "$CDS"
SCOLD_ARCH=$S/arch-snap python3 $D/driver.py run $SNAP snap-cds-train q $S/data-snap $S/runs 1 "$CDS"
for i in 1 2 3 4 5; do
 SCOLD_ARCH=$S/arch-rel python3 $D/driver.py run $REL rel-cds q $S/data-rel $S/runs 1 "$CDS"
 SCOLD_ARCH=$S/arch-snap python3 $D/driver.py run $SNAP snap-cds q $S/data-snap $S/runs 1 "$CDS"
done
for i in 0 1 2; do
 python3 $D/driver.py run $SNAP snap-jfr$i q $S/data-snap $S/runs-jfr 1 "" --jfr
done
echo ALLDONE2
