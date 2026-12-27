"""Each role keeps its own work.

The steward (Miria) builds, farms and manages the skerry. The explorer (Sevarik)
travels, fights and brings finds home. A command from one role must not quietly do
the other's work, and switching between them must keep both characters intact
(DESIGN.md principles 6, 9 and 11). These tests pin that contract with real
commands and throwaway saves.

One command, CRAFT, still leaks across the line: the explorer can craft. That gap
is pinned below as an expected failure and reported separately; it is not fixed
here.
"""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from main import Game
from engine import parser, save


def snapshot(g):
    return {
        "motes": g.seed.motes,
        "ex_inv": tuple(sorted(g.explorer.inventory)),
        "st_inv": tuple(sorted(g.steward.inventory)),
        "gardens": len(g.skerry.gardens),
        "recipes": tuple(sorted(g.state.get("discovered_recipes", []))),
        "stores": tuple(sorted(e["item_id"] for e in g.skerry.food_stores)),
    }


class RoleSeparationTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(7)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(folder.name))
        slots.start()
        self.addCleanup(slots.stop)
        self.g = Game()
        with redirect_stdout(io.StringIO()):
            self.g.new_game()
            self.g.handle_command(*parser.parse("skip"))
        # A clean day-one start, focused on the explorer at home.
        self.g.state["current_phase"] = "explorer"
        self.g.state["explorer_location"] = "skerry_landing"
        self.g.state["steward_location"] = "skerry_central"

    def as_explorer(self, line):
        self.g.state["current_phase"] = "explorer"
        with redirect_stdout(io.StringIO()) as out:
            self.g.handle_command(*parser.parse(line))
        return out.getvalue()

    def as_steward(self, line):
        self.g.state["current_phase"] = "steward"
        with redirect_stdout(io.StringIO()) as out:
            self.g.handle_command(*parser.parse(line))
        return out.getvalue()

    # ── The steward's work is closed to the explorer ─────────────────

    def test_explorer_cannot_build(self):
        before = snapshot(self.g)
        msg = self.as_explorer("build small garden north of junkyard")
        self.assertIn(self.g.steward_name, msg)
        self.assertEqual(snapshot(self.g)["gardens"], before["gardens"])

    def test_explorer_cannot_assign_work(self):
        self.g.state["recruited_npcs"] = ["emmy"]
        self.g.npcs_db["emmy"].update(
            recruited=True, following=True, location="skerry_central", assignment="idle"
        )
        before = self.g.npcs_db["emmy"]["assignment"]
        msg = self.as_explorer("assign emmy salvage")
        self.assertIn(self.g.steward_name, msg)
        self.assertEqual(self.g.npcs_db["emmy"]["assignment"], before)

    def test_explorer_cannot_tend_the_seed(self):
        before = snapshot(self.g)
        msg = self.as_explorer("tend 1 with mote")
        self.assertIn(self.g.steward_name, msg)
        self.assertEqual(snapshot(self.g)["motes"], before["motes"])

    def test_explorer_cannot_plant(self):
        before = snapshot(self.g)
        msg = self.as_explorer("plant vine")
        self.assertIn(self.g.steward_name, msg)
        self.assertEqual(snapshot(self.g), before)

    def test_explorer_cannot_harvest(self):
        before = snapshot(self.g)
        msg = self.as_explorer("harvest")
        self.assertIn(self.g.steward_name, msg)
        self.assertEqual(snapshot(self.g), before)

    def test_explorer_cannot_manage_stores(self):
        self.g.skerry.food_stores.append({"item_id": "feral_tuber_harvest", "quantity": 4})
        before = snapshot(self.g)
        msg = self.as_explorer("store all")
        self.assertIn(self.g.steward_name, msg)
        self.assertEqual(snapshot(self.g), before)

    def test_explorer_cannot_upgrade(self):
        before = snapshot(self.g)
        msg = self.as_explorer("upgrade garden")
        self.assertIn(self.g.steward_name, msg)
        self.assertEqual(snapshot(self.g), before)

    def test_steward_cannot_attack(self):
        msg = self.as_steward("attack rat")
        self.assertIn("fight", msg)
        self.assertFalse(self.g.in_combat)
        self.assertIsNone(self.g.combat_target)

    def test_steward_cannot_scavenge_a_zone(self):
        before = snapshot(self.g)
        msg = self.as_steward("scavenge")
        self.assertIn(self.g.explorer_name, msg)
        self.assertEqual(snapshot(self.g)["st_inv"], before["st_inv"])

    # ── Both roles share the common commands ─────────────────────────

    def test_common_commands_work_in_both_roles(self):
        for line in ("look", "inventory", "status", "help", "map", "check seed", "recipes"):
            self.assertTrue(self.as_explorer(line).strip(), line)
            self.assertTrue(self.as_steward(line).strip(), line)

    def test_both_roles_can_read_recipes(self):
        # Recipes are shared knowledge (issue #44/#48), not the steward's alone.
        self.g.state["discovered_recipes"] = ["vine_rope"]
        ex = self.as_explorer("recipes")
        st = self.as_steward("recipes")
        self.assertIn("Known Recipes", ex)
        self.assertIn("Known Recipes", st)
        self.assertNotIn(self.g.steward_name, ex)
        self.assertNotIn(self.g.explorer_name, st)

    # ── Switching roles keeps both characters whole ──────────────────

    def _stock(self):
        self.g.explorer.inventory.extend(["rope", "wire", "wax_feather"])
        self.g.steward.inventory.extend(["basic_tools", "rope"])
        self.g.seed.motes = 9

    def test_switch_keeps_both_characters_and_survives_reload(self):
        self._stock()
        before = snapshot(self.g)
        self.as_explorer("switch miria")
        self.assertEqual(self.g.state["current_phase"], "steward")
        self.assertEqual(snapshot(self.g), before)
        self.as_steward("switch sevarik")
        self.assertEqual(self.g.state["current_phase"], "explorer")
        self.assertEqual(snapshot(self.g), before)

        slot = save._slot_name_for(self.g.state["world_seed_name"])
        self.g.handle_command(*parser.parse("save"))
        resumed = Game()
        resumed.load(slot)
        self.assertEqual(snapshot(resumed), before)

    # ── A known gap, pinned until the guard is added (reported separately) ─

    @unittest.expectedFailure
    def test_explorer_cannot_craft(self):
        # CRAFT has no phase guard, so the explorer can currently craft. Pinned so
        # the fix ships with a regression test.
        self.g.explorer.inventory.extend(["plant_fiber", "plant_fiber"])
        with patch("engine.dice.skill_check", return_value=(5, 3, [0] * 4)):
            msg = self.as_explorer("craft rope")
        self.assertIn(self.g.steward_name, msg)
        self.assertNotIn("rope", self.g.explorer.inventory)