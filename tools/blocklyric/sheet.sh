#!/usr/bin/env bash
# Contact sheet from a folder of frames: sheet.sh <frames-dir> <out.jpg> [columns=6] [tile width=300]
set -euo pipefail
d="$1"; out="$2"; c="${3:-6}"; w="${4:-300}"
n=$(ls "$d"/*.jpg | wc -l); r=$(( (n + c - 1) / c ))
ffmpeg -nostdin -v error -y -pattern_type glob -i "$d/*.jpg" -vf "scale=$w:-2,tile=${c}x${r}:padding=3:color=white" -frames:v 1 -q:v 3 "$out" && echo "$out: $n frames, ${c}x${r}"
