"""Names shared by two finds must resolve only against held finds."""
import io
import unittest
from contextlib import redirect_stdout

from engine import parser, save
from main import Game


class ArtifactChoice(unittest.TestCase):
    def game(self, both=False):
        g = Game()
        state = save.new_game_state()
        state.update(current_phase="explorer", tutorial_complete=True, explorer_location="skerry_landing")
        for key, name in (("test_early_scale", "Copper Scale"), ("test_late_scale", "Tin Scale")):
            state["artifacts"][key] = {"id":key,"name":name,"mote_value":9,"keep_items":["wire"],
                "location":{"type":"inventory" if key == "test_late_scale" or both else "room", "id":"explorer" if key == "test_late_scale" or both else "skerry_landing"}}
        state["explorer"]["inventory"] = ["test_late_scale"] + (["test_early_scale"] if both else [])
        g.state = state
        g._hydrate()
        return g

    def act(self, g, line):
        with redirect_stdout(io.StringIO()) as out:
            g.handle_command(*parser.parse(line))
        return out.getvalue()

    def test_held_short_name(self):
        for action in ("keep", "feed"):
            with self.subTest(action=action):
                g = self.game()
                before = g.seed.total_motes_fed
                self.act(g, action+" scale")
                self.assertEqual(g.state["artifacts_status"]["test_late_scale"], "kept" if action == "keep" else "fed")
                self.assertNotIn("test_early_scale", g.state["artifacts_status"])
                self.assertEqual(g.seed.total_motes_fed-before, 0 if action == "keep" else 9)
                self.act(g, action+" scale")
                self.assertEqual(g.seed.total_motes_fed-before, 0 if action == "keep" else 9)

    def test_two_matches_prompt_and_full_name(self):
        for action in ("keep", "feed"):
            with self.subTest(action=action):
                g = self.game(both=True)
                before = g.seed.total_motes_fed
                self.assertIn("Which find?", self.act(g, action+" scale"))
                self.assertEqual(g.seed.total_motes_fed, before)
                self.assertIn("test_early_scale", g.explorer.inventory)
                self.assertIn("test_late_scale", g.explorer.inventory)
                self.act(g, action+" tin scale")
                self.assertNotIn("test_late_scale", g.explorer.inventory)
                self.assertIn("test_early_scale", g.explorer.inventory)
                g._dehydrate()
                g._hydrate()
                self.act(g, action+" scale")
                self.assertNotIn("test_early_scale", g.explorer.inventory)
                self.assertEqual(g.seed.total_motes_fed-before, 0 if action == "keep" else 18)
