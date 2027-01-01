"""Play mysteries through the command parser with real throwaway slots."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save
from main import Game
from test_first_rooms import bring_into_view


class MysteryTrips(unittest.TestCase):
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

    def play(self, lines):
        with redirect_stdout(io.StringIO()) as out:
            for line in lines.split("/"):
                self.game.handle_command(*parser.parse(line))
        return out.getvalue().lower()

    def reload(self):
        self.play("save")
        slot = save._slot_name_for(self.game.state["world_seed_name"])
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.load(slot)

    def test_apple_slope(self):
        for choice in ("keep", "feed"):
            with self.subTest(choice=choice):
                with patch.object(save, "_add_zones"):
                    self.start()
                self.reload()
                bring_into_view(self.game, "apple_slope")
                self.assertIn("apple slope", self.play("seek"))
                self.assertNotIn("red trail", self.play("quests"))
                self.play("seek apple slope/north")
                self.assertIn("red trail", self.play("quests"))
                self.assertIn("guards", self.play("north"))
                self.assertIn("clear", self.play("point at the red apple"))
                self.assertIn("white and sweet", self.play("west"))
                self.assertIn("red juice", self.play("east/east"))
                self.assertIn("hiss", self.play("west/say gold"))
                self.reload()
                self.assertIn("thief", self.play("quests"))
                self.assertIn("bear", self.play("watch spring"))
                self.assertIn("jaw", self.play("point at the crack"))
                self.assertIn("complete", self.play("quests"))
                self.reload()
                self.assertIn("hill pip", self.play("north/map"))
                self.play("take pip/south/south/seek home")
                self.assertEqual(self.game.current_room().id, "skerry_landing")
                before = self.game.seed.total_motes_fed
                self.play(choice + " pip")
                self.reload()
                self.play("keep pip/feed pip")
                self.assertEqual(self.game.seed.total_motes_fed - before, 19 if choice == "feed" else 0)
                self.assertEqual(self.game.current_room().items.count("seeds"), 2 if choice == "keep" else 0)

    def test_ferry_does_not_require_the_side_story(self):
        self.start()
        bring_into_view(self.game, "last_ferry")
        self.assertIn("small boot", self.play("seek ferry"))
        self.assertIn("spits", self.play("use coin"))
        self.assertIn("free", self.play("north"))
        self.assertIn("two heels", self.play("south/send the boot"))
        self.reload()
        self.assertIn("dance", self.play("look"))
        self.assertNotIn("two heels", self.play("use boot"))
