"""Beacon erosion, using isolated room and save fixtures."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import erosion, map_renderer, parser, save, void_creatures
from main import Game


class EelTests(unittest.TestCase):
    def setUp(self):
        self.g = Game()
        state = save.new_game_state()
        state.update(current_phase="steward", tutorial_complete=True,
                     steward_location="ws_shore", explorer_location="skerry_landing",
                     cleared_zones=["white_steps"], beacons={"white_steps": "ws_shore"})
        state["void_deck"] = ["eels"]
        self.g.state = state
        self.g._hydrate()
        self.zone = state["zones"]["white_steps"]

    def cmd(self, line):
        with redirect_stdout(io.StringIO()) as out:
            self.g.handle_command(*parser.parse(line))
        return out.getvalue()

    def test_noise_and_loss_survive_reloads(self):
        self.g.rooms["ws_loft"].items = ["wire"]
        for line in ("look", "take missing", "fish", "map"):
            self.cmd(line)
        self.assertNotIn("eel_noise", self.zone)
        self.g.current_room().items = ["wire", "wire"]
        self.assertIn("Pale fins", self.cmd("take all"))
        self.assertIn("One more job", self.cmd("scavenge"))
        with tempfile.TemporaryDirectory() as tmp, patch.object(save, "SAVE_DIR", Path(tmp)):
            for eaten in (False, True):
                self.g._dehydrate()
                save.save_game(self.g.state, slot_name="edge")
                self.g.state = save.load_game("edge")
                self.g._hydrate()
                shore = self.g.current_room()
                self.assertEqual("north" in shore.exits, not eaten)
                self.assertIn("up", shore.exits)
                if not eaten:
                    self.assertIn("One more job", self.cmd("look"))
                    before = shore.items.count("wire")
                    self.assertIn("bite off", self.cmd("scavenge"))
                    self.assertEqual(shore.items.count("wire"), before + 1)
        self.assertEqual(self.g.rooms["ws_loft"].items, [])
        self.assertIn("teeth marks", self.cmd("look"))
        layouts = map_renderer.zone_layouts(self.g.state["zones"])
        self.assertEqual([x[2] for x in layouts["white_steps"]["grid"]], ["ws_shore"])
        self.assertEqual(len(map_renderer.ZONE_LAYOUTS["white_steps"]["grid"]), 2)

    def test_both_roles_and_protected_ground(self):
        state = self.g.state
        state.update(current_phase="explorer", explorer_location="ws_shore",
                     steward_location="ws_loft")
        self.g.current_room().resources["fish_water"] = "wild"
        self.assertIn("Pale fins", self.cmd("fish"))
        state["beacons"].clear()
        self.cmd("scavenge")
        self.assertEqual(self.zone["eel_noise"], 1)
        state["beacons"]["white_steps"] = "ws_shore"
        self.cmd("scavenge")
        self.assertIn("It holds", self.cmd("scavenge"))
        state["steward_location"] = "skerry_shelter"
        state["grafted_zones"] = {"white_steps": {"anchor": "skerry_shelter", "entry": "ws_shore"}}
        self.cmd("scavenge")
        self.assertIn("north", self.g.current_room().exits)

    def test_protect_people_and_open_story(self):
        loft = self.g.rooms["ws_loft"]
        loft.npcs.append("guest")
        self.assertIsNone(erosion._edge(self.g, self.zone))
        loft.npcs.clear()
        self.zone["mystery"] = {"steps": [{"room": loft.id}]}
        self.assertIsNone(erosion._edge(self.g, self.zone))
        self.g.state.setdefault("quests", {})["zone:white_steps"] = {"status": "complete"}
        self.assertEqual(erosion._edge(self.g, self.zone)[0], loft)

    def test_bank_turns_over_without_repeating_at_the_seam(self):
        state, zone = {}, {}
        for _ in range(4):
            seen = set()
            for key in void_creatures.BANK:
                prior = zone.get("visitor")
                void_creatures.draw(state, zone)
                self.assertNotEqual(zone["visitor"], prior)
                seen.add(zone["visitor"])
                beast = void_creatures.visitor(zone)
                self.assertIn("Hill", beast.loss.format(room="Hill"))
            self.assertEqual(seen, set(void_creatures.BANK))

    def test_dust_stays_through_reload_and_leaves_tracks(self):
        self.g.state["void_deck"] = ["snail", "dust"]
        self.assertIn("Dust motes", self.cmd("scavenge"))
        with tempfile.TemporaryDirectory() as tmp, patch.object(save, "SAVE_DIR", Path(tmp)):
            self.g._dehydrate()
            save.save_game(self.g.state, slot_name="dust")
            self.g.state = save.load_game("dust")
            self.g._hydrate()
        self.assertIn("Dust motes", self.cmd("look"))
        self.assertIn("dust hums", self.cmd("scavenge"))
        self.assertIn("one grain", self.cmd("scavenge"))
        self.assertIn("tiny tracks", self.cmd("look"))
        self.assertIn("wet trail", self.cmd("scavenge"))
        self.assertIn("snail", self.cmd("scavenge"))
        self.assertIn("doors slam", self.cmd("scavenge"))
        self.assertEqual(self.g.state["zones"]["white_steps"]["eel_noise"], 0)

    def test_legacy_warning_keeps_its_eels(self):
        self.zone["eel_noise"] = 1
        self.g.state["void_deck"] = ["dust"]
        self.assertIn("Pale fins", self.cmd("look"))
        self.assertIn("Glass teeth", self.cmd("scavenge"))
        self.assertIn("bite off", self.cmd("scavenge"))
        self.assertIn("teeth marks", self.cmd("look"))
        self.assertIn("Dust motes", self.cmd("scavenge"))


class NodeCreatureTests(unittest.TestCase):
    def test_four_zones_share_one_creature(self):
        from engine import void_creatures
        state = {"sky": {"node_groups": [["a", "b", "c", "d"]]}}
        zones = [{"id": key} for key in ("a", "b", "c", "d")]
        seen = {void_creatures.creature_for(state, zone).sign for zone in zones}
        self.assertEqual(len(seen), 1)
        self.assertEqual(len(state["void_node_visitors"]), 1)

    def test_different_nodes_can_draw_different_creatures(self):
        from engine import void_creatures
        state = {"sky": {"node_groups": [["a", "b", "c", "d"], ["e", "f", "g", "h"]]},
                 "void_node_deck": ["dust", "snail"]}
        one = void_creatures.creature_for(state, {"id": "a"})
        two = void_creatures.creature_for(state, {"id": "e"})
        self.assertNotEqual(one, two)

    def test_legacy_eel_warning_survives(self):
        from engine import void_creatures
        state = {"sky": {"node_groups": [["a", "b", "c", "d"]]}}
        visitor = void_creatures.creature_for(state, {"id": "a", "visitor": "eels"})
        self.assertEqual(visitor, void_creatures.BANK["eels"])
        self.assertEqual(void_creatures.creature_for(state, {"id": "d"}), visitor)
