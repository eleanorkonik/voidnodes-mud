"""Regression tests for the return-trip hidden cache (#141).

On the second outing to a zone that is not cleared yet — and once per zone after
that until it is found — the explorer can ROOT around for a hidden cache at the
risk of one stress. The game states that risk before the choice, so a player can
ignore it or reach for it. These drive the real commands through the parser from a
fresh, isolated save (never a player's). Notice rolls are patched so success and
failure are decided independently of the dice, per the test-coverage playbook.

No production code beyond #141. Covers ignoring it, success, failure, a full pack,
a full stress track, repeated attempts, shared play, reloads and an older save.
"""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import parser, save
from live import LiveGame, Session
from main import Game
from test_combat import handle

# A Notice roll that meets DC 2 (shifts >= 0) opens the hollow; a miss (shifts < 0)
# makes the explorer's hand slip. The last element is the raw 4dF (each -1/0/+1) used
# only for the on-screen description, so it must stay a valid FATE roll.
SUCCESS = (3, 1, [1, 1, 0, -1])
FAILURE = (0, -1, [-1, -1, 0, 0])


class ReturnCacheTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(21)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)

    def start(self, seed=21):
        """A fresh game with the tutorial skipped, explorer at the landing pad."""
        random.seed(seed)
        g = Game()
        with redirect_stdout(io.StringIO()):
            g.new_game()
            g.handle_command("skip", [])
        g.state["explorer_location"] = "skerry_landing"
        return g

    def outing(self, g, result=SUCCESS):
        """First round trip: out to the dead ship and back home. Counts as one visit."""
        with patch("commands.movement.dice.skill_check", return_value=result):
            handle(g, "south", "south", "seek dead ship", "seek home")

    def back_to_the_ship(self, g, result=SUCCESS):
        """A round trip that ends at the dead ship's entrance, where the cache is offered."""
        with patch("commands.movement.dice.skill_check", return_value=result):
            return handle(g, "south", "south", "seek dead ship")

    def offered(self, g):
        """Make the second outing and return the arrival text carrying the cache offer."""
        self.outing(g)            # visit 1, back home
        return self.back_to_the_ship(g)  # visit 2, offered

    # ── tests ────────────────────────────────────────────────

    def test_no_cache_on_the_first_outing(self):
        """A first look at a place has no hidden hollow; the normal entry text stands."""
        g = self.start()
        out = self.back_to_the_ship(g)
        zone = g.current_room().zone
        self.assertNotIn("hidden hollow", out.lower())
        self.assertFalse(g._cache_available(zone))
        # The room still arrives and reads normally — the Notice check is untouched.
        self.assertIn(g.current_room().name, out)
        self.assertEqual(g.state.get("zone_visits", {}).get(zone), 1)

    def test_the_offer_appears_on_a_return_trip_and_can_be_ignored(self):
        """The second outing offers the hollow; leaving it be changes nothing yet."""
        g = self.start()
        out = self.offered(g)
        zone = g.current_room().zone
        self.assertIn("hidden hollow", out.lower())
        self.assertIn("risk", out.lower())
        self.assertIn("ROOT", out.upper())
        # Ignored: nothing spent, nothing found, the hollow still waits.
        self.assertEqual(g.state.get("zone_cache_found", []), [])
        self.assertTrue(g._cache_available(zone))
        # Go home and out once more: the hollow still waits to be tried.
        reminder = handle(g, "seek home", "south", "south", "seek dead ship")
        self.assertIn("still waits", reminder.lower())
        self.assertEqual(g.state.get("zone_cache_found", []), [])

    def test_success_finds_a_cache_once(self):
        """Rooting with a steady hand wins a find and closes the hollow for good."""
        g = self.start()
        self.offered(g)
        zone = g.current_room().zone
        before = len(g.explorer.inventory)
        with patch("commands.movement.dice.skill_check", return_value=SUCCESS):
            out = handle(g, "root")
        self.assertIn("hollow gives", out.lower())
        self.assertEqual(g.state["zone_cache_found"], [zone])
        self.assertEqual(len(g.explorer.inventory), before + 1)
        # Once found, the hollow has nothing left.
        again = handle(g, "root")
        self.assertIn("no hollow here", again.lower())
        self.assertEqual(g.state["zone_cache_found"], [zone])

    def test_failure_costs_one_stress_and_keeps_the_hollow_open(self):
        """A slip costs one stress box, and the hollow stays open for another try."""
        g = self.start()
        self.offered(g)
        with patch("commands.movement.dice.skill_check", return_value=FAILURE):
            out = handle(g, "root")
        self.assertIn("hand slips", out.lower())
        self.assertIn("one stress", out.lower())
        self.assertEqual(g.explorer.stress.count(True), 1)
        self.assertEqual(g.state.get("zone_cache_found", []), [])
        self.assertTrue(g._cache_available(g.current_room().zone))

    def test_full_pack_sets_the_find_down(self):
        """When the pack is full the find is dropped at the explorer's feet, not lost."""
        g = self.start()
        self.offered(g)
        room = g.current_room()
        before_inv = len(g.explorer.inventory)
        before_room = len(room.items)
        with patch.object(g, "_can_take_item", return_value=False), \
             patch("commands.movement.dice.skill_check", return_value=SUCCESS):
            out = handle(g, "root")
        self.assertIn("pack is full", out.lower())
        self.assertEqual(len(g.explorer.inventory), before_inv)
        self.assertEqual(len(room.items), before_room + 1)  # the find was set down here
        self.assertEqual(g.state["zone_cache_found"], [g.current_room().zone])

    def test_full_stress_track_opens_a_wound_not_a_takeout(self):
        """At a full stress track a slip becomes a named wound, not a take-out."""
        g = self.start()
        self.offered(g)
        g.explorer.stress = [True, True, True]
        with patch("commands.movement.dice.skill_check", return_value=FAILURE):
            out = handle(g, "root")
        self.assertIn("hand slips", out.lower())
        self.assertIn("a wound", out.lower())
        wound = [e["text"] for e in g.explorer.consequences["mild"]]
        self.assertIn("A slip at the hidden hollow", wound)
        self.assertNotIn("Pending", wound)

    def test_repeated_attempts_until_it_opens(self):
        """The explorer may keep trying — each slip a stress — until the hollow opens."""
        g = self.start()
        self.offered(g)
        zone = g.current_room().zone
        before = len(g.explorer.inventory)

        with patch("commands.movement.dice.skill_check", return_value=FAILURE):
            handle(g, "root")
        self.assertEqual(g.explorer.stress.count(True), 1)
        self.assertEqual(g.state.get("zone_cache_found", []), [])

        with patch("commands.movement.dice.skill_check", return_value=SUCCESS):
            out = handle(g, "root")
        self.assertIn("hollow gives", out.lower())
        self.assertEqual(g.state["zone_cache_found"], [zone])
        self.assertEqual(len(g.explorer.inventory), before + 1)

        done = handle(g, "root")
        self.assertIn("no hollow here", done.lower())

    def test_shared_terminal(self):
        """The offer and the dig both work over a shared terminal after a reload."""
        g = self.start()
        self.outing(g)              # visit 1, home
        g.save_game(silent=True)

        session = Session(self.reload(LiveGame))

        def move(seat, line):
            return session.turn(seat, line, session.view(seat))

        with patch("commands.movement.dice.skill_check", return_value=SUCCESS):
            move("1", "south")
            move("1", "south")
            offer = move("1", "seek dead ship")   # visit 2, offered in live play
            self.assertIn("hidden hollow", offer.lower())
            before = len(session.game.explorer.inventory)
            move("1", "root")
        zone = session.game.current_room().zone
        self.assertIn(zone, session.game.state["zone_cache_found"])
        self.assertEqual(len(session.game.explorer.inventory), before + 1)

    def test_reload_keeps_the_hollow_available(self):
        """Putting the game down and back keeps the unclaimed hollow waiting."""
        g = self.start()
        self.outing(g)             # visit 1
        self.back_to_the_ship(g)   # visit 2, offered, ends at the ship
        g.save_game(silent=True)
        slot = save._slot_name_for(g.state["world_seed_name"])

        g2 = Game()
        with redirect_stdout(io.StringIO()):
            g2.load(slot)
        self.assertEqual(g2.state.get("zone_visits", {}).get(g2.current_room().zone), 2)
        self.assertTrue(g2._cache_available(g2.current_room().zone))

        with patch("commands.movement.dice.skill_check", return_value=SUCCESS):
            out = handle(g2, "root")
        self.assertIn("hollow gives", out.lower())
        self.assertEqual(g2.state["zone_cache_found"], [g2.current_room().zone])

    def test_older_save_still_loads(self):
        """A save from before this feature loads clean and the cache works forward."""
        g = self.start()
        self.outing(g)
        self.back_to_the_ship(g)
        zone = g.current_room().zone
        for key in ("zone_visits", "zone_cache_found", "zone_cache_offered"):
            g.state.pop(key, None)
        g.save_game(silent=True)
        slot = save._slot_name_for(g.state["world_seed_name"])

        g2 = Game()
        with redirect_stdout(io.StringIO()):
            g2.load(slot)          # must not raise
        self.assertNotIn("zone_visits", g2.state)
        self.assertFalse(g2._cache_available(zone))

        # From the old save, two fresh outings offer the hollow again.
        with patch("commands.movement.dice.skill_check", return_value=SUCCESS):
            first = handle(g2, "seek home", "south", "south", "seek dead ship")
        self.assertNotIn("hidden hollow", first.lower())
        with patch("commands.movement.dice.skill_check", return_value=SUCCESS):
            second = handle(g2, "seek home", "south", "south", "seek dead ship")
        self.assertIn("hidden hollow", second.lower())

    def test_no_cache_in_a_cleared_zone(self):
        """A cleared (depleted) zone never offers a hollow, however often it is visited,
        and ROOT there finds nothing."""
        g = self.start()
        handle(g, "south", "south", "seek dead ship")   # stand in the debris field
        zone = g.current_room().zone
        g.state["zone_visits"] = {zone: 5}
        g.state.setdefault("cleared_zones", []).append(zone)
        self.assertFalse(g._cache_available(zone))
        out = handle(g, "root")
        self.assertEqual(g.state.get("zone_cache_found", []), [])
        self.assertNotIn("hollow gives", out.lower())

    def test_steward_gets_no_hollow_at_home(self):
        """The hollow is an explorer's risk; the steward rooting at home is turned away."""
        g = self.start()
        self.outing(g)
        self.back_to_the_ship(g)
        with redirect_stdout(io.StringIO()):
            g.handle_command(*parser.parse("switch steward"))
        out = handle(g, "root")
        self.assertEqual(g.state.get("zone_cache_found", []), [])
        self.assertNotIn("hollow gives", out.lower())

    def test_pry_alias_reaches_the_hollow(self):
        """The offer says 'reaching for it'; a player who types PRY reaches for it too."""
        g = self.start()
        self.offered(g)
        before = len(g.explorer.inventory)
        with patch("commands.movement.dice.skill_check", return_value=SUCCESS):
            out = handle(g, "pry")
        self.assertIn("hollow gives", out.lower())
        self.assertEqual(len(g.explorer.inventory), before + 1)
        self.assertEqual(g.state["zone_cache_found"], [g.current_room().zone])

    def test_dig_still_farms_and_misses_the_hollow(self):
        """DIG is a steward/garden verb. In the explorer phase it is turned aside, so a
        player who echoes 'dig' at the hollow does not reach it — a nearby case that must
        behave differently, per DESIGN.md principle 1."""
        g = self.start()
        self.offered(g)
        out = handle(g, "dig")
        self.assertEqual(g.state.get("zone_cache_found", []), [])
        self.assertTrue(g._cache_available(g.current_room().zone))
        self.assertNotIn("hollow gives", out.lower())

    def reload(self, cls=Game):
        game = cls()
        with redirect_stdout(io.StringIO()):
            game.load("tuft")
        game.running = True
        return game


if __name__ == "__main__":
    unittest.main()