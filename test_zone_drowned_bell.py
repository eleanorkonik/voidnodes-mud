"""Drowned Bell zone regression: authored for reviewer / CI, no real save."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save, zones
from main import Game
from test_first_rooms import bring_into_view


class DrownedBellTrips(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)

    def start(self):
        random.seed(3)
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.new_game()
        self.play("skip/east/south")

    def play(self, commands):
        with redirect_stdout(io.StringIO()) as out:
            for cmd in commands.split("/"):
                self.game.handle_command(*parser.parse(cmd))
        return out.getvalue().lower()

    def reload(self):
        self.play("save")
        slot = save._slot_name_for(self.game.state["world_seed_name"])
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.load(slot)

    def test_dive_and_both_choices(self):
        for choice in ("keep", "feed"):
            with self.subTest(choice=choice):
                with patch.object(save, "_add_zones"):
                    self.start()
                self.reload()
                bring_into_view(self.game, "drowned_bell")
                self.assertIn("drowned bell", self.play("seek"))
                self.assertNotIn("down in the blue", self.play("quests"))
                self.play("seek drowned bell")
                self.assertEqual(self.game.current_room().id, "drowned_bell_dock")
                with patch("engine.dice.skill_check", return_value=(3, 1, [0]*4)):
                    self.assertIn("live pair", self.play("fish stock"))
                    self.assertIn("try again at dawn", self.play("fish"))
                self.assertIn("live_fish_pair", self.game.explorer.inventory)
                self.play("north")
                self.assertIn("cannot move", self.play("north"))
                self.assertIn("wheel still strains", self.play("say rope"))
                self.assertIn("net wraps", self.play("west"))
                self.assertIn("fish dart away", self.play("east/east"))
                self.assertIn("bell slides", self.play("west/say net"))
                self.reload()
                self.assertIn("fish slip back", self.play("say white"))
                self.assertIn("deep shelf", self.play("say blue glass"))
                self.assertIn("complete", self.play("quests"))
                self.reload()
                self.assertIn("drowned bell", self.play("north/map"))
                self.assertEqual(self.game.current_room().id, "drowned_bell_shelf")
                self.play("take line guide")
                self.reload()
                self.assertIn("drowned_bell_deep_line_guide", self.game.explorer.inventory)
                self.play("south/south/seek home")
                self.assertEqual(self.game.current_room().id, "skerry_landing")
                before = self.game.seed.total_motes_fed
                self.play(choice + " line guide")
                self.reload()
                self.play("feed line guide/keep line guide")
                self.assertEqual(self.game.seed.total_motes_fed - before, 19 if choice == "feed" else 0)
                self.assertEqual(self.game.state["artifacts_status"]["drowned_bell_deep_line_guide"], "fed" if choice == "feed" else "kept")
                bonus = zones.use_bonus(self.game.state, "fish")
                if choice == "keep":
                    self.assertIn("steady", bonus.lower())
                    self.reload()
                    self.assertIsNone(zones.use_bonus(self.game.state, "fish"))
                else:
                    self.assertIsNone(bonus)
