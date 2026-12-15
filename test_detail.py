import unittest
import numpy as np
from transcribe import detect, recover


class Detail(unittest.TestCase):
    def test_quiet_short(self):
        tone = np.sin(2 * np.pi * 110 * np.arange(1600) / 8000)
        gap = np.zeros(1200)
        audio = np.r_[tone, gap, tone * 0.01, gap, tone[:400], gap]
        self.assertEqual(len(detect(audio)), 1)
        self.assertEqual([x["midi"] for x in detect(audio, True)], [45] * 3)

    def test_gap(self):
        tone = np.sin(2 * np.pi * 110 * np.arange(3200) / 8000)
        recovered = recover([], tone, tone)
        self.assertEqual(recovered[0]["midi"], 45)
        self.assertEqual(recover(recovered, tone, tone), recovered)
        self.assertFalse(recover([], tone, np.zeros_like(tone)))
