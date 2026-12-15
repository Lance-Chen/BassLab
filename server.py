"""Local single-user BassLab service."""
import json
import os
import re
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from basslab import fingering
from demo import save
from transcribe import analyze

app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
root = Path(os.getenv("BASSLAB_DATA", "library")).resolve()
worker = ThreadPoolExecutor(1)
active = {}
video = re.compile(r"https://(?:(?:www\.)?youtube\.com/watch\?v=[\w-]{11}|youtu\.be/[\w-]{11}|(?:www\.)?bilibili\.com/video/(?:BV\w+|av\d+)/?)(?:[?&].*)?")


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
    try:
        src = folder / "input"
        if demo:
            save(src)
        if url:
            active[key] = "正在获取视频音频"
            subprocess.run([sys.executable, "-m", "yt_dlp", "--ignore-config",
                            "--no-playlist", "--no-part", "--max-filesize", "200M", "-f", "bestaudio/best",
                            "-o", str(src), url], check=True, timeout=300)
        active[key] = "转换音频" if stem else "正在分离贝斯并识别音符"
        wav = folder / "original.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                        "-format_whitelist", "wav,mp3,flac,mov,matroska,ogg,aac",
                        "-i", str(src), "-vn", "-t", "1201", "-ar", "44100", "-ac", "2",
                        str(wav)], check=True, timeout=180)
        src.unlink()
        if wav.stat().st_size > 1200*176400+1024:
            raise ValueError("请使用 20 分钟以内的音频")
        out = folder / "score"
        events = analyze(wav, out, stem, bpm)
        for n in (4, 5):
            for event, pos in zip(events, fingering([e["midi"] for e in events], n)):
                event[str(n)] = pos
        result = dict(events=events, stem=stem, bpm=json.loads((out/"rhythm.json").read_text())["bpm"])
        (folder/"done.json").write_text(json.dumps(result))
    except Exception as exc:
        (folder/"error").write_text(str(exc) if isinstance(exc, ValueError) else
            "处理失败，请检查音频、链接、模型下载和启动终端日志", encoding="utf8")
        print(exc, flush=True)
    finally:
        active.pop(key, None)


@app.post("/jobs")
def create(file: UploadFile | None = None, bpm: int | None = Form(None, ge=30, le=300),
           stem: bool = Form(False), demo: bool = Form(False), url: str = Form("")):
    if sum(map(bool, (file, demo, url))) != 1 or (url and not video.fullmatch(url)):
        raise HTTPException(400, "请选择文件或使用支持的视频地址")
    if file and (not file.size or file.size > 200*1024**2):
        raise HTTPException(400, "文件必须非空且不超过 200 MB")
    key = uuid.uuid4().hex
    folder = root/key
    folder.mkdir(parents=True)
    if file:
        import shutil
        with (folder/"input").open("wb") as target:
            shutil.copyfileobj(file.file, target)
    title = file.filename if file else ("八音练习" if demo else url.split("&")[0])
    (folder/"title").write_text(title, encoding="utf8")
    active[key] = "排队中"
    worker.submit(run, folder, stem or demo, bpm, url, demo)
    return key


@app.get("/jobs")
def jobs():
    rows = []
    for title in sorted(root.glob("*/title"), key=lambda p: -p.stat().st_mtime):
        folder = title.parent
        status = active.get(folder.name)
        if not status:
            status = "完成" if (folder/"done.json").exists() else (
                (folder/"error").read_text(encoding="utf8") if (folder/"error").exists() else "任务中断")
        rows.append(dict(id=folder.name, name=title.read_text(encoding="utf8"), status=status))
    return rows


@app.get("/files/{key}/{name}")
def download(key: str, name: str):
    if not re.fullmatch("[a-f0-9]{32}", key):
        raise HTTPException(404)
    folder = root/key
    if name in ("original.wav", "done.json"):
        path = folder/name
    elif name in ("bass.wav", "no_bass.wav"):
        path = folder/"score/htdemucs/original"/name
    elif re.fullmatch(r"bass[45]\.(gp5|txt)|(?:notes|rhythm)\.json", name):
        path = folder/"score"/name
    else:
        raise HTTPException(404)
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)


@app.post("/search")
def search(q: str = Form(min_length=1, max_length=120)):
    """Only request flat video metadata, never download on search."""
    try:
        raw = subprocess.check_output(
            [sys.executable, "-m", "yt_dlp", "--ignore-config", "--flat-playlist",
             "--dump-json", "--socket-timeout", "8", "--retries", "1", "ytsearch5:"+q],
            timeout=25, encoding="utf8", env={**os.environ, "PYTHONIOENCODING": "utf8"})
        entries = [json.loads(line) for line in raw.splitlines()]
        return [dict(name=e.get("title"), url="https://youtu.be/"+e["id"])
                for e in entries if re.fullmatch(r"[\w-]{11}", e.get("id") or "")]
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(502, "在线搜索暂不可用，可打开外站搜索或直接导入文件")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("BASSLAB_PORT", "8000")))
