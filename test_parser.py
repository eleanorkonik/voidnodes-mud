"""Unit tests for the command parser. Never use a player's saves."""
import unittest

from engine import parser


class ParserTests(unittest.TestCase):
    def assertParse(self, raw, command, args):
        self.assertEqual(parser.parse(raw), (command, args), raw)

    # --- empty and unknown input ---

    def test_empty_input_has_no_command(self):
        self.assertEqual(parser.parse(""), (None, []))
        self.assertEqual(parser.parse("   "), (None, []))

    def test_unknown_command_keeps_the_raw_line(self):
        # Unknown returns the whole stripped line as one argument, case preserved.
        self.assertParse("frobnicate the widget", "unknown", ["frobnicate the widget"])
        self.assertParse("Frobnicate", "unknown", ["Frobnicate"])

    def test_open_only_routes_to_unknown_when_not_the_eyes_phrase(self):
        self.assertParse("open the door", "unknown", ["open the door"])

    # --- quoted speech ---

    def test_leading_quote_routes_to_say(self):
        self.assertParse('"hello there', "say", ["hello", "there"])
        self.assertParse("'yes", "say", ["yes"])

    def test_quote_makes_even_a_command_word_into_speech(self):
        self.assertParse('"look', "say", ["look"])

    def test_a_bare_quote_is_empty_speech(self):
        self.assertParse('"', "say", [])

    # --- direction shortcuts become GO ---

    def test_single_letter_direction_shortcuts(self):
        for shortcut, direction in [
            ("n", "north"), ("s", "south"), ("e", "east"), ("w", "west"),
            ("u", "up"), ("d", "down"),
            ("nw", "northwest"), ("ne", "northeast"),
            ("sw", "southwest"), ("se", "southeast"),
        ]:
            self.assertParse(shortcut, "go", [direction])

    def test_full_direction_words(self):
        self.assertParse("north", "go", ["north"])
        self.assertParse("southeast", "go", ["southeast"])

    def test_go_normalizes_its_argument(self):
        self.assertParse("go n", "go", ["north"])
        self.assertParse("go up", "go", ["up"])

    def test_direction_parsing_is_case_and_whitespace_insensitive(self):
        self.assertParse("  N  ", "go", ["north"])

    # --- verb aliases ---

    def test_look_aliases(self):
        self.assertParse("l", "look", [])
        self.assertParse("x", "look", [])
        self.assertParse("examine box", "look", ["box"])

    def test_inventory_aliases(self):
        self.assertParse("i", "inventory", [])
        self.assertParse("inv", "inventory", [])

    def test_take_aliases_strip_articles(self):
        self.assertParse("get sword", "take", ["sword"])
        self.assertParse("grab the sword", "take", ["sword"])

    def test_wear_aliases(self):
        self.assertParse("equip sword", "wear", ["sword"])
        self.assertParse("unequip sword", "remove", ["sword"])

    def test_misc_aliases(self):
        self.assertParse("q", "quit", [])
        self.assertParse("exit", "quit", [])
        self.assertParse("stat", "status", [])
        self.assertParse("sheet", "status", [])
        self.assertParse("flee", "retreat", [])
        self.assertParse("run", "retreat", [])
        self.assertParse("hi", "greet", [])
        self.assertParse("talk miria", "greet", ["miria"])
        self.assertParse("m", "map", [])
        self.assertParse("sleep", "rest", [])
        self.assertParse("nap", "rest", [])
        self.assertParse("focus", "switch", [])
        self.assertParse("repair", "fix", [])
        self.assertParse("sow seed", "plant", ["seed"])

    def test_bare_dig_uproots(self):
        self.assertParse("dig", "uproot", [])
        self.assertParse("dig 1", "uproot", ["1"])

    # --- special multi-word routing ---

    def test_open_the_eyes_phrases_look(self):
        for phrase in ("open your eyes", "open my eyes", "open eyes"):
            self.assertParse(phrase, "look", [])

    def test_tie_rope_becomes_use(self):
        self.assertParse("tie rope to post", "use", ["rope", "on", "post"])

    def test_pull_a_container_becomes_take(self):
        self.assertParse("pull basket", "take", ["basket"])
        # The article inside the pull phrase is kept, not stripped.
        self.assertParse("pull the net", "take", ["the", "net"])

    def test_dig_a_garden_becomes_build(self):
        self.assertParse("dig a garden", "build", ["small", "garden"])
        self.assertParse("dig small garden", "build", ["small", "garden"])

    def test_cross_pollinate_forms_one_verb(self):
        self.assertParse("cross pollinate", "cross-pollinate", [])
        self.assertParse("cross-pollinate", "cross-pollinate", [])
        self.assertParse("cross-pollinate 3", "cross-pollinate", ["3"])
        self.assertParse("cross 1", "cross-pollinate", ["1"])

    # --- article stripping for look / take / drop ---

    def test_look_strips_at_and_articles(self):
        self.assertParse("look at door", "look", ["door"])
        self.assertParse("look the door", "look", ["door"])

    def test_take_and_drop_strip_articles(self):
        self.assertParse("take a sword", "take", ["sword"])
        self.assertParse("take the sword", "take", ["sword"])
        self.assertParse("drop an item", "drop", ["item"])

    def test_put_down_becomes_drop(self):
        self.assertParse("put down sword", "drop", ["sword"])
        self.assertParse("set the sword down", "drop", ["sword"])

    def test_pick_up_becomes_take(self):
        self.assertParse("pick up sword", "take", ["sword"])

    # --- other commands ---

    def test_check_passes_stores_through(self):
        self.assertParse("check stores", "check", ["stores"])
        self.assertParse("check", "check", [])

    def test_say_keeps_its_words(self):
        self.assertParse("say hello there", "say", ["hello", "there"])

    def test_map_does_not_normalize_its_argument(self):
        self.assertParse("map up", "map", ["up"])

    def test_group_and_role_commands(self):
        self.assertParse("players 2", "players", ["2"])
        self.assertParse("pass 2", "pass", ["2"])
        self.assertParse("switch steward", "switch", ["steward"])

    # --- phase validity ---

    def test_skip_is_prologue_only(self):
        self.assertTrue(parser.is_valid_for_phase("skip", "prologue"))
        self.assertFalse(parser.is_valid_for_phase("skip", "explorer"))
        self.assertFalse(parser.is_valid_for_phase("skip", "steward"))

    def test_phase_gated_commands(self):
        self.assertTrue(parser.is_valid_for_phase("look", "explorer"))
        self.assertTrue(parser.is_valid_for_phase("look", "steward"))
        self.assertTrue(parser.is_valid_for_phase("look", "prologue"))

    def test_phaseless_commands_work_in_any_phase(self):
        # "pass"/"players" have no phase gate; so do bare gameplay verbs like "attack".
        self.assertTrue(parser.is_valid_for_phase("pass", "explorer"))
        self.assertTrue(parser.is_valid_for_phase("pass", "anything"))
        self.assertTrue(parser.is_valid_for_phase("attack", "explorer"))

    def test_unknown_command_is_never_valid(self):
        self.assertFalse(parser.is_valid_for_phase("frobnicate", "explorer"))


if __name__ == "__main__":
    unittest.main()