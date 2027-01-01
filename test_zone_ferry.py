"""A contributor zone must work through typed commands and real temporary slots."""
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


class FerryTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(3)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.new_game()
        self.play("skip", "east", "south")

    def play(self, *lines):
        out = io.StringIO()
        with redirect_stdout(out):
            for line in lines:
                self.game.handle_command(*parser.parse(line))
        return out.getvalue()

    def reload(self):
        self.play("save")
        slot = save._slot_name_for(self.game.state["world_seed_name"])
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.load(slot)

    def retrieve(self):
        bring_into_view(self.game, "last_ferry")
        self.assertIn("ferry bell", self.play("seek"))
        self.play("seek ferry bell", "north", "south", "east", "down")
        self.assertEqual(self.game.current_room().id, "ferry_hold")
        for cmd in ("map", "map last ferry", "map all"):
            self.assertIn("The Last Ferry", self.play(cmd))
        self.assertIn("16 motes", self.play("look reel"))
        self.play("take reel")
        self.reload()
        self.assertIn("ferry_reel", self.game.explorer.inventory)
        self.play("up", "west", "seek home")
        self.assertEqual(self.game.current_room().id, "skerry_landing")

    def test_keep(self):
        self.retrieve()
        before = self.game.seed.total_motes_fed
        self.play("keep reel")
        self.reload()
        self.play("keep reel", "feed reel")
        self.assertEqual(self.game.current_room().items.count("rope"), 2)
        self.assertEqual(self.game.seed.total_motes_fed, before)
        self.assertEqual(self.game.state["zones_cleared"], 1)

    def test_feed(self):
        self.retrieve()
        before = self.game.seed.total_motes_fed
        self.play("feed reel")
        self.reload()
        self.play("feed reel", "keep reel")
        self.assertNotIn("rope", self.game.current_room().items)
        self.assertEqual(self.game.seed.total_motes_fed, before + 16)
        self.assertIsNone(self.game.artifacts_db["ferry_reel"]["location"])
        self.assertEqual(self.game.state["zones_cleared"], 1)

    def test_old_world(self):
        with patch.object(save, "_add_zones"):
            self.game = Game()
            with redirect_stdout(io.StringIO()):
                self.game.new_game()
            self.play("skip", "east", "south")
        old = self.game.state["zone_artifacts"].copy()
        self.assertNotIn("last_ferry", old)
        self.reload()
        self.assertEqual(self.game.state["zone_artifacts"]["last_ferry"], "ferry_reel")
        for zone, choice in old.items():
            self.assertEqual(self.game.state["zone_artifacts"][zone], choice)
        self.retrieve()
