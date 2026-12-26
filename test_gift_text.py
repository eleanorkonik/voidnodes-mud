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
        log = handle(loaded, "get rope", "give rope to varis")
        self.assertIn("Thank you", log)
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
