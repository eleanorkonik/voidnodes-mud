"""Train zone regression with synthetic temporary saves only."""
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


class LastRailTrips(unittest.TestCase):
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
        return " ".join(out.getvalue().lower().split())

    def reload(self):
        self.play("save")
        slot = save._slot_name_for(self.game.state["world_seed_name"])
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.load(slot)

    def test_cargo_and_both_rewards(self):
        for choice in ("keep", "feed"):
            with self.subTest(choice=choice):
                with patch.object(save, "_add_zones"):
                    self.start()
                self.reload()
                bring_into_view(self.game, "last_rail")
                self.assertIn("last rail", self.play("seek"))
                self.assertNotIn("for the sick", self.play("quests"))
                self.play("seek last rail/north")
                self.assertEqual(self.game.current_room().id, "last_rail_freight")
                self.assertIn("not found its box", self.play("north"))
                self.assertIn("spare gear", self.play("say blue crate"))
                self.assertIn("red square: clinic", self.play("west"))
                self.assertIn("two tired folk", self.play("east/east"))
                self.assertIn("medicine boxes", self.play("west/say red square"))
                self.reload()
                self.assertIn("two cards", self.play("say one"))
                self.assertIn("spare is yours", self.play("say two boxes"))
                self.assertIn("complete", self.play("quests"))
                self.reload()
                self.assertIn("last rail", self.play("north/map"))
                self.assertEqual(self.game.current_room().id, "last_rail_clinic")
                self.play("take medicine box")
                self.reload()
                self.assertIn("last_rail_medicine_box", self.game.explorer.inventory)
                self.play("south/south/seek home")
                self.assertEqual(self.game.current_room().id, "skerry_landing")
                before = self.game.seed.total_motes_fed
                self.play(choice + " medicine box")
                self.reload()
                self.play("feed medicine box/keep medicine box")
                self.assertEqual(self.game.seed.total_motes_fed - before, 20 if choice == "feed" else 0)
                self.assertEqual(self.game.state["artifacts_status"]["last_rail_medicine_box"], "fed" if choice == "feed" else "kept")
                bonus = zones.use_bonus(self.game.state, "heal")
                if choice == "keep":
                    self.assertIn("medicine box", bonus.lower())
                    self.reload()
                    self.assertIsNone(zones.use_bonus(self.game.state, "heal"))
                else:
                    self.assertIsNone(bonus)
