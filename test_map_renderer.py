"""Tests for the zone map renderer — navigation the explorer relies on.

Covers zone-name resolution, room-to-zone lookup, the skerry grid builder,
fog-of-war room boxes, room connections, and both renderers. Expected values
are worked out from the room data and the fog-of-war rules, not from the code.
Uses synthetic rooms and isolated saves; never touches a player's world.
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
from engine import map_renderer, parser, save
from models.room import Room

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def plain(text):
    """Strip ANSI styling so assertions read the visible characters."""
    return ANSI.sub("", text)


def mkroom(rid, zone="skerry", exits=None, discovered=True, enemies=None):
    """Build a bare Room for renderer tests. No save, no game state."""
    return Room({
        "id": rid,
        "name": rid,
        "description": "test room",
        "zone": zone,
        "exits": dict(exits or {}),
        "discovered": discovered,
        "enemies": list(enemies or []),
    })


class ZoneNameResolutionTests(unittest.TestCase):
    """resolve_zone_name maps a player's words to a zone, or rejects them."""

    def test_synonyms_collapse_to_one_zone(self):
        for word in ("steps", "white", "white_steps", "  WHITE  "):
            with self.subTest(word=word):
                self.assertEqual(map_renderer.resolve_zone_name(word), "white_steps")

    def test_distinct_zones_stay_distinct(self):
        self.assertEqual(map_renderer.resolve_zone_name("debris"), "debris_field")
        self.assertEqual(map_renderer.resolve_zone_name("coral"), "coral_thicket")
        self.assertNotEqual(
            map_renderer.resolve_zone_name("debris"),
            map_renderer.resolve_zone_name("coral"),
        )

    def test_unknown_or_blank_names_are_rejected(self):
        for word in ("", "   ", "zargblat", "the steps", "north"):
            with self.subTest(word=word):
                self.assertIsNone(map_renderer.resolve_zone_name(word))

    def test_case_and_whitespace_are_ignored(self):
        self.assertEqual(map_renderer.resolve_zone_name("  Debris_Field "), "debris_field")
        self.assertEqual(map_renderer.resolve_zone_name("WRECK"), "frozen_wreck")

    def test_every_zone_is_reachable_by_some_name(self):
        zones = {"skerry", "debris_field", "coral_thicket", "frozen_wreck", "verdant_wreck"}
        reached = {map_renderer.resolve_zone_name(name)
                   for name in ("skerry", "home", "debris", "coral", "wreck",
                                "ice", "verdant", "biodome", "steps")}
        self.assertTrue(zones.issubset(reached))


class RoomZoneLookupTests(unittest.TestCase):
    """get_zone_for_room places a room in its zone from the zone data."""

    def test_skerry_rooms_resolve_to_skerry(self):
        for rid in ("skerry_central", "skerry_landing", "skerry_shelter"):
            with self.subTest(rid=rid):
                self.assertEqual(map_renderer.get_zone_for_room(rid), "skerry")

    def test_zone_rooms_resolve_from_their_layout(self):
        # Read straight from the zone grids: each room id lives in its zone.
        self.assertEqual(map_renderer.get_zone_for_room("df_entrance"), "debris_field")
        self.assertEqual(map_renderer.get_zone_for_room("ws_loft"), "white_steps")
        self.assertEqual(map_renderer.get_zone_for_room("ct_heart"), "coral_thicket")
        self.assertEqual(map_renderer.get_zone_for_room("fw_armory"), "frozen_wreck")
        self.assertEqual(map_renderer.get_zone_for_room("vw_observation"), "verdant_wreck")

    def test_unknown_or_blank_rooms_return_none(self):
        self.assertIsNone(map_renderer.get_zone_for_room("no_such_room"))
        self.assertIsNone(map_renderer.get_zone_for_room(""))
        self.assertIsNone(map_renderer.get_zone_for_room(None))


