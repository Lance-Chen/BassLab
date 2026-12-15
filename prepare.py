"""Populate the exact Torch Hub cache Demucs uses before serving requests."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import time
from urllib.request import Request, urlopen

NAME = "955717e8-8726e21a.th"
SHA = "8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4"
SIZE = 84141911
OFFICIAL = "https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/" + NAME
MIRROR = "https://hf-mirror.com/JosefKuchar/Demucs/resolve/main/" + NAME


def valid(path):
    if not path.is_file() or path.stat().st_size != SIZE:
        return False
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest() == SHA


def fetch(url, part):
    offset = part.stat().st_size if part.exists() else 0
    if offset >= SIZE:
        offset = 0
    with urlopen(Request(url, headers={"Range": f"bytes={offset}-"}), timeout=30) as r:
        if r.status == 200:
            offset = 0
        elif r.status != 206 or not r.headers.get("Content-Range", "").startswith(
            f"bytes {offset}-"
        ):
            raise ValueError("Invalid byte range")
        last = start = time.monotonic()
        received = offset
        with part.open("ab" if offset else "wb") as target:
            for chunk in iter(lambda: r.read(32768), b""):
                received += len(chunk)
                if received > SIZE:
                    raise ValueError("Invalid model size")
                target.write(chunk)
                now = time.monotonic()
                if now - last >= 1:
                    speed = (received - offset) / (now - start)
                    print(
                        f"{received / SIZE:.1%}  {speed / 1024:.0f} KiB/s  ETA {(SIZE - received) / speed:.0f}s",
                        flush=True,
                    )
                    last = now


def ensure(target):
    if valid(target):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".th.part")
    for local in [Path("models") / NAME, Path(NAME), part]:
        if valid(local):
            if local != part:
                shutil.copyfile(local, part)
            part.replace(target)
            return
    if not os.getenv("BASSLAB_OFFLINE"):
        for url in dict.fromkeys(
            [os.getenv("BASSLAB_MODEL_URL") or OFFICIAL, MIRROR, OFFICIAL]
        ):
            if not url.startswith("https://"):
                continue
            try:
                print("Demucs 80.2 MiB |", url.split("/")[2], flush=True)
                fetch(url, part)
                if valid(part):
                    part.replace(target)
                    return
                if part.stat().st_size >= SIZE:
                    part.unlink()
            except (OSError, ValueError) as error:
                print(error, flush=True)
    raise RuntimeError(
        f"Model unavailable. Place verified {NAME} in models/ and restart."
    )


def prepare():
    print("[1/3] FFmpeg", flush=True)
    subprocess.run(["ffmpeg", "-version"], check=True, stdout=subprocess.DEVNULL)
    print("[2/3] Torch + Demucs | checking SHA-256", flush=True)
    import torch
    import torchaudio  # noqa: F401 - load native libraries during preflight
    from demucs.pretrained import get_model

    ensure(Path(torch.hub.get_dir()) / "checkpoints" / NAME)
    get_model("htdemucs")
    print(
        "[3/3] Model loaded OK. Deno:",
        shutil.which("deno") or "optional, missing (YouTube may be limited)",
        flush=True,
    )


if __name__ == "__main__":
    prepare()
