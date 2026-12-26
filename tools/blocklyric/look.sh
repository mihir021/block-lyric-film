#!/usr/bin/env bash
# Quick look at a scene: BLOCKLYRIC_PROJECT=<film> look.sh <scene> <new name> <frames 1,2,3> [size] [columns] [tile width] [log lines]
# -> projects/<film>/build/test/<name>/ and <name>.jpg (a new name for every test)
cd "$(dirname "$0")/../.." || exit 1
: "${BLOCKLYRIC_PROJECT:?name the film}"
o=projects/$BLOCKLYRIC_PROJECT/build/test/$2
tools/blocklyric/shot.sh "$1" --frames "$3" --size "${4:-360}" --samples 6 --out "$o" --force 2>&1 | grep -vE "^  +[0-9]+- *[0-9]+ " | tail -"${7:-14}"
.venv/bin/python -I tools/blocklyric/peek.py "$o" "$o.jpg" all "${5:-8}" "${6:-230}"
