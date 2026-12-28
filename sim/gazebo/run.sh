#!/usr/bin/env bash
# The whole DUBURI IVC test in Gazebo, with one command (Ubuntu 24.04; a graphics card is not needed).
#   ./run.sh setup      once: installs Gazebo Harmonic and the rest (asks for sudo)
#   ./run.sh            flies the mission, works out the sound, writes out/duburi_gazebo.mp4 and tables (about 7 min)
#   ./run.sh live       the same, and you can watch: in a window, or in the browser at http://localhost:6080/vnc.html
# STOPS="5 30" ./run.sh   only these distances (m), for a quick try     AMP_GAIN=20   what the amplifier multiplies by
set -euo pipefail
cd "$(dirname "$0")"; PY=/usr/bin/python3; [ -x /usr/bin/python3.12 ] && PY=/usr/bin/python3.12; OUT=${OUT:-$PWD/out}
if [ "${1:-}" = setup ]; then
  SUDO=$([ "$(id -u)" = 0 ] || echo sudo); export DEBIAN_FRONTEND=noninteractive
  $SUDO apt-get update; $SUDO apt-get install -y curl ca-certificates lsb-release
  $SUDO curl -fsSL https://packages.osrfoundation.org/gazebo.gpg -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] https://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" | $SUDO tee /etc/apt/sources.list.d/gazebo-stable.list
  $SUDO apt-get update; $SUDO apt-get install -y gz-harmonic python3-gz-transport13 python3-gz-msgs10 python3-numpy python3-scipy python3-matplotlib python3-pil g++ make ffmpeg procps \
    fonts-dejavu libgl1-mesa-dri libegl-mesa0 xvfb x11vnc novnc websockify
  echo "Setup done. Now: ./run.sh live"; exit
fi
command -v gz >/dev/null || { echo "Gazebo is missing. First: ./run.sh setup"; exit 1; }
export GZ_PARTITION="duburi$$"; pids=(); trap 'kill "${pids[@]}" 2>/dev/null || true' EXIT; rm -rf "$OUT/cam"; mkdir -p "$OUT"
if [ "${1:-}" = live ]; then
  RTF=${RTF:-2} $PY make_world.py
  if [ -z "${DISPLAY:-}" ]; then
    export DISPLAY=:77 XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-$(mktemp -d)}; Xvfb :77 -screen 0 1280x800x24 +extension GLX >/dev/null 2>&1 & pids+=($!); sleep 1
    x11vnc -display :77 -forever -shared -nopw -quiet >/dev/null 2>&1 & pids+=($!); websockify --web /usr/share/novnc 6080 localhost:5900 >/dev/null 2>&1 & pids+=($!)
    echo "Open http://localhost:6080/vnc.html in your browser and press Connect."
  fi
  gz sim -s -r --headless-rendering -v 1 pool.sdf >"$OUT/gazebo.log" 2>&1 & pids+=($!); gz sim -g -v 1 >"$OUT/window.log" 2>&1 & pids+=($!); sleep "${WAIT:-15}"
else
  RTF=${RTF:-6} $PY make_world.py; gz sim -s -r --headless-rendering -v 1 pool.sdf >"$OUT/gazebo.log" 2>&1 & pids+=($!); sleep 4
fi
echo "== 1/3  the bot drives, the speaker sends"; $PY -u mission.py "$OUT"
kill "${pids[@]}" 2>/dev/null || true; pids=()
echo "== 2/3  sound in the water, and what the receiver reads"; $PY sound.py "$OUT" mission range | tee "$OUT/results.txt"
echo "== 3/3  video"; $PY video.py "$OUT"; rm -rf "$OUT/cam"
echo "Done: $OUT/duburi_gazebo.mp4, range.png, results.txt"
