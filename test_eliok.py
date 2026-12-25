"""A find on the wreck gives the steward one lasting choice."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save
from live import LiveGame, Session
from main import Game


class EliokTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(27)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)
        self.g = Game()
        with redirect_stdout(io.StringIO()):
            self.g.new_game()
        self.play("skip")
        self.g.state["zone_artifacts"]["frozen_wreck"] = "eliok_house"
        self.g.explorer.inventory.append("eliok_house")
        self.g._move_artifact("eliok_house", "inventory", "explorer")

    def play(self, *lines):
        with redirect_stdout(io.StringIO()) as out:
            for line in lines:
                self.g.handle_command(*parser.parse(line))
        return out.getvalue()

    def reload(self):
        self.play("save")
        self.g = Game()
        with redirect_stdout(io.StringIO()):
            self.g.load("tuft")

    def test_shelter_keeps_extra_beds_through_upgrade(self):
        cap = self.g.skerry.population_cap()
        self.play("keep eliok house", "plant house by shelter")
        self.assertEqual(self.g.skerry.population_cap(), cap)
        self.assertNotIn("eliok_house", self.g.explorer.inventory)
        self.play("players 2", "pass 2", "switch steward")
        self.assertIn("PLANT HOUSE", self.play("help"))
        self.assertIn("two beds", self.play("rest", "look house"))
        self.play("plant the eliok house by the shelter", "plant house by shelter")
        self.reload()
        self.assertEqual(self.g.skerry.population_cap(), cap + 2)
        self.assertIn("Beds taken: 0/4", self.play("check shelter"))
        self.g.steward.inventory[:] = ["metal_scraps"] * 3 + ["torn_fabric"] * 2
        with patch("engine.dice.roll_4df", return_value=[1] * 4):
            self.play("upgrade shelter")
        self.reload()
        self.assertIn("Beds taken: 0/6", self.play("check shelter"))
        self.assertIn("Eliok", self.play("rest", "look"))
        self.assertNotIn("PLANT HOUSE", self.play("help"))

    def test_garden_waits_then_helps_one_unripe_crop(self):
        self.play("keep house", "switch steward")
        self.assertIn("no garden", self.play("plant house by garden"))
        self.g.state["recruited_npcs"] = ["emmy"]
        self.g.npcs_db["emmy"]["recruited"] = True
        self.g.steward.inventory.extend(["basic_tools", "feral_tuber", "reef_grain", "biodome_wheat"])
        self.play("build garden north of junkyard", "plant reef 1", "plant wheat 2",
                  "plant house by garden", "plant house by shelter")
        self.reload()
        self.assertIn("Beds taken: 0/2", self.play("check shelter"))
        plots = [self.g.skerry.get_plot(n)["plant"] for n in (1, 2)]
        for plant in plots:
            plant.update(growth=0, growth_needed=3)
        self.assertIn("dryad", self.play("rest"))
        self.assertEqual([p["growth"] for p in plots], [2, 1])
        self.play("rest")
        self.assertEqual([p["growth"] for p in plots], [3, 3])
        self.assertNotIn("dryad", self.play("rest"))

    def test_old_keep_can_still_choose(self):
        self.g.state["artifacts_status"]["eliok_house"] = "kept"
        self.reload()
        self.play("switch steward", "plant house in shelter")
        self.reload()
        self.assertIn("Beds taken: 0/4", self.play("check shelter"))
        self.assertNotIn("eliok_house", self.g.explorer.inventory)
        self.assertIsNone(self.g.artifacts_db["eliok_house"]["location"])

    def test_feed_stays_a_separate_choice(self):
        before = self.g.seed.motes
        self.play("feed eliok house", "switch steward", "plant house by shelter")
        self.reload()
        self.assertEqual(self.g.seed.motes, before + 25)
        self.assertEqual(self.g.state["artifacts_status"]["eliok_house"], "fed")
        self.assertIn("Beds taken: 0/2", self.play("check shelter"))
        self.assertNotIn("PLANT HOUSE", self.play("help"))

    def test_old_stock_text_changes_but_custom_text_survives(self):
        house = self.g.artifacts_db["eliok_house"]
        house.update(save._OLD_ELIOK)
        house["description"] = "A blue roof."
        self.reload()
        self.assertIn("A blue roof.", self.play("look house"))
        self.assertIn("two beds", self.play("keep house"))

    def test_live_stewards_share_one_choice(self):
        self.play("save")
        game = LiveGame()
        with redirect_stdout(io.StringIO()):
            game.load("tuft")
        game.running = True
        game.state["live_roles"] = {"1": "explorer", "2": "steward", "3": "steward"}
        session = Session(game)

        def play(seat, line):
            return session.turn(seat, line, session.view(seat))

        play("1", "keep house")
        play("2", "dig a garden north of junkyard")
        play("2", "plant house by shelter")
        play("3", "plant house by garden")
        with redirect_stdout(io.StringIO()):
            self.g.load("tuft")
        self.assertEqual(self.g.skerry.get_room("skerry_shelter").recruit_beds, 4)
        self.assertFalse(self.g.skerry.get_room("skerry_garden").eliok_house)
