"""Cook, share and eat in a temporary world."""
import io
from contextlib import redirect_stdout
from unittest.mock import patch

from engine import farming
from main import Game
from test_building import BuildingTestBase, handle, PASS


class MealTests(BuildingTestBase):
    def roll(self, game, recipe_id, bonus):
        recipe = game.recipes_db[recipe_id]
        game.state["discovered_recipes"].append(recipe_id)
        for mat, count in recipe["materials"].items():
            farming.add_to_stores(game.skerry.food_stores, {"id": mat}, game.state["day"], count)
        base = game.current_character().get_skill(recipe["skill"])
        with patch("engine.dice.skill_check", return_value=PASS) as check:
            log = handle(game, "craft " + recipe["name"])
        self.assertIn("Crafted", log)
        check.assert_called_once_with(base + bonus, recipe["difficulty"])

    def test_cakes_follow_the_role_until_dawn(self):
        game = self.new_steward()
        self.roll(game, "griddle_cakes", 0)
        game.steward.stress[0] = True
        self.assertIn("+1 Crafts", handle(game, "eat the cakes"))
        self.assertTrue(game.steward.stress[0])
        self.assertNotIn("griddle_cakes_meal", game.steward.inventory)
        self.roll(game, "griddle_cakes", 1)
        handle(game, "players 2", "pass", "save")
        loaded = Game()
        with redirect_stdout(io.StringIO()):
            loaded.load("tuft")
        self.assertIn("+1 Crafts", handle(loaded, "status"))
        self.assertIn("keep", handle(loaded, "use cakes"))
        self.assertEqual(loaded.steward.inventory.count("griddle_cakes_meal"), 1)
        self.roll(loaded, "spore_broth", 0)
        self.roll(loaded, "hearty_stew", 1)
        handle(loaded, "switch explorer")
        self.assertNotIn("+1 Crafts", handle(loaded, "status"))
        self.roll(loaded, "griddle_cakes", 0)
        self.assertIn("+1 Crafts", handle(loaded, "use griddle cakes"))
        self.roll(loaded, "hearty_stew", 1)
        handle(loaded, "switch steward", "rest")
        self.assertNotIn("+1 Crafts", handle(loaded, "status"))
        self.roll(loaded, "hearty_stew", 0)
        self.assertIn("+1 Crafts", handle(loaded, "eat cakes"))

    def test_hot_food_explains_and_clears_stress(self):
        game = self.new_steward()
        for meal in ("hearty_stew", "spore_broth"):
            self.roll(game, meal, 0)
            name = game.recipes_db[meal]["name"]
            self.assertIn("stress", handle(game, "look " + name))
            game.steward.stress[0] = True
            handle(game, "eat " + name)
            self.assertFalse(any(game.steward.stress))
