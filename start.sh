#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -n "${BASSLAB_OFFLINE:-}" ]; then export PIP_NO_INDEX=1 PIP_FIND_LINKS=wheels; fi
command -v ffmpeg >/dev/null || { echo 'Install ffmpeg first'; exit 1; }
if [ ! -x .web/bin/python ]; then python3 -m venv .web; fi
if ! cmp -s web.txt .web/web.txt || ! cmp -s requirements.txt .web/requirements.txt; then
  .web/bin/python -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu
  .web/bin/python -m pip install -r web.txt
  cp web.txt requirements.txt .web/
fi
if [ "${1:-}" = setup ] || [ -n "${BASSLAB_CI:-}" ]; then .web/bin/python prepare.py; fi
if [ "${1:-}" = setup ]; then exit 0; fi
if [ -n "${BASSLAB_CI:-}" ]; then exec .web/bin/python -m unittest -v; fi
exec .web/bin/python server.py
