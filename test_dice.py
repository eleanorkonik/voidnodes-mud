"""The FATE dice system — the game's single source of randomness.

Every fight, skill check, craft roll and opposed exchange runs through
`engine/dice.py`: 4dF rolls, skill checks against a difficulty, and opposed rolls.
A bug here corrupts every roll in the game, yet the module has no unit tests of its
own — every existing test patches `engine.dice.*` out and feeds it fixed results
(see test_combat, test_building, test_home_start, test_wreck_text), so the real
arithmetic is exercised only through play.

This suite tests the dice engine directly, against values worked out from FATE
theory rather than from the implementation:

* A Fudge die is -1, 0 or +1 with equal chance, so a 4dF sum lands in -4..+4 over
  3**4 = 81 equally likely outcomes, with frequencies 1,4,10,16,19,16,10,4,1
  (the trinomial coefficients of (x**-1 + 1 + x)**4, checked by hand). Over a large
  seeded sample each bucket must land within a few standard deviations of that.
* skill_check returns total = skill + roll, shifts = total - difficulty; a roll of
  +4 is the ceiling, so skill_check(0, 5) can never succeed and skill_check(0, -5)
  can never fail.
* opposed_roll shifts equal attacker_total - defender_total, so swapping the two
  seats negates the shifts, and equal totals tie at zero.
* dice_to_str and roll_description format by hand-checked symbol and string rules.

The exact-value tests pin `roll_4df` to fixed dice so they do not depend on the
random stream. Tests only — no production code changes.
"""
import random
import unittest
from unittest.mock import patch

from engine import dice

# 4dF sum frequencies out of 3**4 = 81 equally likely outcomes.
FAIR_COUNTS = {-4: 1, -3: 4, -2: 10, -1: 16, 0: 19, 1: 16, 2: 10, 3: 4, 4: 1}
FAIR_PROBS = {s: c / 81 for s, c in FAIR_COUNTS.items()}
SAMPLE = 81000  # a multiple of 81, so each expected bucket count is an integer
SEED = 20260607


class DiceTestBase(unittest.TestCase):
    def setUp(self):
        # Keep a seeded global RNG from leaking into other tests / test files.
        self.addCleanup(random.setstate, random.getstate())


class RollDistributionTests(DiceTestBase):
    """The raw 4dF roll stays in range, uses every Fudge face, and is fair."""

    def test_every_roll_is_four_fudge_dice_in_range(self):
        random.seed(SEED)
        for _ in range(SAMPLE):
            d = dice.roll_4df()
            self.assertEqual(len(d), 4)
            for face in d:
                self.assertIn(face, (-1, 0, 1))

    def test_total_stays_within_four_and_visits_every_value(self):
        random.seed(SEED)
        seen = set()
        for _ in range(SAMPLE):
            total = dice.roll_total()
            self.assertIn(total, range(-4, 5))
            seen.add(total)
        self.assertEqual(seen, set(range(-4, 5)))

    def test_distribution_matches_fate_theory(self):
        random.seed(SEED)
        counts = {s: 0 for s in range(-4, 5)}
        for _ in range(SAMPLE):
            counts[dice.roll_total()] += 1
        for total, prob in FAIR_PROBS.items():
            expected = SAMPLE * prob
            # A few standard deviations is wide enough to hold any correct roller
            # across Python versions, yet fails a die that is biased or misranged.
            sd = (SAMPLE * prob * (1 - prob)) ** 0.5
            self.assertAlmostEqual(counts[total], expected, delta=6 * sd,
                                   msg=f"sum {total}: got {counts[total]}, expected ~{expected}")

    def test_mean_is_near_zero(self):
        random.seed(SEED)
        mean = sum(dice.roll_total() for _ in range(SAMPLE)) / SAMPLE
        self.assertAlmostEqual(mean, 0.0, delta=0.1)


class RollTotalWithFixedDiceTests(unittest.TestCase):
    """roll_total adds four known faces — pinned so it needs no random stream."""

    def test_all_positive_faces(self):
        with patch.object(dice, "roll_4df", return_value=[1, 1, 1, 1]):
            self.assertEqual(dice.roll_total(), 4)

    def test_all_negative_faces(self):
        with patch.object(dice, "roll_4df", return_value=[-1, -1, -1, -1]):
            self.assertEqual(dice.roll_total(), -4)

    def test_all_blank_faces(self):
        with patch.object(dice, "roll_4df", return_value=[0, 0, 0, 0]):
            self.assertEqual(dice.roll_total(), 0)

    def test_mixed_faces(self):
        with patch.object(dice, "roll_4df", return_value=[-1, 0, 1, 1]):
            self.assertEqual(dice.roll_total(), 1)


