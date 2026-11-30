#!/bin/sh
# Start a virtual display for the (headed) Chromium that IRIS requires, then the API server.
set -e
export DISPLAY=:99
echo "[start] launching Xvfb on $DISPLAY"
Xvfb :99 -screen 0 1440x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
for i in $(seq 1 20); do
  [ -e /tmp/.X11-unix/X99 ] && break
  sleep 0.5
done
if [ -e /tmp/.X11-unix/X99 ]; then
  echo "[start] Xvfb ready"
else
  echo "[start] WARNING: Xvfb not ready; see /tmp/xvfb.log"
  cat /tmp/xvfb.log || true
fi
echo "[start] starting automation server"
exec python -u src/run_automation_server.py
