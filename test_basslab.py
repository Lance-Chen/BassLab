import unittest

from basslab import TUNINGS, fingering, tab


class FingeringTests(unittest.TestCase):
    def test_low_b(self):
        self.assertEqual(fingering([23], 5), [(4, 0)])
        self.assertEqual(fingering([23], 4), [None])

    def test_roundtrip(self):
        for strings, tuning in TUNINGS.items():
            notes = list(range(min(tuning), max(tuning) + 22))
            positions = fingering(notes, strings)
            self.assertEqual([tuning[r] + f for r, f in positions], notes)
            self.assertTrue(all(0 <= f <= 21 for r, f in positions))

    def test_out_of_range_keeps_alignment(self):
        self.assertEqual(fingering([28, 23, 43, 65], 4),
                         [(3, 0), None, (0, 0), None])
        self.assertIn("第 2 音 MIDI 23", tab([28, 23], 4))

    def test_same_note_stays_on_same_string(self):
        self.assertEqual(len(set(fingering([45] * 8, 5))), 1)

    def test_render(self):
        self.assertEqual(tab([23], 5).splitlines()[-1], "B|-0--|")
        self.assertEqual(len(tab([64], 4).splitlines()), 4)
