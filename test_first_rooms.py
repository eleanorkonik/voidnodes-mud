"""First-room presentation and a large optional zone collection."""
import io
import os
import re
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from commands.movement import MovementMixin
from engine import display, parser, horizon


class FirstRooms(unittest.TestCase):
    def test_colour_and_gutter(self):
        with patch("shutil.get_terminal_size", return_value=os.terminal_size((44, 20))):
            with redirect_stdout(io.StringIO()) as out:
                display.room_desc("Red wire curls by a tall pile of cloth. The wind sings.")
                display.prose("Aspects: " + display.aspect_text("The rain finds a way in."))
        lines = re.sub(r"\x1b\[[0-9;]*m", "", out.getvalue()).splitlines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(all(line.startswith("  ") and len(line) <= 42 for line in lines))

    def test_new_draw_and_reload(self):
        import json
        import random
        worlds = []
        for seed in (7, 23):
            state = {"zones": {str(i): {} for i in range(93)}}
            with patch.object(horizon, "shuffle", random.Random(seed).shuffle):
                horizon.prepare(state)
            saved = json.loads(json.dumps(state))
            horizon.prepare(saved)
            self.assertEqual(saved, state)
            self.assertEqual(len(set(state["sky"]["near"])), 4)
            worlds.append(state["sky"]["near"])
        self.assertNotEqual(*worlds)

    def test_large_collection(self):
        view = MovementMixin()
        pad = SimpleNamespace(id="skerry_landing", zone="skerry", exits={})
        view.current_room = lambda: pad
        view.seed = SimpleNamespace(motes=5)
        view.rooms = {str(n): SimpleNamespace(zone=str(n), discovered=False) for n in range(93)}
        view.state = {"current_phase": "explorer", "zones": {
            k: dict(entry_room=k, name="Path " + k, landing_clue="A bird calls.", aspect="Song")
            for k in view.rooms}}
        with patch.object(horizon, "shuffle"):
            horizon.prepare(view.state)
        self.assertEqual(horizon.nearby(view.state), ["0", "1", "2", "3"])
        view.try_save = lambda silent: True
        view.cmd_look = lambda args: None
        with redirect_stdout(io.StringIO()):
            for n in range(4, 93, 4):
                horizon.advance(view, [], None)
                horizon.advance(view, ["yes"], view._sky_warning)
                self.assertEqual(horizon.nearby(view.state), list(map(str, range(n, min(n+4, 93)))))
        self.assertIsNone(view._match_zone_by_aspect(["path", "0"], pad)[1])
        self.assertEqual(view._match_zone_by_aspect(["path", "92"], pad)[1].zone, "92")
        self.assertFalse(list(horizon.ahead(view)))


def bring_into_view(game, key):
    """Advance with normal commands to the group under test."""
    with redirect_stdout(io.StringIO()):
        while key not in horizon.nearby(game.state):
            before = horizon.nearby(game.state)
            for line in ("seek farther", "seek farther yes"):
                game.handle_command(*parser.parse(line))
            if before == horizon.nearby(game.state):
                raise AssertionError(f"Could not reach {key}")

def fixed_sky(case, fourth="coral_thicket"):
    """Keep named trip fixtures independent of the draw and combat dice."""
    order = ("white_steps", "debris_field", "frozen_wreck", fourth)

    def arrange(keys):
        keys.sort(key=lambda k: (order.index(k) if k in order else len(order), k))

    draw = patch.object(horizon, "shuffle", arrange)
    draw.start()
    case.addCleanup(draw.stop)
