#!/bin/bash
# REMOVE WHEN: #10334 is verified on PR #10344's merge commit a945e0411e and commented.
cd "$(dirname "$0")"
for N in 2000000 4000000; do ./run.sh a945e0411e $N UNIQUE DEFAULT 200; done
echo PV10344-DONE
