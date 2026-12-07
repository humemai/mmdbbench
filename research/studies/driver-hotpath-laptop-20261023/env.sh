# REMOVE WHEN: the driver-hotpath-laptop study (README.md in this folder) is reported or dropped.
# Pins for ArcadeData/arcadedb-drivers#109 re-measure: A = upstream main 179f674 (python/packages/driver, v0.3.0 + 13 commits), B = branch rebase-109 (db9b10a on 179f674).
IMG=arcadedata/arcadedb:26.10.2; IMG_ID=sha256:7a498ebbbb9a5f02f7d43487c13b6632f83eb7fff345968baf220ac9266fd791
NAME=drvhot-arcadedb; PORT=2680
WT_A=$HOME/build-scratch/drv109/wt-main/python/packages/driver; WT_B=$HOME/build-scratch/drv109/wt-branch/python/packages/driver
PYV=3.14; OPS=${OPS:-sql.read1,cy.read1,sql.update1}; CALLS=${CALLS:-2000}; WARM=${WARM:-500}
