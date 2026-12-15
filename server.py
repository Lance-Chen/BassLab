"""Local single-user BassLab service."""

import json
import os
import re
import subprocess
import sys
import uuid
import time
import shutil
import hashlib
import httpx
from fastapi.staticfiles import StaticFiles
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from basslab import fingering
from demo import save
from transcribe import analyze

app = FastAPI()
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
root = Path(os.getenv("BASSLAB_DATA", "library")).resolve()
worker = ThreadPoolExecutor(1)
active = {}
stats = {}
app.mount(
    "/vendor", StaticFiles(directory=Path(__file__).with_name("vendor")), name="vendor"
)


@app.get("/health")
def health():
    return {"ok": True, "deno": bool(shutil.which("deno"))}


def meta(folder):
    f = folder / "meta.json"
    return json.loads(f.read_text()) if f.exists() else {}


def label(title, artist="", version=""):
    title = re.sub(r"<[^>]*>", "", title or "").strip()
    parts = re.split(r"\s*[-–—]\s*", title, maxsplit=2)
    if len(parts) == 3 and not artist:
        return " - ".join(parts)
    if len(parts) > 1 and not artist:
        artist, title = parts[0], parts[1]
    kind = re.search(
        r"(?i)bass cover|现场|live|remix|cover|music video|MV|演唱会", title
    )
    return " - ".join(
        (
            artist or "未知歌手",
            title or "未命名",
            version or (kind[0] if kind else "未知版本"),
        )
    )


def put(folder, info):
    tmp = folder / "meta.tmp"
    tmp.write_text(json.dumps(info))
    tmp.replace(folder / "meta.json")


def enqueue(folder, info):
    put(folder, info)
    active[folder.name] = "排队中"
    worker.submit(run, folder, info["stem"], info["bpm"], info["url"], info["demo"])
    return folder.name


video = re.compile(
    r"https://(?:(?:www\.)?youtube\.com/watch\?v=[\w-]{11}|youtu\.be/[\w-]{11}|(?:www\.)?bilibili\.com/video/(?:BV\w+|av\d+)/?)(?:[?&].*)?"
)


@app.middleware("http")
async def local(request: Request, call_next):
    if request.method != "GET" and request.headers.get("x-basslab") != "1":
        return JSONResponse({}, 403)
    return await call_next(request)


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


def run(folder, stem, bpm, url, demo):
    key = folder.name
    info = meta(folder)
    started = time.monotonic()

    def update(stage, fraction=0, speed=None, eta=None):
        now = time.monotonic()
        since = (
            stats[key]["since"] if active.get(key) == stage and key in stats else now
        )
        if eta is None and 0 < fraction < 1:
            eta = round((now - since) * (1 - fraction) / fraction)
        active[key] = stage
        stats[key] = dict(
            started=started,
            since=since,
            percent=round(100 * fraction),
            eta=eta,
            speed=speed,
        )

    try:
        src = folder / "input"
        if demo:
            save(src)
        if url and not src.exists():
            from yt_dlp import YoutubeDL

            update("解析视频")

            def progress(d):
                size = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                update(
                    "下载音频",
                    min(1, d.get("downloaded_bytes", 0) / size) if size else 0,
                    d.get("speed"),
                    d.get("eta"),
                )

            with YoutubeDL(
                dict(
                    noplaylist=True,
                    max_filesize=200 * 1024**2,
                    quiet=True,
                    outtmpl=str(src),
                    format="bestaudio/best",
                    socket_timeout=25,
                    progress_hooks=[progress],
                )
            ) as downloader:
                entry = downloader.extract_info(url)
            if not entry or not src.exists() or src.stat().st_size > 200 * 1024**2:
                raise ValueError("视频不可用或超过 200 MB")
            info["cover"] = entry.get("thumbnail") or info.get("cover")
            put(folder, info)
            if not info.get("manual"):
                (folder / "title").write_text(
                    label(
                        entry.get("track") or entry.get("title"),
                        entry.get("artist") or entry.get("uploader"),
                    ),
                    encoding="utf8",
                )
        update("转换音频")
        wav = folder / "original.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "wav,mp3,flac,mov,matroska,ogg,aac",
                "-i",
                str(src),
                "-vn",
                "-t",
                "1201",
                "-ar",
                "44100",
                "-ac",
                "2",
                str(wav),
            ],
            check=True,
            timeout=180,
        )
        if demo:
            src.unlink()
        if wav.stat().st_size > 1200 * 176400 + 1024:
            raise ValueError("请使用 20 分钟以内的音频")
        out = folder / "score"
        events = analyze(wav, out, stem, bpm, info.get("detailed", False), update)
        src.unlink(missing_ok=True)
        for n in (4, 5):
            for event, pos in zip(events, fingering([e["midi"] for e in events], n)):
                event[str(n)] = pos
        result = dict(
            events=events,
            stem=stem,
            bpm=json.loads((out / "rhythm.json").read_text())["bpm"],
        )
        (folder / "done.json").write_text(json.dumps(result))
    except Exception as exc:
        (folder / "error").write_text(
            str(exc)
            if isinstance(exc, ValueError)
            else "处理失败，请检查音频、链接、模型下载和启动终端日志",
            encoding="utf8",
        )
        print(exc, flush=True)
    finally:
        stats.pop(key, None)
        active.pop(key, None)


