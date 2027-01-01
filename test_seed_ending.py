"""Check the ending separately from full, unmodified campaign replays."""
import io
import unittest
from contextlib import redirect_stdout

from engine import display
from models.world_seed import WorldSeed


class EndingTests(unittest.TestCase):
    def test_crossing_and_reloading(self):
        for gain in (1, 3, 21):
            with self.subTest(gain=gain):
                seed = WorldSeed({})
                seed.feed(299)
                reports = []
                with redirect_stdout(io.StringIO()) as out:
                    display.show_maturity(seed, "Fern", 299, reports)
                    self.assertFalse(reports)
                    seed.feed(gain)
                    display.show_maturity(seed, "Fern", gain, reports)
                    seed = WorldSeed(seed.to_dict())
                    seed.feed(1)
                    display.show_maturity(seed, "Fern", 1, reports)
                    display.display_seed(seed.to_dict(), "Fern")
                self.assertEqual(out.getvalue().count("I made a sky"), 1)
                self.assertIn("Fern is full grown!", reports[0])
                self.assertEqual(len(reports), 5)
                self.assertIn(f"(mature)  Fed in all: {300 + gain}", out.getvalue())
                self.assertEqual(seed.max_beacons, 4)
