#!/usr/bin/env bash
S=$(cd "$(dirname "$0")" && pwd)
trap 'rm -f "$HOME/build-scratch/.laptop-quiet"' EXIT
until grep -q ABBISECT-DONE "$S/ab-bisect.log" 2>/dev/null; do sleep 20; done
sleep 60; touch "$HOME/build-scratch/.laptop-quiet"
"$S/ab-bisect2.sh" > "$S/ab-bisect2.log" 2>&1
"$S/ab-chain-e.sh" > "$S/ab-chain-e.log" 2>&1
