"""Silk School through the parser, with a fresh world and an older save."""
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


COCOON = "silk_school_gold_cocoon"
QUEST = "zone:silk_school"


class SilkSchoolTrips(unittest.TestCase):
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

    def retrieve(self, tickle="tickle man", greeting="stick my tongue out"):
        bring_into_view(self.game, "silk_school")
        self.assertIn("silk school", self.play("seek"))
        self.assertIn("white milk", self.play("seek Silk School"))
        self.assertIn("twelve different hands", self.play("look sign"))
        self.assertIn("no class till", self.play("look"))
        self.assertIn("peeled pear", self.play("examine roots"))
        self.assertIn("silk school", self.play("map"))
        self.assertIn("round window", self.play("look through door"))
        self.assertIn("sums", self.play("taste milk"))
        self.assertIn("your breath", self.play("bow"))
        self.assertIn("in pink", self.play("look slate"))
        self.assertNotIn(QUEST, self.game.state.get("quests", {}))
        self.assertIn("twelve little desks", self.play("east"))
        self.assertIn("twice your age", self.play("read board"))
        self.assertIn("try again, dad", self.play("look under board"))
        self.assertIn("cut root", self.play("look"))
        self.assertIn("turn west", self.play("look thread"))
        self.assertIn("points south", self.play("north/look bowls"))
        self.assertIn("in each fold", self.play("east/north/look screen"))
        self.assertIn("little school in the milk", self.play("quests"))
        self.assertIn("no class till", self.play("south/west/south/west"))
        self.assertIn("pink shadow", self.play("look at my tongue"))
        self.assertIn("twelve chairs", self.play(greeting))
        slate = self.play("look slate")
        self.assertIn("he leans right", slate)
        self.assertNotIn("sleeve", slate)
        self.reload()
        self.assertIn("mouths full", self.play("east"))
        self.assertIn("by heart", self.play("quests"))
        self.assertIn("speak at once", self.play("south"))
        self.assertIn("stop being a son", self.play("look bell"))
        self.assertIn("twelve old voices", self.play("look inside bell"))
        self.assertIn("takes the roll", self.play("look clapper"))
        self.assertIn("twelve little desks", self.play("north"))
        self.assertIn("fish", self.play("look hats"))
        self.assertIn("twelve tight lids", self.play("look mouth"))
        fish = self.play("look fish")
        self.assertIn("in at the left ear", fish)
        self.assertIn("out at the right", fish)
        self.assertIn("folded note", self.play("look in cuff"))
        self.assertIn("pink chalk", self.play("read folded note"))
        self.assertIn("smallest desk", self.play("look pink chalk"))
        self.assertIn("19 years", self.play("look under smallest desk"))
        self.assertIn("boot", self.play("ring bell"))
        self.assertIn("boot", self.play("pull thread"))
        self.assertEqual(self.game.state["quests"][QUEST]["step"], 1)
        laugh = self.play(tickle)
        self.assertIn("one squeak", laugh)
        self.assertIn("hiccups", laugh)
        self.assertIn(QUEST, self.game.state["quests"])
        self.assertIn("white grains", self.play("north"))
        self.assertIn("burnt sugar", self.play("taste grains"))
        self.assertIn("want want", self.play("look"))
        self.assertIn("i made them", self.play("wait want"))
        self.assertIn("both words", self.play("third"))
        self.assertIn("both words", self.play("third still"))
        self.assertIn("perfectly still", self.play("look tip of tongue"))
        self.assertIn("salt", self.play("say want still"))
        self.assertIn("pinch of salt", self.play("east"))
        self.assertIn("two lids", self.play("look pot"))
        self.assertIn("the birthday of a boy", self.play("look in sugar pot"))
        self.assertIn("birthday", self.play("look curl of steam"))
        self.assertIn("thumbprint", self.play("west"))
        self.assertIn("little snip", self.play("say still want"))
        self.reload()
        self.assertEqual(self.game.current_room().id, "silk_school_sink")
        self.assertIn("worm eat first", self.play("quests"))
        self.assertIn("if and when", self.play("east/north"))
        self.assertIn("sewn", self.play("north"))
        self.assertEqual(self.game.current_room().id, "silk_school_sill")
        closed_map = self.play("map")
        self.assertIn("lower lip", self.play("say when"))
        self.play("say if only")
        self.assertIn("if and when", self.play("look"))
        self.assertIn("ends in a bite", self.play("hint"))
        self.assertIn("your own", self.play("look in mirror"))
        mirror = self.play("east")
        self.assertIn("top teeth", mirror)
        self.assertIn("he can hear you from the sill", mirror)
        self.assertIn("little green door", self.play("look through hole"))
        self.assertIn("two white marks", self.play("look mouth"))
        self.assertIn("up his sleeve", self.play("look through the keyhole"))
        self.assertIn("lower lip", self.play("west/look mouth"))
        reply = self.play("say if")
        self.assertIn("if you still want me", reply)
        self.assertIn("two ends", reply)
        words = reply.split("'")[1].replace(",", "").rstrip(".").split()
        self.assertEqual(len(words), 12)
        self.assertEqual([i for i, word in enumerate(words, 1) if word == "all"], [7, 12])
        self.assertIn("red sewing silk", self.play("look"))
        self.assertIn("six small feet", self.play("push stem"))
        self.assertIn("fuzzier", self.play("pull short end"))
        self.assertIn("sewn", self.play("north"))
        self.assertIn("loose tail", self.play("look smooth end"))
        self.assertIn("gold cocoon", self.play("pull smooth end"))
        self.assertIn("signed for it", self.play("read letter"))
        self.assertIn("stopped to feel it", self.play("look"))
        self.assertIn("complete", self.play("quests"))
        self.assertNotEqual(closed_map, self.play("map"))
        self.reload()
        self.assertIn("bare leaf rib", self.play("look"))
        market = self.play("north")
        self.assertIn("right ear", market)
        self.assertIn("bones and all", market)
        self.assertIn("little bell", self.play("look thread"))
        self.assertIn("silk school", self.play("map"))
        self.play("south/north")
        self.assertEqual(self.game.current_room().id, "silk_school_market")
        description = self.play("look Gold Cocoon")
        self.assertIn("+1 to one craft roll", description)
        self.assertIn("7 motes", description)
        self.play("take Gold Cocoon")
        self.reload()
        self.assertIn(COCOON, self.game.explorer.inventory)
        self.play("south/south")
        self.assertIn("birthday of a boy", self.play("look steam"))
        self.play("west/south/west/seek home")
        self.assertEqual(self.game.current_room().id, "skerry_landing")

    def decide(self, choice, status, reward):
        before = self.game.seed.total_motes_fed
        ending = self.play(choice + " Gold Cocoon")
        self.assertIn("on your knuckle" if choice == "keep" else "seven green leaves", ending)
        self.reload()
        self.play("keep Gold Cocoon/feed Gold Cocoon")
        self.assertEqual(self.game.seed.total_motes_fed - before, reward)
        self.assertEqual(self.game.state["artifacts_status"][COCOON], status)
        self.assertNotIn(COCOON, self.game.explorer.inventory)
        self.assertEqual(self.game.state["zones_cleared"], 1)

    def test_fresh_keep(self):
        self.start()
        self.retrieve("tickle myself", "stick tongue")
        self.decide("keep", "kept", 0)
        self.play("switch steward")
        self.assertIn("missing materials", self.play("craft basic tools"))
        self.assertIn("gold cocoon", zones.use_bonus(self.game.state, "craft").lower())
        self.reload()
        self.assertIsNone(zones.use_bonus(self.game.state, "craft"))

    def test_old_world_feed(self):
        with patch.object(save, "_add_zones"):
            self.start()
        old = self.game.state["zone_artifacts"].copy()
        self.assertNotIn("silk_school", old)
        self.reload()
        choices = self.game.state["zone_artifacts"]
        self.assertEqual(choices["silk_school"], COCOON)
        for zone, artifact in old.items():
            self.assertEqual(choices[zone], artifact)
        self.retrieve()
        self.decide("feed", "fed", 7)
        self.assertIsNone(self.game.artifacts_db[COCOON]["location"])
        self.assertIsNone(zones.use_bonus(self.game.state, "craft"))