class SkillCheckTests(unittest.TestCase):
    """skill_check: total = skill + roll, shifts = total - difficulty."""

    def test_default_difficulty_is_zero(self):
        with patch.object(dice, "roll_4df", return_value=[1, 0, -1, 1]):  # roll +1
            # total = 2 + 1 = 3, shifts = 3 - 0 = 3
            self.assertEqual(dice.skill_check(2), (3, 3, [1, 0, -1, 1]))

    def test_positive_shift_is_success(self):
        with patch.object(dice, "roll_4df", return_value=[1, 1, 1, 1]):  # roll +4
            self.assertEqual(dice.skill_check(2, 5), (6, 1, [1, 1, 1, 1]))

    def test_negative_skill_with_blank_roll(self):
        with patch.object(dice, "roll_4df", return_value=[0, 0, 0, 0]):  # roll 0
            self.assertEqual(dice.skill_check(-3, 0), (-3, -3, [0, 0, 0, 0]))

    def test_meeting_the_difficulty_is_a_success(self):
        # total exactly equals difficulty -> shifts 0, the boundary of success.
        with patch.object(dice, "roll_4df", return_value=[0, 0, 0, 0]):  # roll 0
            self.assertEqual(dice.skill_check(3, 3)[1], 0)

    def test_one_below_the_difficulty_fails(self):
        with patch.object(dice, "roll_4df", return_value=[0, 0, 0, 0]):  # roll 0
            self.assertEqual(dice.skill_check(3, 4)[1], -1)

    def test_ceiling_roll_can_never_clear_a_high_difficulty(self):
        # The best a 4dF roll can do is +4, so skill 0 vs difficulty 5 always fails.
        random.seed(SEED)
        for _ in range(SAMPLE):
            _, shifts, faces = dice.skill_check(0, 5)
            self.assertLess(shifts, 0)
            self.assertEqual(len(faces), 4)

    def test_floor_roll_always_clears_a_low_difficulty(self):
        # The worst a 4dF roll can do is -4, so skill 0 vs difficulty -5 always passes.
        random.seed(SEED)
        for _ in range(SAMPLE):
            _, shifts, faces = dice.skill_check(0, -5)
            self.assertGreater(shifts, 0)
            self.assertEqual(len(faces), 4)


class OpposedRollTests(unittest.TestCase):
    """opposed_roll: shifts = attacker_total - defender_total."""

    def test_strong_attack_weak_defense(self):
        with patch.object(dice, "roll_4df", side_effect=[[1, 1, 1, 1], [-1, -1, -1, -1]]):
            # atk 2 + 4 = 6, def 1 - 4 = -3, shifts 6 - (-3) = 9
            self.assertEqual(
                dice.opposed_roll(2, 1),
                (6, -3, 9, [1, 1, 1, 1], [-1, -1, -1, -1]))

    def test_equal_totals_tie_at_zero(self):
        with patch.object(dice, "roll_4df", return_value=[0, 0, 0, 0]):
            self.assertEqual(dice.opposed_roll(2, 2), (2, 2, 0, [0, 0, 0, 0], [0, 0, 0, 0]))

    def test_swapping_seats_negates_the_shifts(self):
        # Same dice both ways, so only the skills differ: the shifts must flip sign.
        with patch.object(dice, "roll_4df", return_value=[1, 0, 0, 0]):  # roll +1
            shifts_ab = dice.opposed_roll(3, 1)[2]
            shifts_ba = dice.opposed_roll(1, 3)[2]
            self.assertEqual(shifts_ab, -shifts_ba)


class FormattingTests(unittest.TestCase):
    """dice_to_str and roll_description render faces and totals by fixed rules."""

    def test_dice_to_str_all_faces(self):
        self.assertEqual(dice.dice_to_str([1, 1, 1, 1]), "+ + + +")
        self.assertEqual(dice.dice_to_str([-1, -1, -1, -1]), "- - - -")
        self.assertEqual(dice.dice_to_str([0, 0, 0, 0]), "0 0 0 0")

    def test_dice_to_str_mixed(self):
        self.assertEqual(dice.dice_to_str([-1, 0, 1, 1]), "- 0 + +")

    def test_dice_to_str_empty(self):
        self.assertEqual(dice.dice_to_str([]), "")

    def test_roll_description_with_skill_name(self):
        # skill +2, faces sum +4 -> total +6
        self.assertEqual(
            dice.roll_description([1, 1, 1, 1], 2, "Rapier"),
            "Rapier (+2) [+ + + +] = +4 → Total: +6")

    def test_roll_description_without_skill_name(self):
        # skill 0, faces sum 0 -> total 0
        self.assertEqual(
            dice.roll_description([0, 0, 0, 0], 0),
            "Skill (+0) [0 0 0 0] = +0 → Total: +0")

    def test_roll_description_negative_skill(self):
        # skill -2, faces sum -1 -> total -3
        self.assertEqual(
            dice.roll_description([-1, -1, 0, 1], -2, "Stealth"),
            "Stealth (-2) [- - 0 +] = -1 → Total: -3")


if __name__ == "__main__":
    unittest.main()