@app.post("/jobs")
def create(
    file: UploadFile | None = None,
    bpm: int | None = Form(None, ge=30, le=300),
    title: str = Form("", max_length=250),
    detailed: bool = Form(False),
    force: bool = Form(False),
    stem: bool = Form(False),
    demo: bool = Form(False),
    url: str = Form(""),
):
    if sum(map(bool, (file, demo, url))) != 1 or (url and not video.fullmatch(url)):
        raise HTTPException(400, "请选择文件或使用支持的视频地址")
    if file and (not file.size or file.size > 200 * 1024**2):
        raise HTTPException(400, "文件必须非空且不超过 200 MB")
    identity = url or "demo"
    if url:
        match = re.search(r"(?:youtu.be/|watch\?v=|video/)([\w-]+)", url)
        identity = match[1]
        if "bilibili.com" in url:
            from urllib.parse import urlparse, parse_qs

            identity += ":" + parse_qs(urlparse(url).query).get("p", ["1"])[0]
    if file:
        h = hashlib.sha256()
        for chunk in iter(lambda: file.file.read(1048576), b""):
            h.update(chunk)
        identity = h.hexdigest()
        file.file.seek(0)
    if not force:
        for record in root.glob("*/meta.json"):
            old = meta(record.parent)
            if old.get("identity") == identity and (
                (record.parent / "done.json").exists() or record.parent.name in active
            ):
                raise HTTPException(409, record.parent.name)
    folder = root / uuid.uuid4().hex
    folder.mkdir(parents=True)
    if file:
        with (folder / "input").open("wb") as target:
            shutil.copyfileobj(file.file, target)
    default = (
        label(Path(file.filename).stem)
        if file
        else ("BassLab - 八音练习 - 示例" if demo else "正在读取视频信息")
    )
    (folder / "title").write_text(title.strip() or default, encoding="utf8")
    return enqueue(
        folder,
        dict(
            identity=identity,
            stem=stem or demo,
            bpm=bpm,
            url=url,
            detailed=detailed,
            demo=demo,
            manual=bool(title.strip()),
        ),
    )


@app.post("/manage/{key}")
def manage(
    key: str,
    action: str = Form(),
    name: str = Form("", max_length=250),
    detailed: bool = Form(False),
    bpm: int | None = Form(None, ge=30, le=300),
):
    if not re.fullmatch("[a-f0-9]{32}", key) or not (root / key / "title").exists():
        raise HTTPException(404)
    if key in active:
        raise HTTPException(409, "请等待任务结束")
    folder = root / key
    if action == "rename" and name.strip():
        info = meta(folder)
        if info:
            info["manual"] = True
            put(folder, info)
        (folder / "title").write_text(name.strip(), encoding="utf8")
        return key
    if action == "remove":
        trash = root / ".trash"
        trash.mkdir(exist_ok=True)
        folder.rename(trash / key)
        return ""
    if action == "retry":
        dest = root / uuid.uuid4().hex
        info = meta(folder)
        if not info:
            old = folder / "done.json"
            previous = (folder / "title").read_text(encoding="utf8")
            info = dict(
                stem=old.exists() and json.loads(old.read_text())["stem"],
                demo=False,
                url=previous if video.fullmatch(previous) else "",
            )
        src = folder / ("original.wav" if (folder / "done.json").exists() else "input")
        if not src.exists() and not info.get("url") and not info.get("demo"):
            src = folder / "original.wav"
            if not src.exists():
                raise HTTPException(400, "请重新导入音频")
        dest.mkdir()
        if src.exists():
            shutil.copyfile(src, dest / "input")
        shutil.copyfile(folder / "title", dest / "title")
        info.update(detailed=detailed, bpm=bpm)
        return enqueue(dest, info)
    raise HTTPException(400, "无效操作")


