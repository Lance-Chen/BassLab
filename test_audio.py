import tempfile
import unittest
from pathlib import Path

import numpy as np

from demo import NOTES, save
from transcribe import analyze, detect


class AudioTests(unittest.TestCase):
    def test_silence(self):
        self.assertEqual(detect(np.zeros(8000)), [])

    def test_stem(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "bass sample.wav"
            output = Path(tmp) / "result"
            save(audio)
            events = analyze(audio, output, True)
            self.assertEqual([e["midi"] for e in events], NOTES)
            for i, e in enumerate(events):
                self.assertAlmostEqual(e["start"], i/2, delta=0.07)
                self.assertAlmostEqual(e["end"], i/2+0.4, delta=0.07)
            self.assertIn("超出音域", (output / "bass4.txt").read_text(encoding="utf8"))
            self.assertIn("B|-0", (output / "bass5.txt").read_text(encoding="utf8"))
            with self.assertRaises(FileExistsError):
                analyze(audio, output, True)
