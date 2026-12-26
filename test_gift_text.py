"""Work gifts report only the gains that actually happened."""
import io
from contextlib import redirect_stdout

from main import Game
from test_building import BuildingTestBase, handle


class GiftTextTests(BuildingTestBase):
    def test_gift_caps_are_independent(self):
        game, npc_id = self.new_home()
        handle(game, "assign varis salvage", "south", "west")
        npc = game.npcs_db[npc_id]
        for mood in ("content", "happy"):
            for loyalty in (9, 10):
                with self.subTest(mood=mood, loyalty=loyalty):
                    npc.update(mood=mood, loyalty=loyalty)
                    # #158 limits a recruit to one rewarded masterwork gift per day,
                    # so clear the day marker to make each combo a genuine first gift.
                    npc.pop("last_gift_day", None)
                    self.give(game.steward, "masterwork:rope")
                    log = handle(game, "give rope to varis")
                    self.assertIn("Thank you", log)
                    self.assertEqual("happy" in log, mood != "happy")
                    self.assertEqual("Loyalty +1" in log, loyalty < 10)
                    self.assertEqual((npc["mood"], npc["loyalty"]), ("happy", 10))
                    self.assertNotIn("masterwork:rope", game.steward.inventory)
        handle(game, "save")
        loaded = Game()
        with redirect_stdout(io.StringIO()):
            loaded.load("tuft")
        # Caps survive the reload, and the recruit was already gifted that day, so a
        # masterwork rope now earns thanks only — no mood or loyalty gain.
        log = handle(loaded, "get rope", "give rope to varis")
        self.assertIn("good use", log)
        self.assertNotIn("Such fine work", log)
        self.assertNotIn("happy", log)
        self.assertNotIn("Loyalty +1", log)
        self.assertIn("10/10", handle(loaded, "organize"))

    def test_plain_gift_does_not_raise_loyalty(self):
        game, npc_id = self.new_home()
        handle(game, "assign varis salvage", "south", "west")
        npc = game.npcs_db[npc_id]
        before = npc["loyalty"]
        self.give(game.steward, "rope")
        self.assertIn("Thanks", handle(game, "give rope to varis"))
        self.assertEqual(npc["loyalty"], before)


def bring_here(g, npc_id):
    """Move a recruited NPC into the steward's current room so GIVE can target them."""
    npc = g.npcs_db[npc_id]
    room = g.current_room()
    npc["location"] = room.id
    npc["following"] = True
    if npc_id not in room.npcs:
        room.npcs.append(npc_id)
    return npc_id


def second_recruit(g, npc_id, name, room=None):
    """Inject a second recruited NPC into the given room (default: current)."""
    room = room or g.current_room()
    g.npcs_db[npc_id] = {
        "id": npc_id, "name": name, "mood": "content", "loyalty": 4,
        "location": room.id, "following": True, "recruited": True,
        "aspects": {}, "skills": {}, "stress": [],
        "consequences": {"mild": None, "moderate": None}, "encounter_pool": [],
    }
    g.state.setdefault("recruited_npcs", []).append(npc_id)
    room.add_npc(npc_id)
    return npc_id


