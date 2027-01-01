"""A kept medicine find assists the first real treatment at home each day."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from engine import parser, save, zones
from main import Game


class MedicineFind(unittest.TestCase):
    def setUp(self):
        self.g = Game()
        self.g.state = save.new_game_state()
        self.g.state.update(current_phase="explorer", tutorial_complete=True, explorer_location="skerry_landing")
        self.g.state["artifacts"]["test_medicine"] = {"daily_bonus":{"action":"heal", "text":"The medicine box helps."}}
        self.g.state["artifacts_status"]["test_medicine"] = "kept"
        self.g._hydrate()

    def cmd(self, line):
        with redirect_stdout(io.StringIO()) as out:
            self.g.handle_command(*parser.parse(line))
        return out.getvalue()

    def wound(self, char, bandage=True):
        char.consequences["moderate"] = [{"text":"Wounded arm", "greyed":False}]
        if bandage:
            char.inventory.append("bandages")
        self.g._dehydrate()

    def test_real_treatment_only_and_shared_charge(self):
        self.assertIn("no injuries", self.cmd("heal"))
        self.wound(self.g.explorer, bandage=False)
        self.assertIn("missing", self.cmd("heal"))
        self.assertNotIn("bonus_used_day", self.g.state)
        self.g.explorer.inventory.append("bandages")
        with patch("engine.dice.roll_4df", return_value=[0]*4):
            output = self.cmd("heal")
        self.assertIn("The medicine box helps", output)
        self.assertIn("treatment takes hold", output)
        self.assertTrue(self.g.explorer.consequences["moderate"][0]["greyed"])
        self.g._dehydrate()
        self.g._hydrate()
        self.g.state.update(current_phase="steward", steward_location="skerry_landing")
        self.wound(self.g.steward)
        with patch("engine.dice.roll_4df", return_value=[-1]*4):
            output = self.cmd("heal")
        self.assertNotIn("The medicine box helps", output)
        self.assertIn("doesn't take", output)
        self.assertIsNone(zones.use_bonus(self.g.state, "heal"))
        self.g.state["day"] += 1
        self.assertEqual(zones.use_bonus(self.g.state, "heal"), "The medicine box helps.")

    def test_away_and_failed_roll(self):
        self.g.state["explorer_location"] = "ws_shore"
        self.wound(self.g.explorer)
        with patch("engine.dice.roll_4df", return_value=[-1]*4):
            self.assertNotIn("The medicine box helps", self.cmd("heal"))
        self.assertNotIn("bonus_used_day", self.g.state)
        self.g.state["explorer_location"] = "skerry_landing"
        self.g.explorer.inventory.append("bandages")
        with patch("engine.dice.roll_4df", return_value=[-1]*4):
            output = self.cmd("heal")
        self.assertIn("The medicine box helps", output)
        self.assertIn("doesn't take", output)
        self.assertIsNone(zones.use_bonus(self.g.state, "heal"))
