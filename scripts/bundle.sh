#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/functions/geofence-eod-report"
DIST="$ROOT/dist"
OUT="$DIST/geofence-eod-report.zip"

mkdir -p "$DIST"
rm -f "$OUT"

(
  cd "$SRC"
  zip -r "$OUT" . \
    -x '__pycache__/*' \
    -x '*.pyc' \
    -x '.DS_Store'
)

echo "Wrote $OUT ($(wc -c < "$OUT") bytes)"
