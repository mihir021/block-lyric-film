#!/usr/bin/env bash
# Are all words of a scene readable? BLOCKLYRIC_PROJECT=<film> check.sh <scene>   (all scenes: film.py words)
cd "$(dirname "$0")/../.." || exit 1
: "${BLOCKLYRIC_PROJECT:?name the film}"
tools/blocklyric/shot.sh "$1" --check 2>&1 | grep -E "word|readable|rror|line [0-9]+, in"
