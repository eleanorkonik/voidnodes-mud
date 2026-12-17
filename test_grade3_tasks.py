"""Grade-3 wording guard for the steward's task text (issue #15).

The steward's "what do my people do?" list is the game's central loop, so
DESIGN.md section 4 wants it near a US grade 3 reading level. Issue #15's
blind playtest found six of these descriptions clustered above-grade-3
words (morale, yield, trinkets, processed, rarer, organize). This test pins
the simpler wording and fails if that vocabulary returns.

Note: the game's mood stat is "mood", not "morale" -- the old "morale boost"
text was both above grade 3 and inaccurate. "loyalty" is a real 0-10 game
stat (like the kept game terms aspect/mote), so it stays.

Uses a private save folder and never touches a player's world.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import save, subtasks

# id -> the exact grade-3 description this test pins.
EXPECTED = {
    "tidy_up": "Clean the shelter to lift mood a little.",
    "create_art": "Make something beautiful to lift mood a lot.",
    "tend_shelves": "Sort shared books and small gifts to raise loyalty.",
    "sort_salvage": "Sort junk to find useful parts.",
    "strip_components": "Break salvage into better parts.",
    "haul_materials": "Carry the parts to the rooms that need them.",
}

# Above-grade-3 words the playtest flagged; none should reappear here.
BANNED = ("morale", "yield", "trinkets", "processed", "rarer", "organize")


class Grade3TaskTextTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)

    def _descriptions(self):
        # communal and salvage are the two steward task rooms.
        defs = subtasks.get_subtasks_for_role("communal") + \
            subtasks.get_subtasks_for_role("salvage")
        return {st["id"]: st["description"] for st in defs}

    def test_steward_task_descriptions_are_pinned_grade3(self):
        descs = self._descriptions()
        for task_id, expected in EXPECTED.items():
            self.assertIn(task_id, descs, f"missing steward task {task_id}")
            self.assertEqual(
                descs[task_id], expected,
                f"{task_id} wording changed from the grade-3 text; if the "
                f"rewording was intentional, update EXPECTED in this test",
            )

    def test_steward_task_descriptions_drop_above_grade3_words(self):
        descs = self._descriptions()
        for task_id in EXPECTED:
            text = descs[task_id].lower()
            for banned in BANNED:
                self.assertNotIn(
                    banned, text,
                    f"{task_id} reintroduced above-grade-3 word {banned!r}",
                )


if __name__ == "__main__":
    unittest.main()