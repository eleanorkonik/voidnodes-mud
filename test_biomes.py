"""Walk every new zone with typed commands and disposable saves."""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save
from main import Game
from test_first_rooms import bring_into_view


# Clue, approach, blocked path, detour, find, way back, value.
TRIPS = [
    ("night fold", "north", "east", "south/west/take shards/east/north", "silk", "west/south", 18),
    ("ink fen", "north", "north", "east/west/south/west/east/north", "nib", "south/south", 17),
    ("glass dunes", "east", "east", "west/north/take fabric/south/east", "scale", "west/west", 21),
    ("storm crag", "north", "north", "south/east/take wire/west/north", "clock", "south/south", 20),
    ("ash grove", "north", "west", "south/east/north/south/west/north", "thimble", "east/south", 19),
]


class BiomeTrips(unittest.TestCase):
    def setUp(self):
        from test_first_rooms import fixed_sky
        fixed_sky(self)
        self.addCleanup(random.setstate, random.getstate())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)

    def start(self):
        random.seed(3)
        self.g = Game()
        with redirect_stdout(io.StringIO()):
            self.g.new_game()
        self.play("skip/east/south")

    def play(self, path):
        with redirect_stdout(io.StringIO()) as out:
            for line in path.split("/"):
                self.g.handle_command(*parser.parse(line))
        return out.getvalue().lower()

    def reload(self):
        self.play("save")
        slot = save._slot_name_for(self.g.state["world_seed_name"])
        self.g = Game()
        with redirect_stdout(io.StringIO()):
            self.g.load(slot)

    def trip(self, route, choice, check_gate=True):
        clue, approach, door, detour, find, back, value = route
        key = clue.replace(" ", "_")
        bring_into_view(self.g, key)
        self.assertIn(clue, self.play("seek"))
        self.play("seek " + clue)
        self.assertEqual(self.g.current_room().zone, key)
        self.assertIn(clue, self.play("map"))
        self.play(approach)
        gate = self.g.current_room()
        if check_gate:
            self.assertIn("(blocked)", self.play("look"))
            self.play(door)
            self.assertIs(self.g.current_room(), gate)
        self.play(detour)
        self.assertIs(self.g.current_room(), gate)
        self.reload()
        self.assertNotIn("(blocked)", self.play("look"))
        self.play(door)
        self.assertIn(str(value), self.play("look " + find))
        self.play("take " + find)
        art = self.g.state["zone_artifacts"][key]
        self.assertIn(art, self.g.explorer.inventory)
        self.reload()
        self.assertIn(art, self.g.explorer.inventory)
        self.play(back + "/seek home")
        self.assertEqual(self.g.current_room().id, "skerry_landing")
        fed = self.g.seed.total_motes_fed
        supplies = self.g.artifacts_db[art].get("keep_items", [])
        before = self.g.current_room().items.copy()
        self.play(choice + " " + find)
        self.reload()
        self.play(f"keep {find}/feed {find}")
        self.assertEqual(self.g.state["artifacts_status"][art], "kept" if choice == "keep" else "fed")
        self.assertEqual(self.g.seed.total_motes_fed, fed + (value if choice == "feed" else 0))
        self.assertNotIn(art, self.g.explorer.inventory)
        self.assertEqual(self.g.current_room().items, before + (supplies if choice == "keep" else []))

    def test_each_outcome(self):
        for route in TRIPS:
            for choice in ("keep", "feed"):
                with self.subTest(zone=route[0], choice=choice):
                    self.start()
                    self.trip(route, choice)

    def test_old_world_mixed_trip(self):
        with patch.object(save, "_add_zones"):
            self.start()
        self.reload()
        for route, choice in sorted(zip(TRIPS, ("keep", "feed", "feed", "keep", "feed"))):
            self.trip(route, choice, check_gate=False)
        self.assertEqual(self.g.state["zones_cleared"], 5)
        self.assertEqual(self.g.seed.total_motes_fed, 87)

    def test_open_gate_stays_open(self):
        self.start()
        bring_into_view(self.g, "storm_crag")
        self.play("seek storm crag/east/take wire/west/north/north/south/drop wire")
        self.assertNotIn("wire", self.g.explorer.inventory)
        self.reload()
        self.play("north")
        self.assertEqual(self.g.current_room().id, "storm_crag_roof")
