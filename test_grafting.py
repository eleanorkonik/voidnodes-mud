"""Focused graft invariants. Synthetic habitat and saved room IDs, not a campaign run."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from engine import grafting, parser, save
from main import Game
from models.room import Room


class GraftingTests(unittest.TestCase):
    def setUp(self):
        self.g = Game()
        state = save.new_game_state()
        state.update(current_phase="steward", tutorial_complete=True, day=4,
                     steward_location="skerry_pond", explorer_location="skerry_landing")
        state["seed"].update(motes=70, growth_stage=2, total_motes_fed=95)
        pond = {"id":"skerry_pond", "name":"Fish Pond", "zone":"skerry", "description":"Water.",
                "resources":{"fish_water":"pond", "fish_stock":2, "fish_growth_day":4},
                "exits":{"south":"skerry_central"},"structures":["fish_pond"]}
        state["skerry"]["rooms"].append(pond)
        entry = {"id":"test_lake_entry", "name":"Lake Shore", "zone":"test_lake", "description":"Blue water.",
                 "resources":{"fish_water":"wild"}, "discovered":True,
                 "exits":{"south":"skerry_landing", "east":"test_lake_bank"}}
        bank = {"id":"test_lake_bank", "name":"Reed Bank", "zone":"test_lake", "description":"Reeds.",
                "discovered":True,"exits":{"west":"test_lake_entry"}, "items":["wire"]}
        state["zones"]["test_lake"]={"id":"test_lake", "name":"Test Lake", "aspect":{"text":"Test Lake"},
            "entry_room":entry["id"], "rooms":[entry,bank], "landing_clue":"Water hangs in the void.",
            "graft":{"cost":40, "habitat":"freshwater", "needs_pond":True}, "grid":[[0,0,entry["id"]],[0,1,bank["id"]]]}
        state["zone_artifacts"]["test_lake"]="lake_find"
        state["artifacts_status"]["lake_find"]="kept"
        self.g.state = state
        self.g._hydrate()

    def cmd(self, line):
        with redirect_stdout(io.StringIO()) as out:
            self.g.handle_command(*parser.parse(line))
        return out.getvalue()

    def test_preview_paid_join_and_both_roles_walk(self):
        before = self.g.seed.total_motes_fed
        self.assertIn("40 motes", self.cmd("graft test lake north"))
        self.assertEqual(self.g.seed.motes, 70)
        self.assertIn("bubble grows", self.cmd("graft test lake north 40"))
        self.assertEqual(self.g.seed.motes, 30)
        self.assertEqual(self.g.seed.total_motes_fed, before)
        self.assertEqual(self.g.rooms["test_lake_entry"].exits["south"], "skerry_pond")
        self.assertNotIn("seek:test_lake", self.g._get_void_crossings(self.g.rooms["skerry_landing"]))
        self.assertNotIn("north", self.g._get_void_crossings(self.g.rooms["skerry_pond"]))
        self.assertIn("already inside", self.cmd("graft test lake north 40"))
        self.assertEqual(self.g.seed.motes, 30)
        self.g._dehydrate()
        self.g._hydrate()
        self.assertTrue(grafting.is_joined_crossing(self.g.state, "skerry_pond", "test_lake_entry"))
        with patch("engine.social.check_social_compel", return_value=None):
            for role in ("steward", "explorer"):
                self.g.state.update(current_phase=role, **{role+"_location":"skerry_pond"})
                self.cmd("north")
                self.assertEqual(self.g.current_room().id, "test_lake_entry")
                self.cmd("east")
                self.assertEqual(self.g.current_room().id, "test_lake_bank")
                self.assertIn("wire", self.g.current_room().items)
                self.cmd("west")
                self.cmd("seek home")
                self.assertEqual(self.g.current_room().id, "skerry_pond")
                self.assertEqual(self.g.state["day"], 4)
                self.assertEqual(self.g.seed.motes, 30)

    def test_guards_do_not_spend_or_change_links(self):
        anchor = self.g.current_room()
        self.g.seed.growth_stage = 1
        self.assertIn("75 motes", self.cmd("graft test lake north 40"))
        self.g.seed.growth_stage = 2
        self.g.seed.motes = 41
        self.assertIn("2 left", self.cmd("graft test lake north 40"))
        self.assertEqual(self.g.seed.motes, 41)
        self.g.seed.motes = 70
        anchor.resources["fish_stock"] = 0
        self.assertIn("stocked fish pond", self.cmd("graft test lake north 40"))
        anchor.resources["fish_stock"] = 2
        self.assertIn("blocked", self.cmd("graft test lake south 40"))
        self.assertIn("Include that number", self.cmd("graft test lake north 39"))
        self.g.state["explorer_location"] = "test_lake_entry"
        self.assertIn("explorer home", self.cmd("graft test lake north 40"))
        self.assertEqual(self.g.seed.motes, 70)
        self.assertEqual(self.g.rooms["test_lake_entry"].exits["south"], "skerry_landing")
        self.assertNotIn("test_lake", self.g.state.get("grafted_zones", {}))

    def test_meta_requires_valid_return_and_water(self):
        z = self.g.state["zones"]["test_lake"]
        rooms = {r["id"]:r for r in z["rooms"]}
        grafting.validate_graft(z, rooms)
        z["graft"]["cost"] = 1
        with self.assertRaises(ValueError):
            grafting.validate_graft(z, rooms)
