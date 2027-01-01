"""Dusk Creel through the parser, with two endings and temporary saves."""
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


ZONE = "dusk_creel"
LOOP = "dusk_creel_hill_loop"


class DuskCreelTrips(unittest.TestCase):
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
            for command in commands.split("/"):
                self.game.handle_command(*parser.parse(command))
        return " ".join(out.getvalue().lower().split())

    def reload(self):
        self.play("save")
        slot = save._slot_name_for(self.game.state["world_seed_name"])
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.load(slot)

    def retrieve(self, last_move):
        bring_into_view(self.game, "dusk_creel")
        self.assertIn("dusk creel", self.play("seek"))
        graft = self.game.state["zones"][ZONE]["graft"]
        self.assertEqual(graft["cost"], 40)
        self.assertTrue(graft["needs_pond"])
        self.assertIn("six feet", self.play("seek Dusk Creel"))
        self.assertIn("fallen clear", self.play("look through the cut"))
        self.assertIn("give a root a sip", self.play("look inside the small door"))
        self.assertIn("upside down", self.play("look down the hall"))
        self.assertIn("dusk creel", self.play("map"))
        self.assertIn("small fist", self.play("look knob"))
        self.assertIn("still there", self.play("turn the knob"))
        self.assertIn("two small knocks", self.play("look"))
        call = "is there anybody out there?"
        self.assertIn(call, self.play("look"))
        self.assertIn(call, self.play("quests"))
        self.reload()
        self.assertIn(call, self.play("quests"))
        if last_move == "tap twice":
            self.assertIn("bare foot", self.play("open door"))
        else:
            self.assertIn("bare foot", self.play("knock on the door"))
        self.reload()
        self.assertIn("all six legs", self.play("look reel"))
        self.assertIn("red bow", self.play("east"))
        journal = self.play("quests")
        self.assertNotIn(call, journal)
        self.assertIn("six feet of bank", journal)
        self.assertIn("same wave", self.play("east"))
        self.assertEqual(self.game.current_room().id, "dusk_creel_float")
        self.assertIn("cheeks full", self.play("look cork"))
        self.assertIn("seven slow notes", self.play("look under cork"))
        self.assertIn("big as a house", self.play("look rice"))
        self.assertIn("wet stockings", self.play("look shoes"))
        self.play("fish")
        pool = self.game.current_room().resources
        self.assertEqual(pool["fish_water"], "wild")
        self.assertEqual(pool["fish_cast_day"], self.game.state["day"])
        self.assertIn("shy", self.play("fish stock"))
        self.assertIn("wicker", self.play("west"))
        self.assertIn("red loops", self.play("look cork"))
        self.assertIn("folded note", self.play("look in reel"))
        self.assertIn("brass six", self.play("look thread"))
        self.assertIn("wine on a train", self.play("look screw"))
        self.assertIn("whistle", self.play("read folded note"))
        self.assertIn("green blade", self.play("look grass seed"))
        self.assertIn("blackbird", self.play("look blade"))
        self.assertIn("small ear", self.play("tie knot"))
        self.assertIn("small ear", self.play("tickle fingers"))
        self.assertIn("shoe", self.play("hint"))
        self.assertIn("wrist", self.play("tie a bow back"))
        self.assertIn("two thumbs", self.play("quests"))
        self.assertIn("far strand", self.play("north"))
        self.assertIn("bean", self.play("look in pocket"))
        self.assertIn("green arms", self.play("look bean"))
        self.assertIn("groove", self.play("look dip"))
        self.assertIn("stand on a box", self.play("look groove"))
        self.assertIn("perch", self.play("lift near strand"))
        self.assertIn("little perch", self.play("lift finger"))
        self.play("lift far strand and near strand")
        self.assertIn("two thumbs", self.play("quests"))
        self.reload()
        self.assertIn("far strand", self.play("look"))
        self.assertIn("hills stay up", self.play("lift both thumbs"))
        self.assertIn("let the onion hear", self.play("quests"))
        self.assertIn("two peaks", self.play("north"))
        self.assertIn("green window", self.play("look over fence"))
        self.assertIn("green steps", self.play("west"))
        self.assertIn("comb", self.play("look hollow"))
        self.assertIn("five fingers", self.play("look"))
        if last_move == "tap twice":
            self.assertIn("louder", self.play("tap twice"))
            self.reload()
            self.assertIn("your pillow", self.play("hint"))
            self.assertIn("rings twice", self.play("press my ear to the board"))
        else:
            self.assertIn("sound of your heart", self.play("lie flat"))
        self.assertIn("old loop", self.play("quests"))
        self.assertIn("pear is ripe", self.play("south"))
        self.assertIn("wet leaf", self.play("west"))
        self.assertEqual(self.game.current_room().id, "dusk_creel_eye")
        self.assertIn("held the dip", self.play("look dents"))
        self.assertIn("lost tooth", self.play("tie ends"))
        self.assertIn("long wait", self.play("look pulse"))
        self.assertIn("old loop", self.play("quests"))
        self.assertIn("lick it off", self.play("look pear"))
        self.assertIn("sits up in bed", self.play("look core"))
        joined = self.play(last_move)
        self.assertIn("sweet side back", joined)
        self.assertIn("nowhere left", joined)
        self.assertIn("same pulse", joined)
        self.assertIn("hill loop", joined)
        self.assertEqual(self.game.current_room().id, "dusk_creel_eye")
        after = self.play("look")
        self.assertIn("only the stem", after)
        self.assertIn("pear seed", after)
        self.assertNotIn("pear is ripe", after)
        self.assertIn("waits for you", self.play("look pulse"))
        self.assertIn("sits up in bed", self.play("look pear"))
        self.assertIn("complete", self.play("quests"))
        self.reload()
        self.assertIn("hill loop", self.play("west"))
        self.assertEqual(self.game.current_room().id, "dusk_creel_cuff")
        self.assertIn("draw it down", self.play("look pear"))
        self.assertIn("dusk creel", self.play("map Dusk Creel"))
        description = self.play("look Hill Loop")
        self.assertIn("fishing roll", description)
        self.assertIn("7 motes", description)
        self.play("take Hill Loop")
        self.reload()
        self.assertIn(LOOP, self.game.explorer.inventory)
        self.assertIn("thirteen teeth", self.play("east/north/look hollow"))
        self.play("east/south/south/west")
        self.assertIn("in your elbow", self.play("look knuckles"))
        self.play("seek home")
        self.assertEqual(self.game.current_room().id, "skerry_landing")

    def decide(self, choice, status, motes, fragment):
        before = self.game.seed.total_motes_fed
        self.assertIn(fragment, self.play(choice + " Hill Loop"))
        self.reload()
        self.play("keep Hill Loop/feed Hill Loop")
        self.assertEqual(self.game.state["artifacts_status"][LOOP], status)
        self.assertEqual(self.game.seed.total_motes_fed, before + motes)
        self.assertEqual(self.game.state["zones_cleared"], 1)
        self.assertNotIn(LOOP, self.game.explorer.inventory)

    def test_fresh_keep(self):
        self.start()
        self.retrieve("bite pear")
        self.decide("keep", "kept", 0, "two small taps")
        self.assertIn("hill loop", zones.use_bonus(self.game.state, "fish").lower())
        self.reload()
        self.assertIsNone(zones.use_bonus(self.game.state, "fish"))
        self.play("switch steward")
        before = self.game.seed.motes
        self.assertIn("75 motes", self.play("graft Dusk Creel"))
        self.assertEqual(self.game.seed.motes, before)

    def test_old_world_feed(self):
        with patch.object(save, "_add_zones"):
            self.start()
        old = self.game.state["zone_artifacts"].copy()
        self.assertNotIn(ZONE, old)
        self.reload()
        self.assertEqual(self.game.state["zone_artifacts"][ZONE], LOOP)
        for zone, choice in old.items():
            self.assertEqual(self.game.state["zone_artifacts"][zone], choice)
        self.retrieve("tap twice")
        self.decide("feed", "fed", 7, "seven red lights")
        self.assertIsNone(zones.use_bonus(self.game.state, "fish"))
        self.assertIsNone(self.game.artifacts_db[LOOP]["location"])
