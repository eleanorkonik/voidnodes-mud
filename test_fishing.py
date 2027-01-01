"""Focused fishing stock, shared roll and saved-state mechanics; no campaign run."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from engine import fisheries, parser, save, zones
from main import Game
from models.room import Room


class FishingTests(unittest.TestCase):
    def setUp(self):
        self.g = Game()
        self.g.state = save.new_game_state()
        self.g.state.update(current_phase="steward", tutorial_complete=True, day=1)
        self.g._hydrate()
        self.pond = Room({"id":"skerry_pond", "name":"Fish Pond", "description":"Water.",
                          "zone":"skerry", "resources":{"fish_water":"pond", "fish_stock":0}})
        self.g.rooms[self.pond.id] = self.pond
        self.g.skerry.rooms[self.pond.id] = self.pond
        self.g.state["steward_location"] = self.pond.id

    def cmd(self, line):
        with redirect_stdout(io.StringIO()) as out:
            self.g.handle_command(*parser.parse(line))
        return out.getvalue()

    def install_bonus(self):
        self.g.state["artifacts"]["test_line"] = {"daily_bonus":{"action":"fish", "text":"The line holds."}}
        self.g.state["artifacts_status"]["test_line"] = "kept"

    def test_stock_and_sustainable_shared_roll(self):
        self.install_bonus()
        self.assertIn("Leave at least two", self.cmd("fish"))
        self.assertNotIn("bonus_used_day", self.g.state)
        self.g.steward.inventory.append("live_fish_pair")
        self.assertIn("Two fish", self.cmd("stock pond"))
        self.assertNotIn("live_fish_pair", self.g.steward.inventory)
        self.assertEqual(fisheries.population(self.pond.resources, 1), 2)
        self.assertEqual(fisheries.population(self.pond.resources, 2), 3)
        self.g.state["day"] = 2
        with patch("engine.dice.skill_check", return_value=(2, 1, [0]*4)) as roll:
            self.assertIn("The line holds", self.cmd("fish"))
            self.assertEqual(roll.call_args.args[0], self.g.steward.get_skill("Notice") + 1)
            self.g.state.update(current_phase="explorer", explorer_location=self.pond.id)
            self.assertIn("Try again at dawn", self.cmd("fish"))
            self.assertEqual(roll.call_count, 1)
        self.assertIn("fresh_fish", self.g.steward.inventory)
        self.assertEqual(fisheries.population(self.pond.resources, 2), 2)
        self.g._dehydrate()
        self.g._hydrate()
        self.assertEqual(self.g.rooms[self.pond.id].resources["fish_stock"], 2)
        self.assertIsNone(zones.use_bonus(self.g.state, "fish"))
        self.g.state["day"] = 3
        self.assertEqual(fisheries.population(self.g.rooms[self.pond.id].resources, 3), 3)

    def test_wild_live_pair_and_failed_cast(self):
        wild = Room({"id":"fish_cove", "name":"Cove", "description":"Water.", "zone":"test_cove", "resources":{"fish_water":"wild"}})
        self.g.rooms[wild.id] = wild
        self.g.state["steward_location"] = wild.id
        self.install_bonus()
        with patch("engine.dice.skill_check", return_value=(0, -2, [0]*4)):
            self.assertIn("slips free", self.cmd("fish stock"))
        self.assertNotIn("live_fish_pair", self.g.steward.inventory)
        self.assertIn("Try again", self.cmd("fish stock"))
        self.assertIsNone(zones.use_bonus(self.g.state, "fish"))
        self.g.state["day"] = 2
        with patch("engine.dice.skill_check", return_value=(3, 1, [0]*4)):
            self.assertIn("live pair", self.cmd("fish stock"))
        self.assertIn("live_fish_pair", self.g.steward.inventory)

    def test_pond_cap_and_old_save(self):
        pond = self.pond.resources
        self.assertTrue(fisheries.add_stock(pond, 1))
        self.assertEqual(fisheries.population(pond, 20), fisheries.CAPACITY)
        self.assertFalse(fisheries.add_stock(pond, 20))
        state = save.new_game_state()
        state["skerry"]["expandable_rooms"] = [r for r in state["skerry"]["expandable_rooms"] if r["id"] != "skerry_pond"]
        for item in ("live_fish_pair", "fresh_fish", "fish_meal"):
            state["items_db"].pop(item)
        state["recipes"].pop("fish_meal")
        state["discovered_recipes"].remove("fish_meal")
        save._migrate_state(state)
        self.assertIn("live_fish_pair", state["items_db"])
        self.assertIn("fish_meal", state["discovered_recipes"])
        self.assertEqual(sum(r["id"] == "skerry_pond" for r in state["skerry"]["expandable_rooms"]), 1)
        save._migrate_state(state)
        self.assertEqual(sum(r["id"] == "skerry_pond" for r in state["skerry"]["expandable_rooms"]), 1)

    def test_pond_needs_water(self):
        template = next(r for r in self.g.skerry.expandable if r["id"] == "skerry_pond")
        inv = {"basic_tools": 1, "frozen_water": 1}
        self.assertFalse(self.g.skerry.can_build(template, inv, 0, 1)[0])
        self.g.skerry.structures.append("water_collection")
        self.assertTrue(self.g.skerry.can_build(template, inv, 0, 1)[0])
