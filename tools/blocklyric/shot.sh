#!/usr/bin/env bash
# Render frames of one place in the background Blender. Only one Blender runs at a time (BLOCKLYRIC_SLOTS=2 allows two),
# others wait their turn. Usage: shot.sh <place> [render.py options]
# This is also somebody's daily computer: lowest priority and half the processor (BLOCKLYRIC_THREADS=8 for all).
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
export BLOCKLYRIC_LOCKS="${BLOCKLYRIC_LOCKS:-/tmp/blocklyric-$(id -u)}"
mkdir -p "$BLOCKLYRIC_LOCKS"
run() { nice -n 19 ionice -c 3 blender -b -t "${BLOCKLYRIC_THREADS:-4}" --factory-startup --python-exit-code 3 --python "$here/render.py" -- "$@" 2>&1 | grep -vE "^(Blender|Read|Saved|Fra:|Info|Time:| Time:|$)| Saved: |Blender quit|DeprecationWarning"; return "${PIPESTATUS[0]}"; }
[[ " $* " == *" --polite "* ]] && { run "$@"; exit $?; }              # the long final render needs no slot, it gives way instead
if [ "${BLOCKLYRIC_SLOTS:-1}" = 2 ]; then
  for slot in 1 2 1 2 1 2 1 2; do
    exec 9>"$BLOCKLYRIC_LOCKS/slot$slot.lock"
    if flock -w "$([ "$slot" = 1 ] && echo 1 || echo 55)" 9; then run "$@"; exit $?; fi
  done
else
  exec 9>"$BLOCKLYRIC_LOCKS/slot1.lock"
  if flock -w 480 9; then run "$@"; exit $?; fi
fi
echo "shot.sh: the render slot stayed busy, try again shortly" >&2; exit 75
