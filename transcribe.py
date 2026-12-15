"""Local bass transcription from a mix or an isolated stem."""

import argparse
import json
import re
import subprocess
import sys
from itertools import groupby
from pathlib import Path

import numpy as np

from basslab import tab
from rhythm import export

RATE = 8000
HOP = 80
WINDOW = 800


def pitch(frame):
    """Estimate MIDI pitch from the earliest strong normalized autocorrelation peak."""
    x = frame - frame.mean()
    power = np.abs(np.fft.rfft(x, 2 * len(frame))) ** 2
    corr = np.fft.irfft(power)[:300]
    energy = np.r_[0, np.cumsum(x * x)]
    lag = np.arange(len(corr))
    score = 2 * corr / (energy[len(frame) - lag] + energy[-1] - energy[lag] + 1e-12)
    peaks = np.flatnonzero((score[1:-1] > score[:-2]) & (score[1:-1] >= score[2:])) + 1
    peaks = peaks[(peaks >= 20) & (score[peaks] > 0.67)]
    if not peaks.size:
        return None
    best = peaks[score[peaks] >= score[peaks].max() * 0.93][0]
    a, b, c = score[best - 1 : best + 2]
    period = best + 0.5 * (a - c) / (a - 2 * b + c)
    return round(69 + 12 * np.log2(RATE / (440 * period)))


def detect(audio, detailed=False, progress=None):
    if not len(audio):
        return []
    gate = max(1e-5, np.max(np.abs(audio)) * 0.012)
    padded = np.pad(audio, WINDOW // 2)
    frames = []
    levels = []
    for i in range(0, len(audio), HOP):
        frame = padded[i : i + WINDOW]
        rms = np.sqrt(np.mean(frame[320:480] ** 2))
        if progress and i % (100 * HOP) == 0:
            progress(i / len(audio))
        levels.append(float(rms))
        note = pitch(frame) if rms > gate else None
        if detailed and note is None and rms > max(1e-5, gate / 5):
            note = pitch(frame[160:640])
        frames.append(note)
    events = []
    start = 0
    for midi, group in groupby(frames):
        end = start + sum(1 for _ in group)
        if midi is not None and end - start >= (4 if detailed else 7):
            cuts = [start]
            if detailed:
                for k in range(start + 5, end - 4):
                    if (
                        k - cuts[-1] >= 5
                        and levels[k] > 3 * max(levels[k - 3 : k - 1])
                        and levels[k] >= levels[k - 1]
                        and levels[k + 1] >= levels[k] * 0.75
                    ):
                        cuts.append(k)
            for a, b in zip(cuts, cuts[1:] + [end]):
                event = dict(
                    midi=midi, start=a * HOP / RATE, end=min(b * HOP, len(audio)) / RATE
                )
                if detailed and (b - a < 7 or max(levels[a:b]) < gate or a != start):
                    event["review"] = "短音 / 弱音 / 再起音"
                events.append(event)
        start = end
    return events


def samples(path):
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            path,
            "-ac",
            "1",
            "-ar",
            str(RATE),
            "-f",
            "f32le",
            "-",
        ]
    )
    return np.frombuffer(raw, dtype="<f4")


def recover(events, mix, backing):
    # Only insert stable matching low pitches in gaps. Never overwrite an existing note.
    result = list(events)
    cursor = 0
    for candidate in detect(mix, True):
        start, end = candidate["start"], candidate["end"]
        if end - start < 0.08 or candidate["midi"] > 47:
            continue
        while cursor < len(events) and events[cursor]["end"] <= start:
            cursor += 1
        if cursor < len(events) and events[cursor]["start"] < end:
            continue
        mid = int((start + end) * RATE / 2)
        frame = backing[mid - 320 : mid + 320]
        if len(frame) == 640 and pitch(frame) == candidate["midi"]:
            candidate["review"] = "原曲与伴奏同音，可能混入其他乐器"
            result.append(candidate)
    return sorted(result, key=lambda e: e["start"])


def analyze(source, output, stem, bpm=None, detailed=False, update=lambda *args: None):
    source = source.resolve(strict=True)
    output.mkdir(parents=True, exist_ok=False)
    original = source
    if not stem:
        update("AI 分轨", 0)
        cmd = [
            sys.executable,
            "-m",
            "demucs.separate",
            "-n",
            "htdemucs",
            "--two-stems",
            "bass",
            "-o",
            output,
            source,
        ]
        with subprocess.Popen(
            cmd, stderr=subprocess.PIPE, text=True, errors="replace"
        ) as proc:
            for line in proc.stderr:
                match = re.search(r"(\d+)%\|", line)
                if match:
                    update("AI 分轨", int(match[1]) / 100)
                elif line.strip():
                    print(line.rstrip(), file=sys.stderr)
            if proc.wait():
                raise RuntimeError("Demucs failed")
        source = output / "htdemucs" / source.stem / "bass.wav"
    update("识别音符", 0)
    events = detect(samples(source), detailed, lambda f: update("识别音符", f))
    if detailed and not stem:
        update("核对原曲与伴奏", 0)
        events = recover(
            events, samples(original), samples(source.with_name("no_bass.wav"))
        )
    update("生成乐谱", 0)
    (output / "notes.json").write_text(json.dumps(events, indent=2))
    if not events:
        raise ValueError("未检测到稳定的贝斯音符，请检查音轨")
    notes = [e["midi"] for e in events]
    for strings in (4, 5):
        score = tab(notes, strings)
        (output / f"bass{strings}.txt").write_text(score + "\n", encoding="utf8")
    report = export(events, output, bpm)
    print(f"BPM {report['bpm']}, merged {report['merged']}")
    return events


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", type=Path, required=True, help="新建输出目录")
    parser.add_argument("--stem", action="store_true", help="输入已是独立贝斯轨")
    parser.add_argument("--bpm", type=int, help="手动速度 30–300")
    args = parser.parse_args()
    try:
        events = analyze(args.source, args.o, args.stem, args.bpm)
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        parser.exit(1, f"分析失败，请检查输入、依赖和输出目录（必须不存在）。{error}\n")
    print(f"{len(events)} 个音符，结果保存在 {args.o}")
