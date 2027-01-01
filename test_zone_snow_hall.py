"""Snow Hall through typed commands and temporary save slots."""
import io
import random
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save
from main import Game
from test_first_rooms import bring_into_view


NAIL = "snow_hall_thaw_nail"
TITLE = "the short way home"


class SnowHallTrips(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(3)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)

    def start(self):
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.new_game()
        self.play("skip/east/south")

    def play(self, commands):
        with redirect_stdout(io.StringIO()) as out:
            for command in commands.split("/"):
                self.game.handle_command(*parser.parse(command))
        return " ".join(out.getvalue().lower().split())

    def reload(self):
        self.play("save")
        slot = save._slot_name_for(self.game.state["world_seed_name"])
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.load(slot)

    def retrieve(self, turn="TURN THE BOOTS ROUND"):
        self.assertEqual(self.game.state["zone_artifacts"]["snow_hall"], NAIL)
        bring_into_view(self.game, "snow_hall")
        self.assertIn("snow hall", self.play("seek"))
        self.assertNotIn(TITLE, self.play("quests"))
        fare = self.game.seed.motes
        self.play("seek snow hall")
        self.assertEqual(self.game.seed.motes, fare - 1)
        self.assertEqual(self.game.current_room().id, "snow_hall_step")
        self.assertIn("sixty rings", self.play("look"))
        self.assertIn("every tenth ring", self.play("look at rings"))
        self.assertIn("rest of the stairs", self.play("look at screw"))
        self.assertIn("before her heel came down", self.play("look print"))
        self.assertIn("five nails", self.play("look under the step"))
        self.assertIn("snow hall", self.play("map"))
        self.play("seek home")
        self.assertEqual(self.game.current_room().id, "skerry_landing")
        self.assertEqual(self.game.seed.motes, fare - 1)
        self.play("seek snow hall/north")
        self.assertIn("toes point out", self.play("look"))
        boots = self.play("LOOK IN BOOTS")
        self.assertIn("long white hill", boots)
        self.assertIn("seen from the back", boots)
        self.assertIn("two clicks come back", self.play("look buckle"))
        self.assertIn("other goes up", self.play("look tracks"))
        self.assertIn("half circles", self.play("hint"))
        self.assertIn("claws", self.play("turn boots out"))
        self.assertIn("heels hold fast", self.play("turn boots sideways"))
        self.assertIn("toes point out", self.play("look"))
        self.assertIn("tight as a drum", self.play("north/north"))
        self.assertEqual(self.game.current_room().id, "snow_hall_road")
        self.assertIn("clothespin", self.play("east"))
        self.assertIn("rubs her eye", self.play("look houses"))
        self.play("west/south")
        self.assertIn("rides it backward", self.play(turn))
        self.assertIn("snow still fills it", self.play("look crow"))
        self.assertIn("both sides", self.play("look hill"))
        self.assertIn("coat check", self.play("quests"))
        self.reload()
        self.assertNotIn("toes point out", self.play("look"))
        self.assertIn("rolled up tight", self.play("look in the boots"))
        self.assertIn("other sock", self.play("look in sock"))
        self.assertIn("top of your head", self.play("look in other pocket"))
        self.assertIn("supper by it", self.play("look plates"))
        self.assertIn("we take the weather too", self.play("west"))
        self.assertIn("chalk", self.play("look hook"))
        self.assertIn("crow ducks", self.play("ring bell"))
        self.assertIn("spits the tag back", self.play("clip road tag"))
        self.assertIn("road falls flat", self.play("leave the hill behind"))
        self.assertIn("two sets of tracks", self.play("look hook"))
        mile = self.play("north")
        self.assertIn("three long loops", mile)
        self.assertIn("glasses", mile)
        self.assertIn("slack hump", self.play("east"))
        self.assertIn("hole for hole", self.play("look stripes"))
        self.assertIn("little older", self.play("cut road"))
        self.assertIn("snaps shut", self.play("PINCH HILL"))
        self.assertIn("complete", self.play("quests"))
        self.assertIn("two boots", self.play("look"))
        self.assertIn("shears", self.play("north"))
        self.assertIn("blue paint", self.play("look door"))
        self.assertIn("bow is still tied", self.play("look at the laces"))
        self.assertIn("on the toes", self.play("look under chair"))
        self.assertIn("takes the lead", self.play("look at my feet"))
        self.assertIn("kettle", self.play("look in sink"))
        self.assertIn("still warm", self.play("look cup"))
        self.assertIn("sees you and stops", self.play("look out window"))
        self.assertEqual(self.game.current_room().id, "snow_hall_kitchen")
        for command in ("map", "map snow hall", "map all"):
            self.assertIn("snow hall", self.play(command))
        self.assertIn("8 motes", self.play("look Thaw Nail"))
        self.play("south/south/south/seek home")
        self.assertEqual(self.game.current_room().id, "skerry_landing")
        self.play("seek snow hall")
        self.assertEqual(self.game.current_room().id, "snow_hall_step")
        self.assertIn("two boots", self.play("north/north"))
        self.play("north/take Thaw Nail")
        self.reload()
        self.assertIn(NAIL, self.game.explorer.inventory)
        self.play("south/south/south/seek home")
        self.assertEqual(self.game.current_room().id, "skerry_landing")

    def decide(self, choice, status, motes, supplies):
        before = self.game.seed.total_motes_fed
        expected = Counter(self.game.current_room().items) + Counter(supplies)
        self.play(choice + " Thaw Nail")
        self.reload()
        self.play("keep Thaw Nail/feed Thaw Nail")
        self.assertEqual(self.game.state["artifacts_status"][NAIL], status)
        self.assertNotIn(NAIL, self.game.explorer.inventory)
        self.assertEqual(self.game.seed.total_motes_fed, before + motes)
        self.assertEqual(Counter(self.game.current_room().items), expected)
        self.assertEqual(self.game.state["zones_cleared"], 1)

    def test_fresh_keep_and_build(self):
        self.start()
        self.retrieve()
        self.decide("keep", "kept", 0, ["frozen_water", "crystal_shards", "crystal_shards"])
        self.play("switch steward/south/south")
        self.assertIn("built: water collection", self.play("build water collection east of shelter"))
        self.reload()
        self.assertTrue(self.game.skerry.has_structure("water_collection"))

    def test_old_world_feed(self):
        with patch.object(save, "_add_zones"):
            self.start()
        old = self.game.state["zone_artifacts"].copy()
        self.assertNotIn("snow_hall", old)
        self.reload()
        for zone, choice in old.items():
            self.assertEqual(self.game.state["zone_artifacts"][zone], choice)
        self.retrieve("turn them round")
        self.decide("feed", "fed", 8, [])
        self.assertIsNone(self.game.artifacts_db[NAIL]["location"])


if __name__ == "__main__":
    unittest.main()
