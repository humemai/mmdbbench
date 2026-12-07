#!/usr/bin/env bash
S=$(cd "$(dirname "$0")" && pwd)
trap 'rm -f "$HOME/build-scratch/.laptop-quiet"' EXIT
until grep -q ABCHAIN-E-DONE "$S/ab-chain-e.log" 2>/dev/null; do sleep 20; done
sleep 60; touch "$HOME/build-scratch/.laptop-quiet"
"$S/ab-bisect3.sh" > "$S/ab-bisect3.log" 2>&1
