#!/usr/bin/env bash
set -e

ROOT_FILE="./test.pdf"
UPLOAD_FILE="./uploads/test.pdf"

if [ -f "$ROOT_FILE" ] && [ -f "$UPLOAD_FILE" ]; then
  rm -f "$ROOT_FILE"
  echo "Removed duplicate: $ROOT_FILE"
else
  echo "No duplicate test.pdf found in root and uploads"
fi
