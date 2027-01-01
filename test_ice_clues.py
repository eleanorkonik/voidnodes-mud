"""Walk the Frozen Wreck without putting the prize in a player's pack."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save
from main import Game


class IceClues(unittest.TestCase):
    def setUp(self):
        from test_first_rooms import fixed_sky
        fixed_sky(self)
        self.addCleanup(random.setstate, random.getstate())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)

    def play(self, *lines):
        with redirect_stdout(io.StringIO()) as out:
            for line in lines:
                self.game.handle_command(*parser.parse(line))
        return out.getvalue()

    def trip(self, seed):
        random.seed(seed)
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.new_game()
        self.play("skip", "east", "south", "seek ice", "east", "north")
        return self.play("north")

    def reload(self):
        self.play("save")
        slot = save._slot_name_for(self.game.seed_name)
        self.game = Game()
        with redirect_stdout(io.StringIO()):
            self.game.load(slot)

    def test_other_finds_do_not_promise_a_house(self):
        for seed, find in [(0, "cryogenic_seed_vault"), (2, "frost_condenser")]:
            with self.subTest(find=find):
                log = self.trip(seed)
                self.assertEqual(self.game.state["zone_artifacts"]["frozen_wreck"], find)
                self.assertEqual(self.game.current_room().id, "fw_vault")
                self.assertNotIn("house", log.lower())
                self.reload()
                self.assertNotIn("house", self.play("look", "look elder").lower())
                self.assertNotIn("house", self.game.enemies_db["frost_shade_elder"]["description"].lower())

    def test_real_pickup_then_steward_choice(self):
        log = self.trip(3)
        self.assertIn("Eliok House", log)
        self.assertNotIn("into your hands", log)
        self.assertNotIn("eliok_house", self.game.explorer.inventory)
        self.play("take house")
        self.reload()
        self.assertEqual(self.game.explorer.inventory.count("eliok_house"), 1)
        self.assertNotIn("house", self.play("look").lower())
        self.play("south", "south", "west", "seek home", "keep house",
                  "switch steward", "plant house by shelter")
        self.reload()
        self.assertIn("Beds taken: 0/4", self.play("check shelter"))

    def test_old_stock_clues_change_once_and_custom_text_stays(self):
        self.trip(0)
        g = self.game
        g.current_room().description = save._OLD_ICE_CLUES["fw_vault"]
        g.enemies_db["frost_shade_elder"]["description"] = save._OLD_ICE_CLUES["frost_shade_elder"]
        g.artifacts_db["eliok_house"]["discovery_text"] = save._OLD_ICE_CLUES["eliok_house"]
        g.artifacts_db["cryogenic_seed_vault"]["discovery_text"] = "A blue box."
        self.reload()
        self.assertNotIn("house", self.game.current_room().description.lower())
        self.assertNotIn("House", self.game.enemies_db["frost_shade_elder"]["description"])
        self.assertNotIn("your hands", self.game.artifacts_db["eliok_house"]["discovery_text"])
        self.game.current_room().description = "A painted door."
        self.reload()
        self.assertEqual(self.game.current_room().description, "A painted door.")
        self.assertEqual(self.game.artifacts_db["cryogenic_seed_vault"]["discovery_text"], "A blue box.")
