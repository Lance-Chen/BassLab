#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
for tool in python3.12 ffmpeg xcrun; do
    command -v "$tool" >/dev/null || { echo "缺少 $tool，请按 README 安装开发依赖。"; exit 1; }
done
if [[ ! -x .venv/bin/python ]]; then
    python3.12 -m venv .venv
fi
if ! cmp -s requirements.txt .venv/basslab-requirements; then
    .venv/bin/python -m pip install -r requirements.txt
    cp requirements.txt .venv/basslab-requirements
fi
.venv/bin/python prepare.py
bash mac/build.sh
open build/BassLab.app
