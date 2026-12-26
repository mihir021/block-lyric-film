#!/usr/bin/env bash
# Can this computer make a block-world lyric film?  bash tools/blocklyric/setup_check.sh      Installs and changes nothing.
cd "$(dirname "$0")/../.." || exit 1
bad=0
ok() { printf '  ok       %-16s %s\n' "$1" "$2"; }
no() { printf '  MISSING  %-16s %s\n' "$1" "$2"; bad=1; }
hint() { printf '  note     %-16s %s\n' "$1" "$2"; }
if command -v blender >/dev/null; then
  v=$(blender --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
  [ "${v%%.*}" -ge 5 ] 2>/dev/null && ok blender "$v" || no blender "found $v, needs 5.3 (blender.org/download, unpack, put it in the PATH)"
else no blender "5.3 from blender.org/download, unpack, put it in the PATH"; fi
for t in ffmpeg ffprobe; do command -v $t >/dev/null && ok $t "$($t -version | head -1 | cut -d' ' -f3)" || no $t "install ffmpeg with your package manager"; done
command -v flock >/dev/null && ok flock "queue for one Blender" || no flock "part of util-linux (macOS: brew install flock)"
if [ -x .venv/bin/python ]; then
  .venv/bin/python -I - <<'PY' || bad=1
import importlib, sys
need = {"numpy": "numpy", "scipy": "scipy", "cv2": "opencv-python", "soundfile": "soundfile", "librosa": "librosa", "faster_whisper": "faster-whisper"}
gone = []
for m, pip in need.items():
    try:
        print(f"  ok       {pip:<16} {getattr(importlib.import_module(m), '__version__', '')}")
    except Exception:
        gone.append(pip)
if gone:
    print("  MISSING  python packages  .venv/bin/python -m pip install " + " ".join(gone) + "   (or: uv pip install --python .venv/bin/python ...)")
sys.exit(bool(gone))
PY
else no .venv "python3.11 -m venv .venv && .venv/bin/python -m pip install numpy scipy opencv-python soundfile librosa faster-whisper"; fi
if ls -d "${HF_HOME:-$HOME/.cache/huggingface}"/hub/models--*whisper* >/dev/null 2>&1; then ok "whisper model" "on this disk"
else hint "whisper model" "once, with internet: .venv/bin/python -c \"from faster_whisper import WhisperModel; WhisperModel('small.en')\"   (or time the words by hand)"; fi
free_gb=$(df -Pk . | awk 'NR==2{print int($4/1048576)}'); [ "$free_gb" -ge 15 ] && ok disk "$free_gb GB free" || no disk "$free_gb GB free, a film needs about 15"
if [ -r /proc/meminfo ]; then m=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ "$m" -ge 3 ] && ok memory "$m GB available" || hint memory "only $m GB available: close programs before a long render"; fi
[ $bad = 0 ] && echo "READY. Test: .venv/bin/python -I tools/blocklyric/new_film.py lab-test --sample" || echo "NOT READY: see MISSING"
exit $bad
