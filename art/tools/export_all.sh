#!/usr/bin/env bash
# Re-exports every .blend under art/ to .glb files Godot uses (assets/props/models/).
# Usage:  art/tools/export_all.sh
# Set BLENDER if Blender isn't at the default macOS location.
set -euo pipefail
cd "$(dirname "$0")/../.."
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
command -v "$BLENDER" >/dev/null 2>&1 || [ -x "$BLENDER" ] || { echo "Blender not found. Set BLENDER=/path/to/blender"; exit 1; }
find art -name "*.blend" -print0 | while IFS= read -r -d '' f; do
  echo "== $f"
  "$BLENDER" --background "$f" --python art/tools/export_glb.py
done
echo "Done. Open the project in Godot (or run it) to re-import the models."
