"""Focused regression coverage for Stacked Homes. Uses throwaway slots only."""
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


class StackedHomesTrips(unittest.TestCase):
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

    def test_mystery_and_choices(self):
        for choice in ("keep", "feed"):
            with self.subTest(choice=choice):
                with patch.object(save, "_add_zones"):
                    self.start()
                self.reload()
                bring_into_view(self.game, "stacked_homes")
                self.assertIn("stacked homes", self.play("seek"))
                self.assertNotIn("water on the roof", self.play("quests"))
                self.play("seek stacked homes/north")
                self.assertEqual(self.game.current_room().id, "stacked_homes_lift")
                self.assertIn("will not rise", self.play("north"))
                self.assertIn("wide open", self.play("say tap"))
                self.assertIn("pinched", self.play("west"))
                self.assertIn("heavy box", self.play("east/east"))
                self.assertIn("water runs", self.play("west/say bent bar"))
                self.reload()
                self.assertIn("stays down", self.play("say more power"))
                self.assertIn("lift rises", self.play("say counterweight"))
                self.assertIn("complete", self.play("quests"))
                self.reload()
                self.assertIn("stacked homes", self.play("north/map"))
                self.assertEqual(self.game.current_room().id, "stacked_homes_roof")
                self.play("take coil")
                self.reload()
                self.assertIn("stacked_homes_lift_coil", self.game.explorer.inventory)
                self.play("south/south/seek home")
                self.assertEqual(self.game.current_room().id, "skerry_landing")
                before = self.game.seed.total_motes_fed
                self.play(choice + " coil")
                self.reload()
                self.play("feed coil/keep coil")
                self.assertEqual(self.game.seed.total_motes_fed - before, 19 if choice == "feed" else 0)
                self.assertEqual(self.game.state["artifacts_status"]["stacked_homes_lift_coil"], "fed" if choice == "feed" else "kept")
                bonus = zones.use_bonus(self.game.state, "upgrade")
                if choice == "keep":
                    self.assertIn("lift coil", bonus.lower())
                    self.reload()
                    self.assertIsNone(zones.use_bonus(self.game.state, "upgrade"))
                else:
                    self.assertIsNone(bonus)
