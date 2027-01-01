"""Check all contributed zones together, including routes back home."""
import json
import unittest

from engine import save


class ZoneFiles(unittest.TestCase):
    def test_routes_and_rewards(self):
        items = save.load_data_file("items.json")
        for path in sorted((save.DATA_DIR / "zones" / "added").glob("*.json")):
            with self.subTest(zone=path.stem):
                z = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(z["id"], path.stem)
                self.assertTrue(z["landing_clue"].strip())
                self.assertTrue(z["aspect"]["text"].strip())
                rooms = {r["id"]: r for r in z["rooms"]}
                self.assertCountEqual([r for _, _, r in z["grid"]], rooms.keys())
                self.assertEqual(len({(x, y) for x, y, _ in z["grid"]}), len(rooms))
                self.assertIn("skerry_landing", rooms[z["entry_room"]]["exits"].values())
                for start in rooms:
                    seen = set()
                    todo = [start]
                    while todo:
                        key = todo.pop()
                        if key in seen or key == "skerry_landing":
                            continue
                        seen.add(key)
                        todo.extend(rooms[key]["exits"].values())
                        todo.extend(lock["target"] for lock in rooms[key].get("locked_exits", {}).values())
                    self.assertEqual(seen, set(rooms), start)
                art = z["artifact"]
                self.assertEqual(art["location"]["type"], "room")
                self.assertIn(art["location"]["id"], rooms)
                self.assertIs(type(art["mote_value"]), int)
                self.assertGreater(art["mote_value"], 0)
                self.assertTrue(art.get("keep_items") or art.get("daily_bonus"))
                for item in art.get("keep_items", []) + z["scavenge_pool"]:
                    self.assertIn(item, items)
                for room in rooms.values():
                    for item in room.get("items", []):
                        self.assertIn(item, items)
