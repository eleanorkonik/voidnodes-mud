"""Try a zone author's JSON variations without changing a shipped world."""
import io
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save, zones
from main import Game
from test_first_rooms import bring_into_view


class ZoneRules(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(3)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        slots = patch.object(save, "SAVE_DIR", self.folder / "slots")
        slots.start()
        self.addCleanup(slots.stop)
        self.zone = save.load_data_file("zones/added/last_ferry.json")
        art = self.zone["artifact"]
        del art["keep_items"]
        art["daily_bonus"] = {"action": "craft", "text": "The reel spins."}
        art["keep_effect"] = "The reel helps you craft once a day."

    def start(self):
        (self.folder / "last_ferry.json").write_text(json.dumps(self.zone), encoding="utf-8")
        self.game = Game()
        with patch.object(save, "_add_zones", lambda state: zones.install(state, self.folder)):
            with redirect_stdout(io.StringIO()):
                self.game.new_game()
        self.play("skip", "east", "south")
        bring_into_view(self.game, "last_ferry")
        self.play("seek ferry")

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

    def test_gate_uses_live_encounter_then_saved_room(self):
        dock, booth = self.zone["rooms"][:2]
        dock["locked_exits"] = {"east": {
            "target": dock["exits"].pop("east"), "condition": "cleared:ferry_booth",
            "locked_desc": "The rat grips the rope."}}
        booth["enemies"] = ["ferry_rat"]
        self.zone["enemies_data"] = [{"id": "ferry_rat", "name": "Dock Rat",
                                      "skills": {"Fight": 1}, "stress": [False]}]
        self.start()
        self.assertIn("The rat grips", self.play("east"))
        self.assertIn("The rat grips", self.play("north", "south", "east"))
        with patch("engine.dice.opposed_roll", return_value=(5, 0, 5, [0]*4, [0]*4)):
            self.play("north", "attack rat", "south")
        self.assertNotIn("(blocked)", self.play("look"))
        self.reload()
        self.play("east")
        self.assertEqual(self.game.current_room().id, "ferry_boat")

    def test_daily_charge_across_reload(self):
        self.start()
        self.play("east", "down", "take reel", "up", "west", "seek home",
                  "keep reel", "feed reel", "switch miria", "craft basic tools")
        self.assertNotIn("bonus_used_day", self.game.state)
        self.assertNotIn("ferry_reel", self.game.explorer.inventory)
        self.game.current_room().items.extend(["metal_scraps"] * 6 + ["wire"] * 3)
        base = self.game.steward.get_skill("Crafts")
        with patch("engine.dice.skill_check", return_value=(2, 0, [0]*4)) as roll:
            self.assertIn("The reel spins.", self.play("craft basic tools"))
            self.reload()
            self.play("craft basic tools")
            self.assertEqual([c.args[0] for c in roll.call_args_list], [base + 1, base])
        self.play("rest")
        self.assertIn("The reel spins.", self.play("craft basic tools"))

    def test_upgrade_and_feed(self):
        self.zone["artifact"]["daily_bonus"]["action"] = "upgrade"
        for choice in ("feed", "keep"):
            with self.subTest(choice=choice):
                self.start()
                self.play("east", "down", "take reel", "up", "west", "seek home",
                          choice + " reel", "switch miria")
                self.game.steward.inventory.extend(["metal_scraps"] * 2 + ["rope"])
                out = self.play("upgrade junkyard")
                self.assertEqual("The reel spins." in out, choice == "keep")

    def test_no_stacking_or_legacy_reset(self):
        self.start()
        state = self.game.state
        state["artifacts_status"].update(wax_feather="kept", ferry_reel="kept")
        self.assertIn("wax", zones.use_bonus(state, "craft"))
        self.reload()
        self.assertEqual(zones.use_bonus(self.game.state, "craft"), "The reel spins.")
        self.assertIsNone(zones.use_bonus(self.game.state, "craft"))

    def test_visit_gate_and_circular_dependency(self):
        dock = self.zone["rooms"][0]
        gate = {"target": dock["exits"].pop("east"), "condition": "visited:ferry_boat",
                "locked_desc": "A chain holds the boat."}
        dock["locked_exits"] = {"east": gate}
        with self.assertRaisesRegex(ValueError, "unreachable"):
            self.start()
        gate["condition"] = "visited:ferry_booth"
        self.start()
        self.assertIn("A chain holds", self.play("east"))
        self.play("north", "south", "east")
        self.assertEqual(self.game.current_room().id, "ferry_boat")

    def test_invalid_definitions(self):
        self.zone["enemies_data"] = [{"id": "rat_swarm"}]
        with self.assertRaisesRegex(ValueError, "enemy ID"):
            self.start()
        self.zone["artifact"]["daily_bonus"]["action"] = "unknown"
        with self.assertRaisesRegex(ValueError, "daily bonus"):
            self.start()
