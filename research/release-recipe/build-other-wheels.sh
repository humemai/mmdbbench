#!/bin/bash
# local wheels for the other Python versions (Linux x86_64), same shim as the cp312 build
R=$BUILD_SCRATCH/release-rehearsal-26101
cd $R/repo/bindings/python || exit 1
for py in 3.14 3.10 3.11 3.13; do
  CI=1 PATH=$R/shim:$PATH taskset -c 4-5 ./scripts/build.sh linux/amd64 $py > $R/logs/build-$py.log 2>&1
  echo "py $py exit=$?" >> $R/logs/build-others.status
done
echo done >> $R/logs/build-others.status
