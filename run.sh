#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "Starting Furry Friend AI Pet Care..."
python3 launch_app.py "$@"
