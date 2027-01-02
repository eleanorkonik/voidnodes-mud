"""Regression tests for White Steps playtest choices."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save
from main import Game


class WhiteStepsTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(42)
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

    def test_white_steps_island_discovery_and_choices(self):
        self.play("switch steward", "build small garden north of junkyard", "north", "plant vine", "rest", "rest", "rest", "harvest", "craft rope")
        self.play("south", "west", "give rope to explorer", "switch explorer")
        self.play("east", "south", "seek white steps")
        self.assertEqual(self.g.current_room().id, "ws_shore")
        
        # First pass choice: look at basket, probe pool, pull basket, use rope on basket
        self.assertIn("loop", self.play("look at the basket"))
        self.assertIn("clink", self.play("probe pool"))
        self.assertIn("hand", self.play("pull the basket"))
        self.play("use rope on basket")
        self.assertIn("basic_tools", self.g.current_room().items)
        self.assertNotIn("rope", self.g.explorer.inventory)
        self.play("north", "take feather", "south", "take tools", "seek home")
        self.play("keep feather", "north", "north", "give tools to steward")
        self.reload()
        self.assertEqual(self.g.steward.inventory.count("basic_tools"), 1)
        self.play("south", "south")
        self.assertIn("by the fire", self.play("look"))
    def test_white_steps_alternate_choice(self):
        self.play("switch steward", "build small garden north of junkyard", "north", "plant vine", "rest", "rest", "rest", "harvest", "craft rope")
        self.play("south", "west", "give rope to explorer", "switch explorer")
        self.play("east", "south", "seek white steps")
        self.assertEqual(self.g.current_room().id, "ws_shore")
        self.assertIn("basket", self.play("look"))
        self.assertIn("clink", self.play("probe pool"))
        self.play("tie rope to the loop")
        self.play("north", "take feather", "south", "seek home")
        self.play("keep feather", "north", "north")
        self.reload()
        self.assertNotIn("basic_tools", self.g.steward.inventory)
        self.play("south", "south")
        self.assertIn("by the fire", self.play("look"))
