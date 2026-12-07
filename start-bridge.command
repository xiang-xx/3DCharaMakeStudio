#!/bin/sh
# 3D Chara Make Studio - open the app with the local agent bridge (macOS)
cd "$(dirname "$0")" || exit 1
exec python3 bridge/chara_bridge.py serve --open
