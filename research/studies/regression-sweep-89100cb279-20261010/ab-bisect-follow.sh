#!/usr/bin/env bash
S=$(cd "$(dirname "$0")" && pwd)
trap 'rm -f "$HOME/build-scratch/.laptop-quiet"' EXIT
until grep -q ABCHAIN-D-DONE "$S/ab-chain-d.log" 2>/dev/null; do sleep 20; done
sleep 45; touch "$HOME/build-scratch/.laptop-quiet"
"$S/ab-bisect.sh" > "$S/ab-bisect.log" 2>&1
