"""Focused regression coverage for Bell Court. Uses throwaway slots only."""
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


class BellCourtTrips(unittest.TestCase):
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
                bring_into_view(self.game, "bell_court")
                self.assertIn("bell court", self.play("seek"))
                self.assertNotIn("one voice each", self.play("quests"))
                self.play("seek bell court/north")
                self.assertEqual(self.game.current_room().id, "bell_court_square")
                self.assertIn("count is in doubt", self.play("north"))
                self.assertIn("one mark", self.play("say bell"))
                self.assertIn("three notes", self.play("west"))
                self.assertIn("three doors", self.play("east/east"))
                self.assertIn("one blow makes one note", self.play("west/point at the pipe"))
                self.reload()
                self.assertIn("not had a turn", self.play("say red stones"))
                self.assertIn("doors swing wide", self.play("say one stone per home"))
                self.assertIn("complete", self.play("quests"))
                self.reload()
                self.assertIn("bell court", self.play("north/map"))
                self.assertEqual(self.game.current_room().id, "bell_court_hall")
                self.play("take weight")
                self.reload()
                self.assertIn("bell_court_fair_weight", self.game.explorer.inventory)
                self.play("south/south/seek home")
                self.assertEqual(self.game.current_room().id, "skerry_landing")
                before = self.game.seed.total_motes_fed
                self.play(choice + " weight")
                self.reload()
                self.play("feed weight/keep weight")
                self.assertEqual(self.game.seed.total_motes_fed - before, 18 if choice == "feed" else 0)
                self.assertEqual(self.game.state["artifacts_status"]["bell_court_fair_weight"], "fed" if choice == "feed" else "kept")
                bonus = zones.use_bonus(self.game.state, "upgrade")
                if choice == "keep":
                    self.assertIn("fair weight", bonus.lower())
                    self.reload()
                    self.assertIsNone(zones.use_bonus(self.game.state, "upgrade"))
                else:
                    self.assertIsNone(bonus)
