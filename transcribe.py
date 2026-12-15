"""Local bass transcription from a mix or an isolated stem."""
import argparse
import json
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
    power = np.abs(np.fft.rfft(x, 2 * WINDOW)) ** 2
    corr = np.fft.irfft(power)[:300]
    energy = np.r_[0, np.cumsum(x*x)]
    lag = np.arange(len(corr))
    score = 2*corr / (energy[WINDOW-lag] + energy[-1] - energy[lag] + 1e-12)
    peaks = np.flatnonzero((score[1:-1] > score[:-2]) &
                           (score[1:-1] >= score[2:])) + 1
    peaks = peaks[(peaks >= 20) & (score[peaks] > 0.67)]
    if not peaks.size:
        return None
    best = peaks[score[peaks] >= score[peaks].max() * 0.93][0]
    a, b, c = score[best-1:best+2]
    period = best + 0.5*(a-c)/(a-2*b+c)
    return round(69 + 12*np.log2(RATE/(440*period)))


def detect(audio):
    if not len(audio):
        return []
    gate = max(1e-5, np.max(np.abs(audio))*0.012)
    padded = np.pad(audio, WINDOW//2)
    frames = []
    for i in range(0, len(audio), HOP):
        frame = padded[i:i+WINDOW]
        rms = np.sqrt(np.mean(frame[320:480]**2))
        frames.append(pitch(frame) if rms > gate else None)
    events = []
    start = 0
    for midi, group in groupby(frames):
        end = start + sum(1 for _ in group)
        if midi is not None and end-start >= 7:
            events.append(dict(midi=midi, start=start*HOP/RATE,
                               end=min(end*HOP, len(audio))/RATE))
        start = end
    return events


def analyze(source, output, stem, bpm=None):
    source = source.resolve(strict=True)
    output.mkdir(parents=True, exist_ok=False)
    if not stem:
        subprocess.run([sys.executable, "-m", "demucs.separate", "-n", "htdemucs",
                        "--two-stems", "bass", "-o", output, source], check=True)
        source = output / "htdemucs" / source.stem / "bass.wav"
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", source,
                                   "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"])
    events = detect(np.frombuffer(raw, dtype="<f4"))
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
