"""Focused regression coverage for Weigh Gate. Uses throwaway slots only."""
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


class WeighGateTrips(unittest.TestCase):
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
                bring_into_view(self.game, "weigh_gate")
                self.assertIn("weigh gate", self.play("seek"))
                self.assertNotIn("a weight too much", self.play("quests"))
                self.play("seek weigh gate/north")
                self.assertEqual(self.game.current_room().id, "weigh_gate_scale")
                self.assertIn("wrong weight", self.play("north"))
                self.assertIn("stays at two", self.play("say air"))
                self.assertIn("bar leans", self.play("west"))
                self.assertIn("red tear", self.play("east/east"))
                self.assertIn("reads zero", self.play("west/move the bar"))
                self.reload()
                self.assertIn("asks for proof", self.play("say pay"))
                self.assertIn("opens the gate", self.play("show the ticket"))
                self.assertIn("complete", self.play("quests"))
                self.reload()
                self.assertIn("weigh gate", self.play("north/map"))
                self.assertEqual(self.game.current_room().id, "weigh_gate_garden")
                self.play("take even scale")
                self.reload()
                self.assertIn("weigh_gate_even_scale", self.game.explorer.inventory)
                self.play("south/south/seek home")
                self.assertEqual(self.game.current_room().id, "skerry_landing")
                before = self.game.seed.total_motes_fed
                self.play(choice + " even scale")
                self.reload()
                self.play("feed even scale/keep even scale")
                self.assertEqual(self.game.seed.total_motes_fed - before, 17 if choice == "feed" else 0)
                self.assertEqual(self.game.state["artifacts_status"]["weigh_gate_even_scale"], "fed" if choice == "feed" else "kept")
                bonus = zones.use_bonus(self.game.state, "craft")
                if choice == "keep":
                    self.assertIn("even scale", bonus.lower())
                    self.reload()
                    self.assertIsNone(zones.use_bonus(self.game.state, "craft"))
                else:
                    self.assertIsNone(bonus)
