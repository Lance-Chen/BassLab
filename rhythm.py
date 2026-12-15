"""Constant-tempo, monophonic GP5 export. Grid units are sixteenths."""
import json
from statistics import median

import guitarpro as gp

from basslab import TUNINGS, fingering


def estimate(events):
    candidates = []
    for a, b in zip(events, events[1:]):
        gap = b["start"] - a["start"]
        if not 0.07 <= gap <= 3:
            continue
        bpm = 60 / gap
        while bpm < 75:
            bpm *= 2
        while bpm >= 150:
            bpm /= 2
        candidates.append(bpm)
    return round(median(candidates)) if candidates else 120


def quantize(events, bpm):
    scale = bpm / 15
    result = []
    for i, event in enumerate(events):
        start = round(event["start"] * scale)
        end = max(start + 1, round(event["end"] * scale))
        if result and result[-1][0] == start:
            result.pop()  # Keep the later attack when two onsets share a cell.
        if result:
            result[-1][1] = min(result[-1][1], start)
        result.append([start, end, i])
    return result


def build(events, grid, bpm, strings):
    song = gp.Song()
    song.title = "BassLab"
    song.tempo = bpm
    track = song.tracks[0]
    track.name = f"Bass ({strings})"
    track.channel.instrument = 33
    track.fretCount = 21
    track.strings = [gp.GuitarString(i, p)
                     for i, p in enumerate(TUNINGS[strings], 1)]
    positions = fingering([e["midi"] for e in events], strings)
    cursor = 0

    def fill(end, position=None):
        nonlocal cursor
        tied = False
        while cursor < end:
            bar, offset = divmod(cursor, 16)
            if bar == len(track.measures):
                song.newMeasure()
            measure = track.measures[bar]
            measure.header.number = bar + 1
            measure.header.start = 960 + bar * 3840
            voice = measure.voices[0]
            size = next(n for n in (16, 8, 4, 2, 1)
                        if n <= end - cursor and offset % n == 0)
            beat = gp.Beat(voice, start=960 + cursor*240,
                           duration=gp.Duration(value=16//size),
                           status=gp.BeatStatus.rest)
            if position is not None:
                row, fret = position
                beat.status = gp.BeatStatus.normal
                kind = gp.NoteType.tie if tied else gp.NoteType.normal
                beat.notes.append(gp.Note(beat, string=row+1, value=fret, type=kind))
                tied = True
            voice.beats.append(beat)
            cursor += size

    for start, end, i in grid:
        fill(start)
        fill(end, positions[i])
    fill((cursor+15)//16*16)
    return song


def export(events, folder, bpm=None):
    tempo = estimate(events) if bpm is None else bpm
    if not 30 <= tempo <= 300:
        raise ValueError("BPM 范围为 30–300")
    grid = quantize(events, tempo)
    report = dict(bpm=tempo, automatic=bpm is None, meter="4/4",
                  merged=len(events)-len(grid), sixteenths=grid)
    (folder / "rhythm.json").write_text(json.dumps(report, indent=2))
    for count in TUNINGS:
        song = build(events, grid, tempo, count)
        gp.write(song, str(folder / f"bass{count}.gp5"), version=(5, 1, 0))
    return report
