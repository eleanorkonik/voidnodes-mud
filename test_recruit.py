"""Unit tests for the recruit persuasion puzzle. Never use a player's saves."""
import unittest

from engine import recruit


class RecruitTests(unittest.TestCase):
    # ── board helpers ────────────────────────────────────────────────

    def test_get_adjacent_returns_in_bounds_nsew_neighbors(self):
        self.assertEqual(recruit.get_adjacent(0, 0, 3), [(1, 0), (0, 1)])
        self.assertEqual(recruit.get_adjacent(2, 2, 3), [(1, 2), (2, 1)])
        self.assertEqual(recruit.get_adjacent(1, 1, 3), [(0, 1), (2, 1), (1, 0), (1, 2)])

    def test_direction_to_delta_maps_verbs_and_is_case_insensitive(self):
        self.assertEqual(recruit.direction_to_delta("WHEEDLE"), (-1, 0))
        self.assertEqual(recruit.direction_to_delta("SUGGEST"), (1, 0))
        self.assertEqual(recruit.direction_to_delta("APPEAL"), (0, -1))
        self.assertEqual(recruit.direction_to_delta("DESCRIBE"), (0, 1))
        self.assertEqual(recruit.direction_to_delta("wheedle"), (-1, 0))
        self.assertIsNone(recruit.direction_to_delta("BOGUS"))

    def test_calculate_threshold_clamps_between_floor_and_cap(self):
        # 3x3 board: floor 3, cap 7.
        self.assertEqual(recruit.calculate_threshold(5, 0, 3), 5)
        self.assertEqual(recruit.calculate_threshold(10, 0, 3), 7)   # capped
        self.assertEqual(recruit.calculate_threshold(2, 0, 3), 3)    # floored
        self.assertEqual(recruit.calculate_threshold(9, 2, 3), 5)    # easier with positive shifts
        self.assertEqual(recruit.calculate_threshold(9, -3, 3), 7)   # harder, still capped

    def test_calculate_threshold_scales_with_board_size(self):
        # 4x4 board: floor 6, cap 13.
        self.assertEqual(recruit.calculate_threshold(10, 0, 4), 10)
        self.assertEqual(recruit.calculate_threshold(20, 0, 4), 13)
        self.assertEqual(recruit.calculate_threshold(5, 0, 4), 6)

    # ── movement ─────────────────────────────────────────────────────

    def _state(self, pos, grid=3, visited=None, eliminated=None):
        return {"pos": pos, "grid_size": grid,
                "visited": set(visited or [pos]),
                "eliminated": set(eliminated or [])}

    def test_available_directions_lists_free_neighbors_in_order(self):
        self.assertEqual(recruit.get_available_directions(self._state((1, 1))),
                         ["WHEEDLE", "APPEAL", "SUGGEST", "DESCRIBE"])
        self.assertEqual(recruit.get_available_directions(self._state((0, 0))),
                         ["SUGGEST", "DESCRIBE"])

    def test_available_directions_skips_visited_and_eliminated(self):
        self.assertEqual(recruit.get_available_directions(
            self._state((1, 1), visited=[(1, 1), (0, 1)])),
            ["APPEAL", "SUGGEST", "DESCRIBE"])
        self.assertEqual(recruit.get_available_directions(
            self._state((1, 1), eliminated=[(2, 1)])),
            ["WHEEDLE", "APPEAL", "DESCRIBE"])

    def test_has_valid_moves(self):
        self.assertFalse(recruit.has_valid_moves(
            self._state((0, 0), visited=[(0, 0), (1, 0), (0, 1)])))
        self.assertTrue(recruit.has_valid_moves(self._state((1, 1))))

    def _full_state(self):
        return {"board": [["R", "G", "B"], ["G", "B", "R"], ["B", "R", "G"]],
                "pos": (1, 1), "grid_size": 3, "visited": {(1, 1)}, "eliminated": set(),
                "counters": {"R": 7, "G": 7, "B": 7}, "score": 1, "threshold": 5,
                "npc_data": {}}

    def test_apply_move_advances_position_score_and_counters(self):
        state = self._full_state()
        ok, messages = recruit.apply_move(state, "SUGGEST")
        self.assertTrue(ok)
        self.assertEqual(state["pos"], (2, 1))
        self.assertEqual(state["score"], 2)
        self.assertIn((2, 1), state["visited"])
        # Stepping a color resets its counter; the others tick down.
        self.assertEqual(state["counters"]["R"], recruit.MAX_COUNTER)
        self.assertEqual((state["counters"]["G"], state["counters"]["B"]), (6, 6))

    def test_apply_move_rejects_the_board_edge(self):
        state = self._full_state()
        state["pos"] = (0, 0)
        state["visited"] = {(0, 0)}
        ok, messages = recruit.apply_move(state, "WHEEDLE")
        self.assertFalse(ok)
        self.assertEqual(messages, ["That is the edge of the board."])

    def test_apply_move_rejects_a_revisited_tile(self):
        state = self._full_state()
        state["visited"].add((0, 1))
        ok, messages = recruit.apply_move(state, "WHEEDLE")
        self.assertFalse(ok)
        self.assertEqual(messages, ["You made that point once."])

    def test_apply_move_rejects_an_eliminated_tile(self):
        state = self._full_state()
        state["eliminated"].add((2, 1))
        ok, messages = recruit.apply_move(state, "SUGGEST")
        self.assertFalse(ok)
        self.assertEqual(messages, ["That tile has faded."])

    # ── board generation ─────────────────────────────────────────────

    def test_generate_validated_board_shape_and_colors(self):
        board, seed = recruit.generate_validated_board(3, 3, 12345)
        self.assertEqual((len(board), len(board[0])), (3, 3))
        colors = set(cell for row in board for cell in row)
        self.assertTrue(colors.issubset({"R", "G", "B"}))   # num_colors = 3
        self.assertIsInstance(seed, int)

    def test_generate_validated_board_is_deterministic_for_a_seed(self):
        board_a, _ = recruit.generate_validated_board(3, 3, 12345)
        board_b, _ = recruit.generate_validated_board(3, 3, 12345)
        self.assertEqual(board_a, board_b)

    def test_create_recruit_state_starts_at_center_with_full_counters(self):
        state = recruit.create_recruit_state("n", {"name": "Miria"}, 3, 3, 5, seed=999)
        self.assertEqual(state["grid_size"], 3)
        self.assertEqual(state["pos"], (1, 1))
        self.assertEqual(state["score"], 1)
        self.assertEqual(state["visited"], {(1, 1)})
        # The starting color stays at MAX; the others begin one tick down.
        self.assertEqual(sorted(state["counters"].values()), [6, 6, 7])

    def test_create_recruit_state_is_deterministic_for_a_seed(self):
        state_a = recruit.create_recruit_state("n", {"name": "Miria"}, 3, 3, 5, seed=999)
        state_b = recruit.create_recruit_state("n", {"name": "Miria"}, 3, 3, 5, seed=999)
        self.assertEqual(state_a["board"], state_b["board"])


if __name__ == "__main__":
    unittest.main()