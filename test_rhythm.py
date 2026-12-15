import tempfile
import unittest
from pathlib import Path

import guitarpro as gp

from basslab import TUNINGS
from rhythm import estimate, export, quantize


class RhythmTests(unittest.TestCase):
    def test_tempo(self):
        for bpm in [90, 120, 140]:
            events = [dict(start=i*60/bpm) for i in range(10)]
            self.assertEqual(estimate(events), bpm)

    def test_collision(self):
        events = [dict(start=0, end=.08), dict(start=.08, end=.33)]
        self.assertEqual(quantize(events, 75), [[0, 2, 1]])

    def test_roundtrip(self):
        events = [dict(start=0, end=.6, midi=23),
                  dict(start=2.25, end=2.7, midi=30)]
        with tempfile.TemporaryDirectory() as tmp:
            export(events, Path(tmp), 100)
            for count in (4, 5):
                song = gp.parse(str(Path(tmp)/f"bass{count}.gp5"))
                self.assertEqual(song.tempo, 100)
                track = song.tracks[0]
                self.assertEqual(tuple(s.value for s in track.strings), TUNINGS[count])
                self.assertEqual(len(track.measures), 2)
                beats = [m.voices[0].beats for m in track.measures]
                for bar in beats:
                    self.assertEqual(sum(b.duration.time for b in bar), 3840)
                if count == 4:
                    self.assertEqual(beats[0][0].status, gp.BeatStatus.rest)
                else:
                    self.assertEqual(beats[0][0].notes[0].realValue, 23)
                attack = beats[0][-1]
                self.assertEqual(attack.start, 960 + 15*240)
                self.assertEqual(attack.notes[0].realValue, 30)
                self.assertEqual(attack.notes[0].value, 2)
                self.assertEqual(beats[1][0].notes[0].type, gp.NoteType.tie)
                self.assertEqual(beats[1][0].duration.time, 480)
