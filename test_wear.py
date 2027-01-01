"""Wear and remove clothes with real commands and a private save folder."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save
from main import Game


class WearTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(4)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(temp.name))
        slots.start()
        self.addCleanup(slots.stop)
        self.g = Game()
        with redirect_stdout(io.StringIO()):
            self.g.new_game()
        self.play("skip")

    def play(self, *lines):
        with redirect_stdout(io.StringIO()) as out:
            for line in lines:
                cmd, args = parser.parse(line)
                self.assertTrue(parser.is_valid_for_phase(cmd, self.g.state["current_phase"]), line)
                self.g.handle_command(cmd, args)
        return out.getvalue()

    def reload(self):
        self.play("save")
        with redirect_stdout(io.StringIO()):
            self.g = Game()
            self.g.load("tuft")

    def assert_worn(self, item, slot, worn):
        char = self.g.current_character()
        self.assertEqual(char.worn[slot], item if worn else None)
        self.assertEqual(char.inventory.count(item), 0 if worn else 1)

    def change_clothes(self, name, item, slot):
        for off, on in (("remove {}", "wear {}"),
                        ("remove the {}", "wear the {}"),
                        ("take off {}", "put on {}"),
                        ("take off the {}", "put on the {}"),
                        ("take the {} off", "put the {} on")):
            with self.subTest(off=off, on=on):
                self.assertIn("You take off", self.play(off.format(name)))
                self.assert_worn(item, slot, False)
                self.assertIn("You put on", self.play(on.format(name)))
                self.assert_worn(item, slot, True)

    def test_explorer_changes_boots(self):
        self.change_clothes("work boots", "work_boots", "feet")

    def test_steward_changes_dress(self):
        self.play("switch steward")
        self.change_clothes("red sundress", "red_sundress", "torso")

    def test_clothes_stay_changed_after_reload(self):
        self.play("take off the work boots")
        self.reload()
        self.assert_worn("work_boots", "feet", False)
        self.play("put the work boots on")
        self.reload()
        self.assert_worn("work_boots", "feet", True)

    def test_remove_by_body_slot(self):
        self.play("take off feet")
        self.assert_worn("work_boots", "feet", False)
        self.assertIn("not wearing anything on your feet", self.play("remove feet"))

    def test_full_slot_keeps_both_items(self):
        self.g.current_character().inventory.append("canvas_flats")
        self.assertIn("already wearing Work Boots", self.play("put on the canvas flats"))
        self.assert_worn("work_boots", "feet", True)
        self.assertIn("canvas_flats", self.g.current_character().inventory)

    def test_food_cannot_be_worn(self):
        before = list(self.g.current_character().inventory)
        self.assertIn("can't wear that", self.play("put on the preserved food"))
        self.assertEqual(self.g.current_character().inventory, before)

    def test_nearby_words_keep_their_meaning(self):
        self.assertEqual(parser.parse("take the work boots"), ("take", ["work", "boots"]))
        self.assertEqual(parser.parse("put down the work boots"), ("drop", ["work", "boots"]))
        self.assertEqual(parser.parse("put on"), ("wear", []))
        self.assertEqual(parser.parse("take off"), ("remove", []))
        self.assertEqual(parser.parse("say take off the boots"),
                         ("say", ["take", "off", "the", "boots"]))
        for line in ("put boots", "put boots on shelf", "set boots on"):
            self.assertEqual(parser.parse(line)[0], "unknown", line)


if __name__ == "__main__":
    unittest.main()