class SkerryGridTests(unittest.TestCase):
    """_build_skerry_grid lays rooms out from exits, ignoring vertical links."""

    def test_neighbors_are_placed_by_direction_and_normalized(self):
        rooms = {
            "skerry_central": mkroom("skerry_central", exits={"north": "skerry_north",
                                                              "east": "skerry_east"}),
            "skerry_north": mkroom("skerry_north", exits={"south": "skerry_central"}),
            "skerry_east": mkroom("skerry_east", exits={"west": "skerry_central"}),
        }
        by_id = {rid: (r, c) for r, c, rid in map_renderer._build_skerry_grid(rooms)}
        # North sits one row up (negative), so the whole grid shifts down to 0;
        # east keeps its column and moves with the row shift.
        self.assertEqual(by_id["skerry_central"], (1, 0))
        self.assertEqual(by_id["skerry_north"], (0, 0))
        self.assertEqual(by_id["skerry_east"], (1, 1))
        self.assertEqual(min(r for r, c in by_id.values()), 0)
        self.assertEqual(min(c for r, c in by_id.values()), 0)

    def test_up_and_down_are_not_drawn_on_the_flat_grid(self):
        rooms = {
            "skerry_central": mkroom("skerry_central", exits={"up": "skerry_loft"}),
            "skerry_loft": mkroom("skerry_loft", exits={"down": "skerry_central"}),
        }
        by_id = {rid: (r, c) for r, c, rid in map_renderer._build_skerry_grid(rooms)}
        self.assertEqual(by_id, {"skerry_central": (0, 0)})

    def test_exits_leaving_the_skerry_are_ignored(self):
        rooms = {
            "skerry_central": mkroom("skerry_central", exits={"north": "df_entrance"}),
            "df_entrance": mkroom("df_entrance", zone="debris_field",
                                  exits={"south": "skerry_central"}),
        }
        by_id = {rid: (r, c) for r, c, rid in map_renderer._build_skerry_grid(rooms)}
        self.assertEqual(by_id, {"skerry_central": (0, 0)})

    def test_missing_central_or_empty_world_yields_no_grid(self):
        self.assertEqual(map_renderer._build_skerry_grid({}), [])
        rooms = {"df_entrance": mkroom("df_entrance", zone="debris_field")}
        self.assertEqual(map_renderer._build_skerry_grid(rooms), [])


class FogOfWarTests(unittest.TestCase):
    """_room_box and the connection helpers decide what each cell shows."""

    def _rooms(self):
        return {
            "a": mkroom("a", zone="skerry", discovered=True),
            "b": mkroom("b", zone="skerry", discovered=True, enemies=["rat"]),
            "hidden": mkroom("hidden", zone="skerry", discovered=False),
            "d": mkroom("d", zone="debris_field", discovered=False),
            "e": mkroom("e", zone="debris_field", discovered=True,
                        exits={"north": "d"}),
        }

    def test_current_room_shows_a_star(self):
        self.assertIn("[*]", map_renderer._room_box("a", self._rooms(), "a", "skerry"))

    def test_room_with_enemies_shows_bang(self):
        self.assertIn("[!]", map_renderer._room_box("b", self._rooms(), "a", "skerry"))

    def test_explored_room_shows_an_open_box(self):
        self.assertIn("[ ]", map_renderer._room_box("a", self._rooms(), "z", "skerry"))

    def test_unseen_room_with_a_known_neighbor_shows_a_question(self):
        box = map_renderer._room_box("d", self._rooms(), "a", "debris_field")
        self.assertIn("[?]", box)

    def test_unseen_room_with_no_known_neighbor_is_blank(self):
        self.assertEqual(map_renderer._room_box("hidden", self._rooms(), "a", "skerry").strip(), "")

    def test_missing_room_is_blank(self):
        self.assertEqual(map_renderer._room_box("ghost", self._rooms(), "a", "skerry").strip(), "")

    def test_connection_ignores_vertical_exits(self):
        rooms = {"a": mkroom("a", exits={"up": "loft"}), "loft": mkroom("loft", exits={"down": "a"})}
        self.assertFalse(map_renderer._are_connected("a", "loft", rooms))

    def test_connection_is_found_in_either_direction(self):
        rooms = {"a": mkroom("a", exits={"north": "b"}), "b": mkroom("b")}
        self.assertTrue(map_renderer._are_connected("a", "b", rooms))
        self.assertTrue(map_renderer._are_connected("b", "a", rooms))

    def test_unconnected_rooms_are_not_linked(self):
        rooms = {"a": mkroom("a", exits={"north": "b"}), "b": mkroom("b"), "c": mkroom("c")}
        self.assertFalse(map_renderer._are_connected("a", "c", rooms))

    def test_connection_is_invisible_until_something_is_discovered(self):
        rooms = {"a": mkroom("a", exits={"north": "b"}, discovered=False),
                 "b": mkroom("b", discovered=False)}
        self.assertFalse(map_renderer._visible_connection("a", "b", rooms))
        rooms["a"].discovered = True
        self.assertTrue(map_renderer._visible_connection("a", "b", rooms))


