"""Unit tests for FATE aspect helpers. Never use a player's saves."""
import unittest

from engine import aspects


class AspectsTests(unittest.TestCase):
    # ── aspect normalization ─────────────────────────────────────────

    def test_normalize_aspect_accepts_bare_string(self):
        self.assertEqual(aspects.normalize_aspect("Battle-Scarred Veteran"),
                         ("Battle-Scarred Veteran", []))

    def test_normalize_aspect_reads_dict_text_and_affinity(self):
        self.assertEqual(
            aspects.normalize_aspect({"text": "Wary of Ships", "affinity": ["Fight", "Physique"]}),
            ("Wary of Ships", ["Fight", "Physique"]))

    def test_normalize_aspect_defaults_missing_keys(self):
        self.assertEqual(aspects.normalize_aspect({"text": "Lonely"}), ("Lonely", []))
        self.assertEqual(aspects.normalize_aspect({"affinity": ["Notice"]}), ("", ["Notice"]))
        self.assertEqual(aspects.normalize_aspect({}), ("", []))

    def test_normalize_aspect_coerces_non_strings(self):
        self.assertEqual(aspects.normalize_aspect(123), ("123", []))

    # ── invoke bonus ─────────────────────────────────────────────────

    def test_calc_invoke_bonus_is_two_for_universal_or_matching(self):
        self.assertEqual(aspects.calc_invoke_bonus([], "Fight"), 2)      # universal
        self.assertEqual(aspects.calc_invoke_bonus(None, "Fight"), 2)    # empty affinity
        self.assertEqual(aspects.calc_invoke_bonus(["Fight", "Physique"], "Fight"), 2)

    def test_calc_invoke_bonus_is_one_for_nonmatching_affinity(self):
        self.assertEqual(aspects.calc_invoke_bonus(["Physique"], "Fight"), 1)

    # ── consequence cures ────────────────────────────────────────────

    def test_get_cure_for_consequence_matches_injury_type(self):
        self.assertEqual(aspects.get_cure_for_consequence("Wounded by a wolf"), "bandages")
        self.assertEqual(aspects.get_cure_for_consequence("Burned badly"), "bandages")

    def test_get_cure_for_consequence_defaults_and_blanks(self):
        self.assertEqual(aspects.get_cure_for_consequence("Cursed by a hex"), "bandages")
        self.assertIsNone(aspects.get_cure_for_consequence(""))
        self.assertIsNone(aspects.get_cure_for_consequence(None))

    # ── consequence healing tiers ────────────────────────────────────

    def test_effective_severity_downgrades_one_tier_per_recovery(self):
        self.assertEqual(aspects._effective_severity("severe", 0), "severe")
        self.assertEqual(aspects._effective_severity("severe", 1), "moderate")
        self.assertEqual(aspects._effective_severity("severe", 2), "mild")
        self.assertEqual(aspects._effective_severity("moderate", 1), "mild")

    def test_effective_severity_is_none_when_fully_healed(self):
        self.assertIsNone(aspects._effective_severity("severe", 3))
        self.assertIsNone(aspects._effective_severity("moderate", 2))
        self.assertIsNone(aspects._effective_severity("mild", 1))

    def test_effective_severity_passes_through_unknown_severity(self):
        self.assertEqual(aspects._effective_severity("weird", 5), "weird")


if __name__ == "__main__":
    unittest.main()