class GiftLimitTests(BuildingTestBase):
    """Issue #158 — a masterwork gift rewards a recruit only once per game day.

    Before the fix a single masterwork rope could be GIVE/GET looped to push a
    recruit to loyalty 10 in one day. Now the first masterwork gift per recruit per
    day earns the mood/loyalty bonus; later gifts that day still transfer the work
    supply but earn thanks only. The day is tracked on the recruit's own data, so the
    limit holds across role switches, both players, and reloads. Plain gifts are
    untouched, no individual item copies are tracked, and nothing duplicates.
    """

    def test_repeated_masterwork_gift_rewards_only_the_first(self):
        # The exact exploit from #158: loyalty 4, one masterwork rope, six GIVE/GET
        # pairs used to reach 10. Now only the first gift of the day rewards.
        game, npc_id = self.new_home()
        bring_here(game, npc_id)
        npc = game.npcs_db[npc_id]
        npc.update(mood="content", loyalty=4)
        self.give(game.steward, "masterwork:rope")
        logs, day = [], game.state["day"]
        for _ in range(6):
            logs.append(handle(game, "give rope to varis"))
            handle(game, "get rope")
        joined = "\n".join(logs)
        self.assertEqual(npc["loyalty"], 5)                       # +1 once, not to the cap
        self.assertEqual(joined.count("Loyalty +1"), 1)
        self.assertEqual(joined.count("Such fine work"), 1)
        self.assertEqual(joined.count("Thanks again"), 5)         # the other five are thanks only
        self.assertEqual(npc["last_gift_day"], day)

    def test_second_recruit_has_its_own_daily_limit(self):
        # Two recruits: each gets its own first gift; gifting one does not consume the
        # other's, and a repeat to the first that day is thanks only.
        game, varis = self.new_home()
        bring_here(game, varis)
        ora = second_recruit(game, "ora", "Ora")
        game.npcs_db[varis].update(mood="content", loyalty=4)
        game.npcs_db[ora].update(mood="content", loyalty=4)
        self.give(game.steward, "masterwork:rope")

        self.assertIn("Loyalty +1", handle(game, "give rope to varis"))
        self.assertEqual(game.npcs_db[varis]["loyalty"], 5)
        handle(game, "get rope")

        self.assertIn("Loyalty +1", handle(game, "give rope to ora"))
        self.assertEqual(game.npcs_db[ora]["loyalty"], 5)
        handle(game, "get rope")

        # Varis already got his one gift today.
        second = handle(game, "give rope to varis")
        self.assertNotIn("Loyalty +1", second)
        self.assertNotIn("Such fine work", second)
        self.assertEqual(game.npcs_db[varis]["loyalty"], 5)

    def test_plain_gift_does_not_spend_the_masterwork_limit(self):
        # Plain gifts never reward and never count against the one masterwork/day limit.
        game, npc_id = self.new_home()
        bring_here(game, npc_id)
        npc = game.npcs_db[npc_id]
        npc.update(mood="content", loyalty=4)
        self.give(game.steward, "rope")
        plain = handle(game, "give rope to varis")
        self.assertNotIn("last_gift_day", npc)                    # a plain gift sets no day
        self.assertNotIn("Loyalty +1", plain)
        self.assertEqual(npc["loyalty"], 4)

        # The first masterwork gift still rewards.
        self.give(game.steward, "masterwork:rope")
        self.assertIn("Loyalty +1", handle(game, "give masterwork rope to varis"))
        self.assertEqual(npc["loyalty"], 5)
        handle(game, "get masterwork rope")

        # A second masterwork gift the same day is now gated.
        self.assertNotIn("Loyalty +1", handle(game, "give masterwork rope to varis"))

    def test_limit_survives_a_reload(self):
        # A repeated rope after reload is still gated on the same day.
        game, npc_id = self.new_home()
        bring_here(game, npc_id)
        npc = game.npcs_db[npc_id]
        npc.update(mood="content", loyalty=4)
        self.give(game.steward, "masterwork:rope")
        self.assertIn("Loyalty +1", handle(game, "give rope to varis"))
        self.assertEqual(npc["loyalty"], 5)
        handle(game, "get rope")
        handle(game, "save")

        loaded = Game()
        with redirect_stdout(io.StringIO()):
            loaded.load("tuft")
        self.assertEqual(loaded.npcs_db[npc_id]["last_gift_day"], game.state["day"])
        self.assertNotIn("Loyalty +1", handle(loaded, "give rope to varis"))
        self.assertNotIn("Such fine work", handle(loaded, "give rope to varis"))
        self.assertEqual(loaded.npcs_db[npc_id]["loyalty"], 5)    # no duplication of the reward

    def test_first_masterwork_gift_after_dawn_rewards_again(self):
        # The limit resets at dawn: a new day lets the first gift reward again.
        game, npc_id = self.new_home()
        bring_here(game, npc_id)
        npc = game.npcs_db[npc_id]
        npc.update(mood="content", loyalty=4)
        self.give(game.steward, "masterwork:rope")
        self.assertIn("Loyalty +1", handle(game, "give rope to varis"))
        self.assertEqual(npc["loyalty"], 5)
        handle(game, "get rope")

        handle(game, "rest")                                      # sleep at home -> a new day
        bring_here(game, npc_id)                              # the recruit is around again at dawn
        self.assertGreater(game.state["day"], npc["last_gift_day"])
        self.assertIn("Loyalty +1", handle(game, "give rope to varis"))
        self.assertEqual(game.npcs_db[npc_id]["loyalty"], 6)

    def test_old_save_without_a_gift_day_treats_the_first_gift_as_first(self):
        # Saves from before this feature have no last_gift_day key; the first gift
        # after upgrading must still reward (missing key must not read as "already gifted").
        game, npc_id = self.new_home()
        bring_here(game, npc_id)
        npc = game.npcs_db[npc_id]
        npc.update(mood="content", loyalty=4)
        npc.pop("last_gift_day", None)                            # simulate a pre-feature save
        self.give(game.steward, "masterwork:rope")
        self.assertIn("Loyalty +1", handle(game, "give rope to varis"))
        self.assertEqual(npc["loyalty"], 5)

    def test_mood_and_loyalty_caps_hold_on_the_first_gift(self):
        # A first gift to a recruit already at the caps must not crash or overflow, and
        # still consumes the day so a later gift is thanks only.
        game, npc_id = self.new_home()
        bring_here(game, npc_id)
        npc = game.npcs_db[npc_id]
        npc.update(mood="happy", loyalty=10)                      # both capped
        self.give(game.steward, "masterwork:rope")
        out = handle(game, "give rope to varis")
        self.assertIn("Such fine work", out)                      # it was still the first gift
        self.assertNotIn("Loyalty +1", out)
        self.assertEqual((npc["mood"], npc["loyalty"]), ("happy", 10))
        self.assertEqual(npc["last_gift_day"], game.state["day"])
        self.assertNotIn("Loyalty +1", handle(game, "give rope to varis"))

    def test_no_item_duplication_across_a_give_get_loop(self):
        # The work supply moves to the recruit's room and back; it never copies.
        game, npc_id = self.new_home()
        bring_here(game, npc_id)
        self.give(game.steward, "masterwork:rope")

        def total(g):
            return g.steward.inventory.count("masterwork:rope") + g.current_room().items.count("masterwork:rope")

        self.assertEqual(total(game), 1)
        for _ in range(6):
            handle(game, "give rope to varis")
            self.assertEqual(total(game), 1)                      # in the room, not duplicated
            handle(game, "get rope")
            self.assertEqual(total(game), 1)                      # back in the pack, still one