class ZoneMapRenderTests(unittest.TestCase):
    """render_zone_map draws one zone with fog-of-war and a legend."""

    def test_unknown_zone_reports_itself(self):
        lines = map_renderer.render_zone_map("bogus", {"a": mkroom("a")}, "a")
        self.assertIn("Unknown zone: bogus", plain("\n".join(lines)))

    def test_known_zone_shows_name_current_marker_and_legend(self):
        rooms = {"ws_loft": mkroom("ws_loft", zone="white_steps",
                                   exits={"south": "ws_shore"}),
                 "ws_shore": mkroom("ws_shore", zone="white_steps",
                                    exits={"north": "ws_loft"})}
        text = plain("\n".join(map_renderer.render_zone_map("white_steps", rooms, "ws_loft")))
        self.assertIn("The White Steps", text)
        self.assertIn("[*]", text)   # the current room
        self.assertIn("[ ]", text)   # an explored room
        for word in ("You", "Explored", "Unknown", "Enemies"):
            self.assertIn(word, text)

    def test_unexplored_neighbor_renders_as_a_question(self):
        rooms = {"ws_loft": mkroom("ws_loft", zone="white_steps",
                                   exits={"south": "ws_shore"}),
                 "ws_shore": mkroom("ws_shore", zone="white_steps", discovered=False)}
        text = plain("\n".join(map_renderer.render_zone_map("white_steps", rooms, "ws_loft")))
        self.assertIn("[?]", text)


class ZoneOverviewRenderTests(unittest.TestCase):
    """render_all_zones_overview lists every zone with discovery progress."""

    def _rooms(self):
        return {
            "df_entrance": mkroom("df_entrance", zone="debris_field", discovered=True),
            "df_cargo_bay": mkroom("df_cargo_bay", zone="debris_field", discovered=False),
        }

    def test_undiscovered_zones_are_hidden_as_unknown(self):
        text = plain("\n".join(
            map_renderer.render_all_zones_overview({}, self._rooms(), "df_entrance")))
        self.assertIn("Zone Overview", text)
        # The Debris Field's grid holds five rooms; one is discovered here.
        self.assertIn("The Debris Field", text)
        self.assertIn("1/5", text)
        # The four zones never visited show as undiscovered.
        self.assertIn("??? (undiscovered zone)", text)

    def test_current_zone_is_marked(self):
        text = plain("\n".join(
            map_renderer.render_all_zones_overview({}, self._rooms(), "df_entrance")))
        # The debris line carries the "you are here" marker.
        debris_line = [ln for ln in text.splitlines() if "Debris Field" in ln][0]
        self.assertIn("*", debris_line)


class MapCommandTests(unittest.TestCase):
    """The MAP command wires the renderer to a live, temporary world."""

    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(3)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)
        quiet = redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        self.g = Game()
        self.g.new_game()
        # Pass the opening so commands reach the command handlers, then put the
        # explorer on home ground in the explorer phase.
        self.play("skip")
        self.g.state["current_phase"] = "explorer"
        self.g.state["explorer_location"] = "skerry_landing"

    def play(self, *lines):
        for line in lines:
            self.g.handle_command(*parser.parse(line))

    def capture(self, *lines):
        with redirect_stdout(io.StringIO()) as buf:
            self.play(*lines)
        return buf.getvalue()

    def test_map_all_shows_the_zone_overview(self):
        self.assertIn("Zone Overview", plain(self.capture("map all")))

    def test_map_unknown_zone_gives_a_useful_error(self):
        out = plain(self.capture("map zargblat"))
        self.assertIn("Unknown zone", out)
        self.assertIn("Try:", out)

    def test_map_of_an_undiscovered_zone_says_so(self):
        self.assertIn("haven't discovered", plain(self.capture("map debris")))


if __name__ == "__main__":
    unittest.main()