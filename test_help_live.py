"""Tests for HELP in live vs shared play (issue #65).

Covers engine/display.py (the live HELP wording plus LEAVE and how to join a
free seat) and live.py (LiveGame.act replies to PLAYERS/PASS and the live HELP
path), and keeps the shared-terminal wording intact. Throwaway saves only.

No production code beyond issue #65.
"""
import io
import random
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import live
from main import Game
from live import LiveGame
from engine import save, display

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


class LiveHelpTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(11)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Never touch a player's save.
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)
        quiet = io.StringIO()
        with redirect_stdout(quiet):
            self.g = Game()
            self.g.new_game()
            self.g.handle_command("skip", [])
        self.g.state["tutorial_complete"] = True

    # ── helpers ────────────────────────────────────────────────

    def _plain(self, text):
        return _ANSI.sub("", text)

    def help(self, phase, live):
        buf = io.StringIO()
        with redirect_stdout(buf):
            display.display_help(phase, self.g.seed_name, live=live)
        return self._plain(buf.getvalue())

    def live_game(self, phase):
        g = LiveGame()
        with redirect_stdout(io.StringIO()):
            g.new_game()
            g.cmd_skip([])
        g.state["tutorial_complete"] = True
        g.state["current_phase"] = phase
        return g

    def act(self, game, line):
        buf = io.StringIO()
        with redirect_stdout(buf):
            game.act(line)
        return self._plain(buf.getvalue())

    def capture(self, line):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.g.handle_command(line, [])
        return self._plain(buf.getvalue())

    # ── the is_live flag ───────────────────────────────────────

    def test_is_live_flag_differs_by_mode(self):
        self.assertFalse(Game().is_live)
        self.assertTrue(LiveGame().is_live)

    # ── live HELP wording ──────────────────────────────────────

    def test_live_help_lists_leave_and_how_to_join(self):
        text = self.help("explorer", live=True)
        self.assertIn("LEAVE", text)
        self.assertIn("own screen", text)
        self.assertIn("own role", text)
        self.assertIn("free seat", text)

    def test_live_help_gives_the_join_steps_in_prompt_order(self):
        text = self.help("explorer", live=True)
        self.assertIn("python3 live.py join", text)
        steps = text.split("live.py join", 1)[1]
        self.assertLess(steps.index("player number"), steps.index("code"))
        # live.join() must ask in the same order. The code is the hidden prompt.
        asked = []
        with patch("builtins.input", side_effect=lambda p: asked.append(p) or "1"), \
                patch("live.getpass", side_effect=lambda p: asked.append(p) or "x"), \
                patch("live.socket.create_connection", side_effect=ConnectionRefusedError):
            with self.assertRaises(ConnectionRefusedError):
                live.join()
        self.assertIn("number", asked[0])
        self.assertIn("Code", asked[1])

    def row(self, text, command):
        return next(line for line in text.splitlines() if line.strip().startswith(command))

    def test_live_help_says_the_host_saves_and_quit_leaves(self):
        text = self.help("explorer", live=True)
        self.assertIn("host saves each full turn", self.row(text, "SAVE"))
        self.assertIn("Leave your seat", self.row(text, "QUIT"))
        self.assertNotIn("Save and exit", text)
        for command in ("PLAYERS", "PASS"):
            self.assertIn("shared screens only", self.row(text, command))
        self.assertIn("You keep your turn", self.row(text, "SWITCH EXPLORER"))

    def test_opening_keeps_shared_wording_in_live_play(self):
        text = self.help("prologue", live=True)
        self.assertIn("Save and exit", self.row(text, "QUIT"))
        self.assertNotIn("LEAVE", text)

    def test_live_help_in_both_roles(self):
        for phase in ("explorer", "steward"):
            with self.subTest(phase=phase):
                text = self.help(phase, live=True)
                self.assertIn("LEAVE", text)
                self.assertIn("own role", text)

    def test_live_help_command_uses_live_wording(self):
        g = self.live_game("explorer")
        text = self.act(g, "help")
        self.assertIn("Playing apart", text)
        self.assertIn("LEAVE", text)

    def test_live_help_keeps_the_house_hint(self):
        g = self.live_game("steward")
        self.assertNotIn("PLANT HOUSE BY", self.act(g, "help"))
        g.state.setdefault("artifacts_status", {})["eliok_house"] = "kept"
        text = self.act(g, "help")
        self.assertIn("PLANT HOUSE BY", text)
        self.assertIn("LEAVE", text)

    # ── shared HELP wording must stay ──────────────────────────

    def test_shared_help_keeps_shared_wording(self):
        text = self.help("explorer", live=False)
        self.assertIn("SWITCH STEWARD", text)
        self.assertIn("You keep your turn", self.row(text, "SWITCH EXPLORER"))
        self.assertIn("PLAYERS 1", text)
        self.assertIn("Pass the turn", text)
        self.assertIn("Save the game", self.row(text, "SAVE"))
        self.assertIn("Save and exit", self.row(text, "QUIT"))
        # None of the live-only hints leak into shared play.
        self.assertNotIn("shared screens only", text)
        self.assertNotIn("host saves", text)
        self.assertNotIn("Playing apart", text)
        self.assertNotIn("LEAVE", text)

    def test_shared_help_command_uses_shared_wording(self):
        self.g.state["current_phase"] = "explorer"
        text = self.capture("help")
        self.assertIn("You can play both roles alone", text)
        self.assertNotIn("Playing apart", text)

    # ── live.py replies to PLAYERS / PASS ──────────────────────

    def test_live_players_and_pass_reply_is_clear(self):
        for phase in ("explorer", "steward"):
            with self.subTest(phase=phase):
                g = self.live_game(phase)
                for line in ("players", "pass"):
                    reply = self.act(g, line)
                    self.assertIn("own screen", reply)
                    self.assertIn("SWITCH", reply)
                    self.assertIn("LEAVE", reply)

    def test_shared_players_reply_is_shared(self):
        # A solo/shared game keeps the shared wording, never the live wording.
        self.g.state["current_phase"] = "explorer"
        reply = self.capture("pass")
        self.assertIn("You play alone", reply)
        self.assertNotIn("own screen", reply)


if __name__ == "__main__":
    unittest.main()
