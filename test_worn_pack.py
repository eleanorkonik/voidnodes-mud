"""Empty packs still show clothes the seed can eat."""
import io
from contextlib import redirect_stdout

from main import Game
from test_building import BuildingTestBase, handle


class WornPackTests(BuildingTestBase):
    def reload(self, game):
        handle(game, "save")
        loaded = Game()
        with redirect_stdout(io.StringIO()):
            loaded.load("tuft")
        return loaded

    def test_steward_sees_the_same_value_after_putting_the_dress_back_on(self):
        game = self.new_steward()
        packed = handle(game, "remove red sundress", "look red sundress")
        self.assertIn("2 motes", packed)
        handle(game, "wear red sundress")
        game = self.reload(game)
        pack = handle(game, "inventory")
        self.assertIn("(empty)", pack)
        self.assertIn("Red Sundress", pack)
        self.assertIn("Canvas Flats", pack)
        self.assertIn("2 motes", handle(game, "look red sundress"))
        before = game.seed.motes
        handle(game, "feed red sundress", "feed red sundress")
        self.assertEqual(game.seed.motes, before + 2)
        self.assertNotIn("Red Sundress", handle(game, "inventory"))

    def test_explorer_still_sees_boots_after_using_last_ration(self):
        game = self.new_steward()
        handle(game, "switch explorer")
        self.assertIn("Work Boots", handle(game, "inventory"))
        game.explorer.stress[0] = True
        handle(game, "use preserved food")
        game = self.reload(game)
        pack = handle(game, "inventory")
        self.assertIn("(empty)", pack)
        self.assertIn("Work Boots", pack)
        self.assertIn("Khaki Jumpsuit", pack)
        self.assertNotIn("Preserved Food", pack)

    def test_use_keeps_the_ration_until_it_can_help(self):
        self.check_ration("use preserved food")

    def test_eat_keeps_the_ration_until_it_can_help(self):
        self.check_ration("eat ration")

    def check_ration(self, line):
        game = self.new_steward()
        handle(game, "switch explorer")
        self.assertIn("stress", handle(game, "look preserved food"))
        reply = handle(game, line)
        self.assertIn("no stress", reply)
        game = self.reload(game)
        self.assertEqual(game.explorer.inventory.count("preserved_food"), 1)
        game.explorer.stress[0] = True
        handle(game, line)
        game = self.reload(game)
        self.assertFalse(any(game.explorer.stress))
        self.assertNotIn("preserved_food", game.explorer.inventory)

    def test_eat_cannot_trigger_an_artifact_or_feed_the_seed(self):
        game = self.new_steward()
        game.steward.inventory.extend(["bloom_catalyst", "preserved_food"])
        before = list(game.steward.inventory)
        motes = game.seed.motes
        game.steward.stress[0] = True
        handle(game, "eat bloom catalyst", "eat the", "eat food on seed")
        self.assertEqual(game.steward.inventory, before)
        self.assertTrue(game.steward.stress[0])
        handle(game, "EAT the preserved food")
        self.assertFalse(any(game.steward.stress))
        self.assertNotIn("preserved_food", game.steward.inventory)
        self.assertEqual(game.seed.motes, motes)
