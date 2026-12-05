#!/usr/bin/env bash
# Launcher: runs the assistant from its own virtualenv, from any directory and
# through the ~/.local/bin symlink.
set -euo pipefail
self="$(readlink -f "${BASH_SOURCE[0]}")"
here="$(dirname "$self")"
export PYTHONPATH="$here${PYTHONPATH:+:$PYTHONPATH}"
exec "$here/.venv/bin/python" -m tiassist "$@"
