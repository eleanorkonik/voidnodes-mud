"""Unit tests for the farming system. Never use a player's saves."""
import random
import unittest

from engine import farming


class FarmingTests(unittest.TestCase):
    def setUp(self):
        # Breeding mutates the global RNG; snapshot and restore it per test.
        self.addCleanup(random.setstate, random.getstate())

    # Synthetic specimens and plots keep these tests independent of data/specimens.json.

    def _growth_specimen(self, growth_time, speed):
        return {"growth_time": growth_time, "traits": {"speed": speed}}

    def _harvest_specimen(self):
        return {
            "id": "test_sp", "name": "Testsp", "family": "grain", "base_yield": 10,
            "traits": {"yield": 8, "nutrition": 6, "edible": 7, "diversity": 3,
                       "uniformity": 8, "utility": 4, "speed": 5},
            "produces": {"food_id": "test_grain", "utility_id": "test_fiber"},
        }

    def _seed_catalog(self):
        return {"s1": {"specimen_id": "s1", "name": "S1", "specimen_type": "seeds",
                       "family": "grain", "compatibility_group": "rose-1", "generation": 1,
                       "growth_time": 5, "traits": {"speed": 5}, "hidden_traits": {}}}

    def _store(self, name, qty, cal, shelf_life, day, category="c", pleasure=5):
        return {"item_id": name, "name": name, "quantity": qty, "calories": cal,
                "shelf_life": shelf_life, "pleasure": pleasure,
                "variety_category": category, "day_stored": day}

    # --- growth and traits ---

    def test_growth_per_day_is_one_plus_gardeners(self):
        self.assertEqual(farming.growth_per_day(0), 1)
        self.assertEqual(farming.growth_per_day(3), 4)

    def test_effective_growth_time_scales_with_speed(self):
        # speed 5 = normal, 10 = halved, 1 = 1.4x, clamped to a 1-day floor.
        self.assertEqual(farming.effective_growth_time(self._growth_specimen(10, 5)), 10)
        self.assertEqual(farming.effective_growth_time(self._growth_specimen(10, 10)), 5)
        self.assertEqual(farming.effective_growth_time(self._growth_specimen(10, 1)), 14)
        self.assertEqual(farming.effective_growth_time(self._growth_specimen(7, 8)), 5)
        self.assertEqual(farming.effective_growth_time(self._growth_specimen(1, 10)), 1)

    def test_get_trait_pair_returns_axis_and_opposite(self):
        self.assertEqual(farming.get_trait_pair("yield"), ("yield", "defense"))
        self.assertEqual(farming.get_trait_pair("defense"), ("defense", "yield"))
        self.assertEqual(farming.get_trait_pair("nutrition"), ("nutrition", "speed"))
        self.assertIsNone(farming.get_trait_pair("bogus"))

    # --- harvest -> food conversion ---

    def test_harvest_food_converts_traits_to_a_food_item(self):
        food, utility = farming.harvest_food(self._harvest_specimen())
        self.assertEqual(food["quantity"], 16)          # round(8 * 10 / 5)
        self.assertEqual(food["calories"], 70)          # 6 * 10 + 10
        self.assertEqual(food["pleasure"], 7)           # edible trait
        self.assertEqual(food["shelf_life"], 10)        # uniformity >= 7
        self.assertEqual(food["variety_category"], "grain")
        self.assertEqual(food["name"], "Testsp")

    def test_harvest_food_makes_a_cultivar_name_when_bred(self):
        food, _ = farming.harvest_food(self._harvest_specimen(), generation=2)
        self.assertEqual(food["name"], "Testsp cv.2")

    def test_harvest_food_utility_byproduct_needs_utility_three(self):
        _, utility = farming.harvest_food(self._harvest_specimen())
        self.assertEqual(utility["id"], "test_fiber")
        self.assertEqual(utility["quantity"], 1)        # max(1, 4 // 3)
        specimen = self._harvest_specimen()
        specimen["traits"]["utility"] = 2
        self.assertIsNone(farming.harvest_food(specimen)[1])

    def test_harvest_food_shelf_life_is_middling_without_extreme_traits(self):
        specimen = self._harvest_specimen()
        specimen["traits"]["uniformity"] = 4
        specimen["traits"]["diversity"] = 4
        self.assertEqual(farming.harvest_food(specimen)[0]["shelf_life"], 8)

    # --- food stores ---

    def test_add_to_stores_merges_matching_batches(self):
        stores = []
        item = {"id": "x", "name": "X", "calories": 70, "shelf_life": 10,
                "pleasure": 7, "variety_category": "grain", "quantity": 16}
        farming.add_to_stores(stores, item, 5)
        farming.add_to_stores(stores, item, 5)
        farming.add_to_stores(stores, item, 5, quantity=3)
        self.assertEqual(stores[0]["quantity"], 35)

    def test_add_to_stores_separates_by_day_and_calories(self):
        stores = []
        item = {"id": "x", "name": "X", "calories": 70, "shelf_life": 10,
                "pleasure": 7, "variety_category": "grain", "quantity": 16}
        farming.add_to_stores(stores, item, 6)
        other_cal = dict(item, calories=80)
        farming.add_to_stores(stores, other_cal, 6)
        self.assertEqual(len(stores), 2)

    def test_consume_food_eats_oldest_first_and_returns_calories(self):
        stores = [self._store("A", 3, 10, 5, 1), self._store("B", 2, 20, -1, 1)]
        # A (fresh) is eaten before B (preserved); 3 units of A + 1 of B = 50 cal.
        self.assertEqual(farming.consume_food(stores, 40, 3), 50)
        self.assertEqual([e["name"] for e in stores], ["B"])
        self.assertEqual(stores[0]["quantity"], 1)

    def test_consume_food_consumes_whole_units(self):
        stores = [self._store("A", 3, 10, 5, 1), self._store("B", 2, 20, -1, 1)]
        # Needing 25 still spends 3 units of A (30 cal) since units are whole.
        self.assertEqual(farming.consume_food(stores, 25, 3), 30)

    def test_remove_spoiled_drops_food_past_its_shelf_life(self):
        stores = [self._store("fresh", 2, 10, 5, 1), self._store("old", 1, 10, 3, 1),
                  self._store("pres", 4, 10, -1, 1)]
        spoiled = farming.remove_spoiled(stores, 5)
        self.assertEqual(spoiled, ["old"])
        self.assertEqual([e["name"] for e in stores], ["fresh", "pres"])

    def test_total_calories_sums_quantity_times_calories(self):
        stores = [self._store("A", 3, 10, 5, 1), self._store("B", 2, 20, -1, 1)]
        self.assertEqual(farming.total_calories(stores), 70)

    def test_days_of_food_divides_by_daily_need(self):
        stores = [self._store("A", 4, 25, 5, 1)]
        self.assertEqual(farming.days_of_food(stores, 2), 1.0)
        self.assertEqual(farming.days_of_food(stores, 1), 2.0)

    def test_days_of_food_is_abundant_for_zero_population(self):
        self.assertEqual(farming.days_of_food([self._store("A", 4, 25, 5, 1)], 0), 99)

    def test_variety_score_counts_nonempty_categories(self):
        stores = [self._store("A", 2, 10, 5, 1, "fruit"),
                  self._store("B", 3, 10, 5, 1, "fruit"),
                  self._store("C", 1, 10, 5, 1, "grain"),
                  self._store("D", 0, 10, 5, 1, "leaf")]
        self.assertEqual(farming.variety_score(stores), 2)

    def test_avg_pleasure_is_quantity_weighted(self):
        stores = [self._store("A", 2, 10, 5, 1, pleasure=5),
                  self._store("B", 3, 10, 5, 1, pleasure=10)]
        self.assertEqual(farming.avg_pleasure(stores), 8.0)
        self.assertEqual(farming.avg_pleasure([]), 0)

    # --- starvation tiers ---

    def test_starvation_tier_labels_by_days(self):
        self.assertEqual(farming.get_starvation_tier(5)["label"], "Well-supplied")
        self.assertEqual(farming.get_starvation_tier(3)["label"], "Low rations")
        self.assertEqual(farming.get_starvation_tier(2)["label"], "Low rations")
        self.assertEqual(farming.get_starvation_tier(1)["label"], "Hungry")
        self.assertEqual(farming.get_starvation_tier(0)["label"], "Starving")

    def test_starvation_tier_handles_extra_and_negative_days(self):
        self.assertEqual(farming.get_starvation_tier(10)["label"], "Well-supplied")
        self.assertEqual(farming.get_starvation_tier(-1)["label"], "Starving")

    # --- garden plots ---

    def test_make_empty_plot_has_ten_ten_ten_soil(self):
        plot = farming.make_empty_plot("p1")
        self.assertEqual((plot["id"], plot["plant"], plot["soil"]),
                         ("p1", None, {"n": 10, "p": 10, "k": 10}))

    def test_plant_specimen_populates_a_plot(self):
        plot = farming.make_empty_plot("p1")
        self.assertTrue(farming.plant_specimen(plot, "s1", 3, self._seed_catalog()))
        self.assertEqual(plot["plant"]["growth"], 0)
        self.assertEqual(plot["plant"]["growth_needed"], 5)
        self.assertEqual(plot["plant"]["planted_day"], 3)

    def test_plant_specimen_rejects_occupied_or_unknown(self):
        plot = farming.make_empty_plot("p1")
        farming.plant_specimen(plot, "s1", 3, self._seed_catalog())
        self.assertFalse(farming.plant_specimen(plot, "s1", 3, self._seed_catalog()))
        self.assertFalse(farming.plant_specimen(farming.make_empty_plot("p2"),
                                                 "nope", 3, self._seed_catalog()))

    def test_is_harvestable_needs_a_mature_plant(self):
        plot = farming.make_empty_plot("z")
        self.assertFalse(farming.is_harvestable(plot))
        catalog = self._seed_catalog()
        farming.plant_specimen(plot, "s1", 1, catalog)
        self.assertFalse(farming.is_harvestable(plot))
        plot["plant"]["growth"] = 5
        self.assertTrue(farming.is_harvestable(plot))

    def test_advance_growth_ticks_once_per_gardener_and_caps(self):
        plot = farming.make_empty_plot("g1")
        farming.plant_specimen(plot, "s1", 1, self._seed_catalog())
        self.assertEqual(farming.advance_growth([plot], 0), [])
        self.assertEqual(plot["plant"]["growth"], 1)

        fresh = farming.make_empty_plot("g2")
        farming.plant_specimen(fresh, "s1", 1, self._seed_catalog())
        self.assertEqual(farming.advance_growth([fresh], 4), ["g2"])
        self.assertEqual(fresh["plant"]["growth"], 5)   # capped at growth_needed

    # --- breeding ---

    def _breeder(self, specimen_id, name, generation, yield_a, yield_b):
        return {
            "specimen_id": specimen_id, "specimen_type": "seeds", "name": name,
            "family": "grain", "compatibility_group": "rose-1", "generation": generation,
            "traits": {"yield": yield_a, "defense": yield_b, "speed": 6, "nutrition": 4,
                       "specialist": 7, "generalist": 3, "uniformity": 5,
                       "diversity": 5, "edible": 9, "utility": 1},
            "hidden_traits": {},
        }

    def test_can_cross_pollinate_requires_seed_type(self):
        seeds = self._breeder("sa", "A", 1, 8, 2)
        cutting = dict(seeds, specimen_type="cutting")
        ok, _ = farming.can_cross_pollinate(seeds, cutting)
        self.assertFalse(ok)

    def test_can_cross_pollinate_same_group_is_compatible(self):
        a = self._breeder("sa", "A", 1, 8, 2)
        b = self._breeder("sb", "B", 1, 2, 8)
        self.assertEqual(farming.can_cross_pollinate(a, b), (True, "Compatible."))

    def test_can_cross_pollinate_adjacent_groups_still_breeds(self):
        a = self._breeder("sa", "A", 1, 8, 2)
        b = self._breeder("sb", "B", 1, 2, 8)
        b["compatibility_group"] = "rose-2"
        ok, _ = farming.can_cross_pollinate(a, b)
        self.assertTrue(ok)

    def test_can_cross_pollinate_distant_groups_are_incompatible(self):
        a = self._breeder("sa", "A", 1, 8, 2)
        b = self._breeder("sb", "B", 1, 2, 8)
        b["compatibility_group"] = "lily-1"
        ok, _ = farming.can_cross_pollinate(a, b)
        self.assertFalse(ok)

    def test_cross_pollinate_blends_axes_to_ten(self):
        a = self._breeder("sa", "A", 1, 8, 2)
        b = self._breeder("sb", "B", 2, 2, 8)
        random.seed(123)
        offspring = farming.cross_pollinate(a, b)
        self.assertTrue(1 <= len(offspring) <= 3)
        for child in offspring:
            self.assertEqual(child["specimen_type"], "seeds")
            self.assertEqual(child["generation"], 3)   # max(1, 2) + 1
            for axis_a, axis_b in farming.TRAIT_AXES:
                # Each axis pair is forced to sum to 10 and stay within 1-9.
                self.assertEqual(child["traits"][axis_a] + child["traits"][axis_b], 10)
                self.assertTrue(1 <= child["traits"][axis_a] <= 9)
                self.assertTrue(1 <= child["traits"][axis_b] <= 9)

    def test_select_for_trait_shifts_toward_and_back_from_opposite(self):
        plant = {"traits": {"yield": 5, "defense": 5}}
        self.assertTrue(farming.select_for_trait(plant, "yield"))
        self.assertEqual((plant["traits"]["yield"], plant["traits"]["defense"]), (6, 4))

    def test_select_for_trait_refuses_maxed_or_unknown(self):
        self.assertFalse(farming.select_for_trait({"traits": {"yield": 9, "defense": 1}}, "yield"))
        self.assertFalse(farming.select_for_trait({"traits": {"yield": 5, "defense": 5}}, "bogus"))

    def test_clone_plant_copies_all_fields_but_not_the_reference(self):
        src = {"specimen_id": "s1", "name": "S1", "specimen_type": "seeds", "family": "grain",
               "compatibility_group": "rose-1", "traits": {"yield": 5}, "generation": 1,
               "hidden_traits": {}, "health": "good"}
        clone = farming.clone_plant(src)
        self.assertEqual(clone, src)
        clone["traits"]["yield"] = 99
        self.assertEqual(src["traits"]["yield"], 5)

    def test_get_allowed_breeding_by_specimen_type(self):
        self.assertEqual(farming.get_allowed_breeding("seeds"),
                         ["cross-pollinate", "select", "bank"])
        self.assertEqual(farming.get_allowed_breeding("cutting"),
                         ["clone", "graft", "select", "bank"])
        self.assertEqual(farming.get_allowed_breeding("tuber"),
                         ["select", "bank", "backcross"])
        self.assertEqual(farming.get_allowed_breeding("spore"), ["select", "bank"])
        self.assertEqual(farming.get_allowed_breeding("transplant"),
                         ["graft", "clone", "bank"])
        self.assertEqual(farming.get_allowed_breeding("unknown"), ["bank"])

    def test_bank_and_withdraw_specimen(self):
        vault = []
        src = {"specimen_id": "s1", "name": "S1", "specimen_type": "seeds", "family": "grain",
               "compatibility_group": "rose-1", "traits": {"yield": 5}, "generation": 1,
               "hidden_traits": {}, "health": "good"}
        entry = farming.bank_specimen(vault, src)
        self.assertEqual(len(vault), 1)
        entry["traits"]["yield"] = 42          # stored copy is independent of the source
        self.assertEqual(src["traits"]["yield"], 5)
        self.assertEqual(farming.withdraw_specimen(vault, 0)["specimen_id"], "s1")
        self.assertEqual(vault, [])
        self.assertIsNone(farming.withdraw_specimen(vault, 0))

    # --- specimen data ---

    def test_is_specimen_and_get_specimen_use_the_catalog(self):
        catalog = farming.load_specimens()
        known_id = next(iter(catalog))
        self.assertTrue(farming.is_specimen(known_id))
        self.assertFalse(farming.is_specimen("no_such_specimen_xyz"))
        self.assertIsInstance(farming.get_specimen(known_id), dict)


if __name__ == "__main__":
    unittest.main()