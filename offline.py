"""Build a local wheelhouse on a connected machine with matching OS and Python."""

import shutil
import subprocess
import sys
from pathlib import Path
import torch
from prepare import NAME, ensure

target = Path(torch.hub.get_dir()) / "checkpoints" / NAME
ensure(target)
Path("models").mkdir(exist_ok=True)
if target.resolve() != (Path("models") / NAME).resolve():
    shutil.copy(target, "models")
cmd = [sys.executable, "-m", "pip", "wheel", "-w", "wheels"]
if sys.platform == "linux":
    subprocess.run(
        cmd
        + [
            "torch==2.6.0",
            "torchaudio==2.6.0",
            "--index-url",
            "https://download.pytorch.org/whl/cpu",
        ],
        check=True,
    )
subprocess.run(cmd + ["-f", "wheels", "-r", "web.txt"], check=True)
