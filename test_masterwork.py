"""Choosing a plain or masterwork item never depends on pack order."""
import io
from contextlib import redirect_stdout

from engine import save
from main import Game
from test_building import BuildingTestBase, handle


class MasterworkChoiceTests(BuildingTestBase):
    def both_ropes(self, special_first=False):
        g = self.new_steward()
        ropes = ["rope", "masterwork:rope"]
        for item in reversed(ropes) if special_first else ropes:
            self.give(g.steward, item)
        return g

    def reload(self, g):
        handle(g, "save")
        loaded = Game()
        with redirect_stdout(io.StringIO()):
            loaded.load(save._slot_name_for(g.state["world_seed_name"]))
        return loaded

    def test_feeding_needs_a_choice_in_either_order(self):
        for first in (True, False):
            with self.subTest(special_first=first):
                g = self.both_ropes(first)
                pack = list(g.steward.inventory)
                motes = g.seed.motes
                text = handle(g, "give rope to tuft")
                self.assertIn("PLAIN ROPE", text)
                self.assertIn("MASTERWORK ROPE", text)
                self.assertEqual(g.steward.inventory, pack)
                self.assertEqual(g.seed.motes, motes)
                handle(g, "give plain rope to tuft")
                g = self.reload(g)
                self.assertEqual(g.steward.inventory, ["masterwork:rope"])
                self.assertEqual(g.seed.motes, motes + 2)

    def test_pack_name_and_plain_name_work_on_the_floor_too(self):
        g = self.both_ropes()
        self.assertIn("✦ Rope", handle(g, "inventory"))
        handle(g, "drop rope")
        self.assertEqual(g.steward.inventory, ["rope", "masterwork:rope"])
        handle(g, "drop ✦ rope", "drop rope", "take rope")
        self.assertEqual(g.steward.inventory, [])
        handle(g, "take plain rope")
        self.assertEqual(g.steward.inventory, ["rope"])
        handle(g, "take ✦ rope")
        self.assertEqual(g.steward.inventory, ["rope", "masterwork:rope"])

    def test_handoff_and_basket_use_the_chosen_rope(self):
        g = self.both_ropes()
        handle(g, "west", "give rope to explorer")
        self.assertNotIn("rope", g.explorer.inventory)
        handle(g, "give ✦ rope to explorer", "give rope to explorer",
               "switch explorer", "east", "south", "seek white steps")
        self.assertEqual(g.current_room().id, "ws_shore")
        prompt = handle(g, "tie rope to basket")
        self.assertIn("USE PLAIN ROPE ON BASKET", prompt)
        self.assertIn("USE MASTERWORK ROPE ON BASKET", prompt)
        handle(g, "use rope on basket")
        self.assertFalse(g.state.get("basket_raised"))
        self.assertIn("masterwork:rope", g.explorer.inventory)
        self.assertIn("rope", g.explorer.inventory)
        handle(g, "use plain rope on basket")
        g = self.reload(g)
        self.assertTrue(g.state["basket_raised"])
        self.assertIn("masterwork:rope", g.explorer.inventory)
        self.assertNotIn("rope", g.explorer.inventory)
        self.assertEqual(g.current_room().items.count("basic_tools"), 1)

    def test_equal_copies_need_no_choice_and_plain_never_means_masterwork(self):
        g = self.new_steward()
        self.give(g.steward, "masterwork:rope", 2)
        handle(g, "give plain rope to tuft")
        self.assertEqual(g.steward.inventory, ["masterwork:rope"] * 2)
        handle(g, "give rope to tuft")
        self.assertEqual(g.steward.inventory, ["masterwork:rope"])

    def test_asking_which_rope_cancels_a_pending_fate_point_cost(self):
        g = self.new_steward()
        handle(g, "switch explorer", "east", "south", "seek white steps")
        g.current_room().add_item("rope")
        g.current_room().add_item("masterwork:rope")
        g.explorer.slot_capacity["small"] = 1  # Already carrying food.
        points = g.explorer.fate_points
        self.assertIn("1 FP", handle(g, "take ✦ rope"))
        self.assertIn("PLAIN ROPE", handle(g, "take rope"))
        self.assertIn("1 FP", handle(g, "take ✦ rope"))
        self.assertEqual(g.explorer.fate_points, points)
        self.assertIn("masterwork:rope", g.current_room().items)

    def test_full_name_wins_over_part_of_another_name(self):
        g = self.new_steward()
        for item in ("bone_needles", "masterwork:bone_needles", "bone"):
            self.give(g.steward, item)
        handle(g, "drop plain bone", "feed plain bone")
        self.assertEqual(g.steward.inventory, ["bone_needles", "masterwork:bone_needles"])
        self.assertIn("already have", handle(g, "take ✦ bone needles"))
