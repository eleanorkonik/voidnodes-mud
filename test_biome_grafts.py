"""These six real habitats opt into the same safe graft contract."""
import unittest

from engine import save, zones


class BiomeGrafts(unittest.TestCase):
    def test_biomes_join_by_choice(self):
        items = save.load_data_file("items.json")
        expected = {"apple_slope":"montane fruit forest", "ash_grove":"temperate forest",
                    "glass_dunes":"desert", "ink_fen":"wetland", "night_fold":"grassland",
                    "storm_crag":"alpine"}
        for key, biome in expected.items():
            with self.subTest(zone=key):
                data = save.load_data_file(f"zones/added/{key}.json")
                zones.validate(data, items)
                self.assertEqual(data["graft"], {"cost":40,"habitat":biome})
                self.assertIn("skerry_landing", next(r["exits"].values() for r in data["rooms"] if r["id"]==data["entry_room"]))

    def test_existing_world_adds_eligibility_without_replacing_rooms(self):
        state = save.new_game_state()
        before = state["zones"]["apple_slope"]
        before.pop("graft")
        entry = next(r for r in before["rooms"] if r["id"] == before["entry_room"])
        entry["description"] = "My saved slope."
        entry["items"].append("wire")
        old_artifact = state["zone_artifacts"]["apple_slope"]
        save._add_zones(state)
        self.assertEqual(before["graft"]["cost"], 40)
        self.assertEqual(entry["description"], "My saved slope.")
        self.assertIn("wire", entry["items"])
        self.assertEqual(state["zone_artifacts"]["apple_slope"], old_artifact)
        # An incompatible saved path is left alone, never reconnected.
        before.pop("graft")
        entry["exits"].pop("south")
        save._add_zones(state)
        self.assertNotIn("graft", before)
        self.assertNotIn("south", entry["exits"])
