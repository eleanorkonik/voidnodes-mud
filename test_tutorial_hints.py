"""The first trip must work without a walkthrough or a prescribed route."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import save
from main import Game


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        from test_first_rooms import fixed_sky
        fixed_sky(self)
        self.addCleanup(random.setstate, random.getstate())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)

    def run_game(self, *commands):
        with redirect_stdout(io.StringIO()) as out, patch("builtins.input", side_effect=commands):
            Game().start()
        return out.getvalue()

    def test_free_walk_and_resume(self):
        opening = self.run_game("look", "bond", "Ash", "west", "check skerry",
                                "east", "north", "quit")
        state = save.load_game("ash")
        self.assertEqual(state["tutorial_step"], "handoff")
        resumed = self.run_game("1", "switch explorer", "south", "south", "quit")
        self.assertEqual(save.load_game("ash")["explorer_location"], "skerry_landing")
        for spoiler in ("INVOKE TRASH", "go south twice", "Type CHECK SKERRY",
                        "White Steps in the Sun", "SEEK DEAD", "Try INVOKE"):
            self.assertNotIn(spoiler, opening + resumed)

    def test_first_steward_switch_waits_for_a_hint_request(self):
        first = self.run_game("skip", "switch steward", "quit")
        self.assertIn("STEWARD", first)
        self.assertNotIn("CHECK SKERRY", first)
        self.assertNotIn("ASSIGN workers", first)
        clue = "CHECK SKERRY shows what needs work."
        self.assertIn(clue, self.run_game("1", "hint", "quit"))
        self.assertNotIn(clue, self.run_game("1", "switch explorer", "hint", "quit"))

    def test_requested_hint_and_skip(self):
        output = self.run_game("hint", "skip", "quit")
        self.assertIn("You come to awareness in a sea of emptiness,", output)
        self.assertIn("BOND lets the thread take hold.", output)
        self.assertTrue(save.load_game("tuft")["tutorial_complete"])

    def test_open_eyes_after_naming(self):
        from engine.parser import parse

        for line in ("open eyes", "Open my eyes", "OPEN  YOUR EYES"):
            self.assertEqual(parse(line), ("look", []))
        self.assertNotEqual(parse("open chest"), ("look", []))
        text = self.run_game("bond", "Ash", "open eyes", "quit")
        response = text.split("Open your eyes.", 1)[1]
        self.assertIn("The Junkyard", response)
        self.assertNotIn("Unknown command", response)

    def test_old_practice_save(self):
        self.run_game("bond", "Bee", "quit")
        state = save.load_game("bee")
        state["tutorial_step"] = "invoke_practice"
        state["artifacts"]["wax_feather"]["discovery_text"] += " Try TAKE FEATHER."
        save.save_game(state)
        output = self.run_game("1", "east", "north", "switch explorer", "quit")
        self.assertNotIn("INVOKE TRASH", output)
        state = save.load_game("bee")
        self.assertTrue(state["tutorial_complete"])
        self.assertNotIn("TAKE FEATHER", state["artifacts"]["wax_feather"]["discovery_text"])

    def test_pool_clue_is_local_and_only_on_request_after_a_miss(self):
        clue = "toss through the loop"
        first = self.run_game("skip", "east", "south", "seek white steps",
                              "look basket", "hint", "pull the basket", "look", "quit")
        self.assertIn("slips past your hand", first)
        self.assertNotIn(clue, first)
        asked = self.run_game("load tuft", "hint", "north", "hint", "quit")
        self.assertEqual(asked.count(clue), 1)
        self.assertNotIn("rope", asked.lower())
        self.assertNotIn("tools", asked.lower())
        state = save.load_game("tuft")
        state["explorer"]["inventory"].append("rope")
        save.save_game(state)
        solved = self.run_game("load tuft", "south", "tie rope to loop", "hint", "quit")
        self.assertTrue(save.load_game("tuft")["basket_raised"])
        self.assertNotIn(clue, solved)
        self.assertNotIn(clue, self.run_game("load tuft", "hint", "quit"))

    def test_seek_accepts_light_names_from_the_pad(self):
        self.run_game("skip", "east", "south", "quit")
        for phrase in ("white", "steps", "sun", "white steps", "white steps in the sun"):
            with self.subTest(phrase=phrase):
                before = save.load_game("tuft")
                self.run_game("load tuft", "seek " + phrase, "quit")
                self.assertEqual(save.load_game("tuft")["explorer_location"], "ws_shore")
                save.save_game(before)

    def test_custom_leads_keep_their_roles(self):
        text = self.run_game("bond", "Fern", "open eyes", "steward Ash curls grey",
                             "explorer Moss crop blue", "east", "north", "switch Moss",
                             "steward Elm", "look Elm", "quit")
        self.assertIn("1 fate point", text)
        self.assertIn("SWITCH EXPLORER", text)
        self.assertIn("Elm has curls and grey eyes.", text)
        self.assertNotIn("Sevarik", text)
        state = save.load_game("fern")
        self.assertEqual(state["explorer"]["name"], "Moss")
        self.assertNotIn("ash", state["agents"])
        self.assertEqual(state["agents"]["elm"]["role"], "steward")
        self.run_game("1", "explorer Elm", "explorer Fern",
                      "explorer Leaf curls fog", "switch Elm", "quit")
        state = save.load_game("fern")
        self.assertEqual(state["current_phase"], "steward")
        self.assertEqual(state["explorer_name"], "Moss")

    def test_the_skerry_moves_only_on_confirm_and_remembers_visits(self):
        text = self.run_game("skip", "east", "south", "seek apple slope", "seek sun",
                             "seek home", "seek farther", "look", "seek farther yes", "quit")
        self.assertEqual(save.load_game("tuft")["sky"]["passed"], [])
        self.assertIn("lose these places", text)
        self.run_game("1", "2x seek farther yes", "quit")
        self.assertEqual(save.load_game("tuft")["sky"]["passed"], [])
        self.run_game("1", "seek farther", "seek farther yes", "quit")
        state = save.load_game("tuft")
        self.assertEqual(len(state["sky"]["near"]), 4)
        self.run_game("1", "seek ice", "quit")
        self.assertEqual(save.load_game("tuft")["explorer_location"], "skerry_landing")
        self.run_game("1", "seek sun", "quit")
        self.assertEqual(save.load_game("tuft")["explorer_location"], "ws_shore")

    def test_the_seed_sees_back(self):
        from engine import parser

        text = self.run_game("bond", "Pip", "open eyes", "yes", "look", "quit")
        self.assertIn("through yours", text)
        self.assertIn("freckles", text)
        self.assertEqual(text.count("Is that right?"), 1)
        self.assertIn("I know you now", text)
        self.assertNotIn("HERO", text)
        self.assertEqual(parser.parse("hero")[0], "unknown")
        self.assertEqual(parser.parse("describe")[0], "unknown")

    def test_portraits_survive_a_name_change_a_switch_and_a_reload(self):
        line = "I have a Star on my chin."
        text = self.run_game("bond", "Pip", "open eyes", "no", "describe self",
                             "Describe SELF " + line, "steward Pearl", "east", "north",
                             "explorer Thorn", "switch Thorn", "describe self A split brow.", "quit")
        self.assertIn("What did I miss?", text)
        self.assertIn("DESCRIBE SELF", text)
        state = save.load_game("pip")
        self.assertEqual(state["portraits"], {"steward": line, "explorer": "A split brow."})
        text = self.run_game("1", "look Pearl", "look self", "describe self bad\x1b[31m",
                             "describe self " + "word " * 42, "quit")
        self.assertIn(line, text)
        self.assertIn("A split brow.", text)
        self.assertEqual(save.load_game("pip")["portraits"], state["portraits"])

    def test_first_sight_hint_and_index_do_not_answer_for_me(self):
        text = self.run_game("commands", "bond", "Pip", "open eyes", "hint",
                             "commands", "yes", "hint", "quit")
        self.assertIn("BOND", text.split("What would you call me?")[0])
        self.assertEqual(text.count("COMMANDS for a list"), 1)
        self.assertIn("STEWARD Fern", text)
        self.assertIn("EXPLORER Kit", text)
        self.assertIn("DESCRIBE SELF I have red hair.", text)
        self.assertIn("I know you now", text)
        self.assertIn("LOOK shows the exits", text)
        self.assertNotIn("Unknown command", text)
