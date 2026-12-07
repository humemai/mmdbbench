#!/usr/bin/env bash
until [ -e $BUILD_SCRATCH/native-lib/callbacks.done ]; do sleep 20; done
cat $BUILD_SCRATCH/native-lib/callbacks.done
