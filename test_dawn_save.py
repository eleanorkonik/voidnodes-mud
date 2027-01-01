"""Closing a terminal between turns must keep the last completed day."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import save
from main import Game


class DawnSaveTests(unittest.TestCase):
    def setUp(self):
        from test_first_rooms import fixed_sky
        fixed_sky(self)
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
            self.game.cmd_skip([])

    def play(self, *lines):
        # EOF and QUIT both save. Stop at the next prompt without either.
        output = io.StringIO()
        with redirect_stdout(output), patch("builtins.input", side_effect=[*lines, SystemExit]):
            with self.assertRaises(SystemExit):
                self.game.run()
        return output.getvalue()

    def reload(self, slot="tuft"):
        game = Game()
        with redirect_stdout(io.StringIO()):
            game.load(slot)
        return game

    def test_three_trips_without_switching(self):
        self.play("east", "south", *(["seek dead ship", "seek home"] * 3))
        home = self.reload()
        self.assertEqual(home.state["day"], 4)
        self.assertEqual(home.current_room().id, "skerry_landing")
        self.assertEqual(home.seed.motes, self.game.seed.motes)

    def test_each_rest_saves_the_selected_slot_and_seat(self):
        self.play("switch steward")
        save.save_game(self.game.state, slot_name="copy")
        self.game = self.reload("copy")
        self.play("players 3", "pass 2")
        with patch.object(self.game, "save_game", wraps=self.game.save_game) as write:
            self.play("look", "3x rest", "look")
            self.assertEqual(write.call_count, 3)
        home = self.reload("copy")
        self.assertEqual(home.state["day"], 4)
        self.assertEqual(home.state["current_phase"], "steward")
        self.assertEqual(home.state["shared_turns"], {"active": 2, "count": 3})
        self.assertEqual(self.reload().state["day"], 1)

    def test_failed_write_stops_repeat_and_allows_retry(self):
        with patch("engine.save.os.replace", side_effect=OSError("private path")):
            log = self.play("3x rest")
        self.assertIn("The day did not save.", log)
        self.assertNotIn("private path", log)
        self.assertEqual(self.game.state["day"], 2)
        self.assertEqual(self.reload().state["day"], 1)
        self.play("save")
        self.assertEqual(self.reload().state["day"], 2)

    def test_rescue_from_a_choice_only_saves_a_living_seed(self):
        game = self.game
        for spare in (1, 0):
            with self.subTest(spare=spare):
                day = game.state["day"]
                game.in_compel = True
                game.compel_data = {"_environmental": True, "aspect": "Ice", "text": "Thin ice.",
                                    "accept_text": "Ice cracks.", "stress": 99}
                game.seed.motes = game.seed.extraction_cost(game.state["extractions"]) + spare
                with patch.object(game.explorer, "apply_damage", return_value=(True, None)):
                    if spare:
                        self.play("accept")
                    else:
                        with redirect_stdout(io.StringIO()), patch("builtins.input", side_effect=["accept"]):
                            game.run()
                self.assertEqual(game.state["day"], day + 1)
                self.assertEqual(game.seed.alive, bool(spare))
                self.assertEqual(self.reload().state["day"], day + spare)