@app.get("/jobs")
def jobs():
    rows = []
    for title in sorted(root.glob("*/title"), key=lambda p: -p.stat().st_mtime):
        folder = title.parent
        status = active.get(folder.name)
        if not status:
            status = (
                "完成"
                if (folder / "done.json").exists()
                else (
                    (folder / "error").read_text(encoding="utf8")
                    if (folder / "error").exists()
                    else "任务中断"
                )
            )
        info = meta(folder)
        progress = stats.get(folder.name, {})
        name = title.read_text(encoding="utf8")
        if name.startswith("https://"):
            name = "旧视频 · 请重命名"
        rows.append(
            dict(
                id=folder.name,
                name=name,
                status=status,
                busy=folder.name in active,
                cover=info.get("cover"),
                source=info.get("url"),
                detailed=info.get("detailed"),
                elapsed=int(time.monotonic() - progress["started"]) if progress else 0,
                percent=progress.get("percent"),
                eta=progress.get("eta"),
                speed=progress.get("speed"),
            )
        )
    return rows


@app.get("/files/{key}/{name}")
def download(key: str, name: str):
    if not re.fullmatch("[a-f0-9]{32}", key):
        raise HTTPException(404)
    folder = root / key
    if name in ("original.wav", "done.json"):
        path = folder / name
    elif name in ("bass.wav", "no_bass.wav"):
        path = folder / "score/htdemucs/original" / name
    elif re.fullmatch(r"bass[45]\.(gp5|txt)|(?:notes|rhythm)\.json", name):
        path = folder / "score" / name
    else:
        raise HTTPException(404)
    if not path.is_file():
        raise HTTPException(404)
    if path.suffix in (".gp5", ".txt"):
        title = re.sub(
            r'[<>:"/\\|?*\x00-\x1f]', "_", (folder / "title").read_text(encoding="utf8")
        )
        return FileResponse(path, filename=f"{title[:65]} - {name[4]}弦{path.suffix}")
    return FileResponse(path)


@app.post("/search")
def search(
    platform: str = Form("youtube"), q: str = Form(min_length=1, max_length=120)
):
    """Only request flat video metadata, never download on search."""
    try:
        if platform == "bili":
            r = httpx.get(
                "https://api.bilibili.com/x/web-interface/search/type",
                params={"search_type": "video", "keyword": q, "page": 1},
                timeout=12,
            )
            r.raise_for_status()
            payload = r.json()
            if payload.get("code") != 0:
                raise ValueError("Search unavailable")
            hits = []
            for item in (payload.get("data") or {}).get("result") or []:
                link = "https://www.bilibili.com/video/" + str(item.get("bvid"))
                if not video.fullmatch(link):
                    continue
                image = item.get("pic") or ""
                duration = 0
                for unit in str(item.get("duration") or "0").split(":"):
                    duration = duration * 60 + int(unit)
                hits.append(
                    dict(
                        name=re.sub("<[^>]+>", "", item.get("title") or link),
                        artist=item.get("author"),
                        cover="https:" + image if image.startswith("//") else image,
                        duration=duration,
                        views=item.get("play"),
                        url=link,
                    )
                )
            return hits[:8]
        raw = subprocess.check_output(
            [
                sys.executable,
                "-m",
                "yt_dlp",
                "--ignore-config",
                "--flat-playlist",
                "--dump-json",
                "--socket-timeout",
                "8",
                "--retries",
                "1",
                "ytsearch5:" + q,
            ],
            timeout=25,
            encoding="utf8",
            env={**os.environ, "PYTHONIOENCODING": "utf8"},
        )
        entries = [json.loads(line) for line in raw.splitlines()]
        hits = []
        for e in entries:
            link = e.get("url") or ""
            if platform != "bili":
                link = "https://youtu.be/" + str(e.get("id"))
            if not video.fullmatch(link):
                continue
            thumbs = e.get("thumbnails") or [{}]
            hits.append(
                dict(
                    name=re.sub("<[^>]*>", "", e.get("title") or link),
                    url=link,
                    cover=e.get("thumbnail") or thumbs[-1].get("url"),
                    artist=e.get("channel") or e.get("uploader"),
                    duration=e.get("duration"),
                    views=e.get("view_count"),
                )
            )
        return hits
    except (subprocess.SubprocessError, ValueError, httpx.HTTPError):
        raise HTTPException(502, "在线搜索暂不可用，可打开外站搜索或直接导入文件")


if __name__ == "__main__":
    from prepare import prepare

    prepare()
    import uvicorn

    uvicorn.run(
        app,
        access_log=False,
        host="127.0.0.1",
        port=int(os.getenv("BASSLAB_PORT", "8000")),
    )
