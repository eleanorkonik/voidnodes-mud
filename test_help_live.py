"""Tests for HELP and the group controls in live vs shared play (issue #65).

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

from main import Game
from live import LiveGame
from engine import parser, save, display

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

    # ── tests ────────────────────────────────────────────────

    def test_live_help_lists_leave_and_how_to_join(self):
        text = self.help("explorer", live=True)
        self.assertIn("LEAVE", text)
        self.assertIn("live.py join", text)
        self.assertIn("own terminal", text)
        self.assertIn("own role", text)

    def test_shared_help_keeps_group_size_wording(self):
        # Shared-terminal HELP must keep documenting group size and passing a turn,
        # and must not advertise the live-only LEAVE / join instructions.
        text = self.help("explorer", live=False)
        self.assertIn("Set the group size", text)
        self.assertIn("Pass your turn", text)
        self.assertIn("Play as the other person", text)
        self.assertNotIn("LEAVE", text)
        self.assertNotIn("live.py join", text)

    def test_live_help_in_both_roles(self):
        for phase in ("explorer", "steward"):
            with self.subTest(phase=phase):
                text = self.help(phase, live=True)
                self.assertIn("LEAVE", text)
                self.assertIn("own role", text)

    def test_live_players_and_pass_reply_is_clear(self):
        # In live play, PLAYERS and PASS must say they do not move seats or change
        # roles, point to SWITCH for a role, and to LEAVE to disconnect.
        for phase in ("explorer", "steward"):
            with self.subTest(phase=phase):
                g = self.live_game(phase)
                for line in ("players", "pass"):
                    reply = self.act(g, line)
                    self.assertIn("own terminal", reply)
                    self.assertIn("SWITCH", reply)
                    self.assertIn("LEAVE", reply)

    def test_live_help_command_uses_live_wording(self):
        g = self.live_game("explorer")
        self.assertIn("LEAVE", self.act(g, "help"))

    def test_shared_players_reply_is_shared(self):
        # A solo/shared game must keep the shared wording, never the live wording.
        self.g.state["current_phase"] = "explorer"
        reply = self.capture("pass")
        self.assertIn("You play alone", reply)
        self.assertNotIn("own terminal", reply)


if __name__ == "__main__":
    unittest.main()