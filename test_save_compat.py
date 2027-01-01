"""Compatibility tests for loading older saves and surviving failed writes.

Issue #5 asks for coverage around engine/save.py and Game.load using small
synthetic fixtures in a temporary directory (never a player's save):

* a world saved before the seed-packet and White Steps features existed should
  still load, gaining exactly one copy of the new area, with its inventory,
  people and garden intact;
* a save whose replacement fails partway through must leave the previous slot
  playable and any other slot untouched.

"""
import io
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from main import Game
from engine import parser, save


class SaveCompatTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(17)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # All saves land in a throwaway folder, never a player's saves/.
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)
        self.save_dir = Path(tmp.name)

    # ── helpers ────────────────────────────────────────────────

    def play(self, g, *lines):
        for line in lines:
            cmd, args = parser.parse(line)
            self.assertTrue(parser.is_valid_for_phase(cmd, g.state["current_phase"]), line)
            with redirect_stdout(io.StringIO()):
                g.handle_command(cmd, args)

    def load(self, slot):
        g = Game()
        with redirect_stdout(io.StringIO()):
            g.load(slot)
        return g

    def write_state(self, state):
        """Persist a raw state dict as a save file; return its slot name."""
        save.save_game(state)
        return save._slot_name_for(state["world_seed_name"])

    def build_old_world(self):
        """A real early game, then strip the newer features to look like a save
        from before seed packets and the White Steps existed."""
        g = Game()
        with redirect_stdout(io.StringIO()):
            g.new_game()
            self.play(g, "skip", "switch steward")
        state = g.state
        # People and their job.
        state["recruited_npcs"] = ["emmy"]
        g.npcs_db["emmy"]["recruited"] = True
        g.npcs_db["emmy"]["assignment"] = "salvage"
        # Explorer's pocket.
        g.explorer.inventory.extend(["rope", "torch", "basic_tools"])
        # A home garden with a crop in it.
        g.steward.inventory.extend(["basic_tools", "feral_tuber", "reef_grain",
                                     "biodome_wheat", "tangle_vine_cutting"])
        self.play(g, "build garden north of junkyard", "plant reef 1")
        # Remove the features this world predates.
        state["zones"].pop("white_steps", None)
        state["artifacts"].pop("wax_feather", None)
        state["artifacts_status"].pop("wax_feather", None)
        state["zone_artifacts"].pop("white_steps", None)
        state.pop("seed_packets", None)
        for room in state["skerry"]["rooms"]:
            if room["id"] == "skerry_landing":
                room["exits"].pop("down", None)
        return state

    # ── tests ────────────────────────────────────────────────

    def test_compact_write_preserves_old_world_and_unicode(self):
        state = self.fresh_state("Fern", 3)
        state["note"] = "A cloud \u2601 over a roof.\nRain."
        old = json.dumps(state, indent=2)
        path = self.save_dir / "copy.json"
        path.write_text(old, encoding="utf-8")
        loaded = json.loads(path.read_text(encoding="utf-8"))
        save.save_game(loaded, slot_name="copy")
        compact = path.read_text(encoding="utf-8")
        self.assertLess(len(compact), len(old))
        self.assertEqual(json.loads(compact), loaded)
        self.assertEqual(save.load_game("copy")["note"], state["note"])

    def test_world_from_before_features_loads_and_round_trips(self):
        state = self.build_old_world()
        slot = self.write_state(state)

        # The fixture on disk is genuinely old: none of the new features yet.
        raw = json.loads((self.save_dir / f"{slot}.json").read_text(encoding="utf-8"))
        self.assertNotIn("white_steps", raw["zones"])
        self.assertNotIn("wax_feather", raw["artifacts"])
        self.assertNotIn("seed_packets", raw)

        expected_rooms = len(save.load_data_file("zones/white_steps.json")["rooms"])

        # First reload: the migration fills in the new area exactly once.
        g1 = self.load(slot)
        self.assertIn("white_steps", g1.state["zones"])
        self.assertEqual(len(g1.state["zones"]["white_steps"]["rooms"]), expected_rooms)
        self.assertIn("wax_feather", g1.state["artifacts"])
        # The homeward exit the new area adds is wired onto the landing pad.
        self.assertIn("down", g1.rooms["skerry_landing"].exits)
        # The seed-packet store comes back as a (possibly empty) mapping.
        self.assertIsInstance(g1.state.get("seed_packets"), dict)

        # Inventory, people and garden all survived the trip.
        for item in ("rope", "torch", "basic_tools"):
            self.assertIn(item, g1.explorer.inventory)
        self.assertEqual(g1.state["recruited_npcs"], ["emmy"])
        self.assertEqual(g1.npcs_db["emmy"]["assignment"], "salvage")
        self.assertIn("skerry_garden", g1.skerry.gardens)
        original_plots = g1.skerry.get_garden_plots()
        self.assertTrue(original_plots)

        # Save and reload again: the new area must not duplicate, and nothing
        # else should drift.
        with redirect_stdout(io.StringIO()):
            g1.save_game(silent=True)
        g2 = self.load(slot)
        self.assertEqual(len(g2.state["zones"]["white_steps"]["rooms"]), expected_rooms)
        self.assertEqual(g2.skerry.get_garden_plots(), original_plots)
        self.assertEqual(g2.state["recruited_npcs"], ["emmy"])
        for item in ("rope", "torch", "basic_tools"):
            self.assertIn(item, g2.explorer.inventory)

    def test_legacy_single_garden_migrates_to_gardens_dict(self):
        """An old save with one top-level 'garden' key loads as gardens[]."""
        state = self.build_old_world()
        # Replace the modern gardens dict with the legacy single-garden shape.
        skerry = state["skerry"]
        skerry.pop("gardens", None)
        skerry["garden"] = {"plots": [{"specimen_id": "s001", "traits": ["fast"],
                                       "generation": 1}], "max_plots": 4}
        slot = self.write_state(state)

        g = self.load(slot)
        self.assertNotIn("garden", g.state["skerry"])
        self.assertIn("skerry_garden", g.skerry.gardens)
        plots = g.skerry.get_garden_plots()
        self.assertEqual(plots[0]["specimen_id"], "s001")
        self.assertEqual(plots[0]["traits"], ["fast"])

    def fresh_state(self, name, day):
        """A complete, loadable world with a distinctive name and day."""
        state = save.new_game_state()
        state["world_seed_name"] = name
        state["day"] = day
        return state

    def test_failed_replacement_keeps_prior_slot_and_spares_the_other(self):
        # Two good, distinct slots.
        self.write_state(self.fresh_state("Alpha", 2))
        self.write_state(self.fresh_state("Beta", 3))
        alpha = self.save_dir / "alpha.json"
        beta = self.save_dir / "beta.json"
        alpha_before, beta_before = alpha.read_bytes(), beta.read_bytes()

        # A replacement that fails at the atomic swap must not touch the file.
        with patch("os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                save.save_game(self.fresh_state("Alpha", 99))

        self.assertEqual(alpha.read_bytes(), alpha_before, "prior slot must stay intact")
        self.assertEqual(beta.read_bytes(), beta_before, "the other slot must be untouched")

        # The prior slot is still playable.
        g = self.load("alpha")
        self.assertEqual(g.state["day"], 2)

        # A failure while serialising must also leave no partial/temp file behind.
        with patch("json.dumps", side_effect=OSError("ENOSPC")):
            with self.assertRaises(OSError):
                save.save_game(self.fresh_state("Beta", 50))
        self.assertEqual(beta.read_bytes(), beta_before)
        leftovers = [p.name for p in self.save_dir.glob("*") if p.suffix != ".json"]
        self.assertEqual(leftovers, [], "a failed write must not leak a temp file")


if __name__ == "__main__":
    unittest.main()