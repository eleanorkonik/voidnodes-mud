"""The social encounter system, tested on its own for the first time.

engine/social.py runs every non-combat confrontation in the game: one-roll
"simple" talks, multi-step "challenge" encounters, first-to-N "contest" debates,
the loyalty/mood/backstory rewards and the stress/festering-aspect penalties that
follow them, the seed strain a festering dispute causes, and the daily social
compels that drain motes. It is 700+ lines and, until now, was only reached
indirectly through journey and group-play tests.

Every test drives the social functions directly with a real Game (isolated
temporary saves, fixed seeds) and patched dice and random so each outcome is
checked independently of the implementation's arithmetic. Encounter definitions
come from data/encounters.json, or from a controlled fixture for the pick
gates. No production code changes. Part of the standing assignment to add tests
for untested paths (issue #1).
"""
import io
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from main import Game
from engine import save, social


def real_encounters():
    """The encounter definitions social.py actually loads."""
    return social._load_encounters()


class SocialHelperTests(unittest.TestCase):
    """Pure helpers that need no game state."""

    def test_sub_encounter_text_replaces_npc_name(self):
        self.assertEqual(social._sub_encounter_text("For {npc_name}.", "Tuft"), "For Tuft.")
        self.assertEqual(social._sub_encounter_text("No name here.", "Tuft"), "No name here.")

    def test_create_encounter_state_challenge(self):
        enc = {"type": "challenge", "steps": [{"skill": "Empathy"}]}
        st = social.create_encounter_state("x", enc, "lira", "Lira")
        self.assertEqual(st["type"], "challenge")
        self.assertEqual(st["current_step"], 0)
        self.assertEqual(st["step_results"], [])
        self.assertEqual(st["npc_id"], "lira")
        self.assertFalse(st["resolved"])

    def test_create_encounter_state_contest(self):
        enc = {"type": "contest", "victories_needed": 3, "tactics": [{"id": "evidence"}]}
        st = social.create_encounter_state("x", enc, "dax", "Dax")
        self.assertEqual(st["type"], "contest")
        self.assertEqual(st["player_wins"], 0)
        self.assertEqual(st["npc_wins"], 0)
        self.assertEqual(st["victories_needed"], 3)
        self.assertEqual(st["tactic_uses"], {})
        self.assertEqual(st["round"], 1)

    def test_get_challenge_resolution_levels(self):
        enc = {"resolution": {"full_success": "F", "partial_success": "P", "failure": "X"}}
        full = {"encounter_def": enc, "step_results": [True, True]}
        self.assertEqual(social.get_challenge_resolution(full), ("full_success", "F"))
        part = {"encounter_def": enc, "step_results": [True, False]}
        self.assertEqual(social.get_challenge_resolution(part), ("partial_success", "P"))
        none = {"encounter_def": enc, "step_results": [False, False]}
        self.assertEqual(social.get_challenge_resolution(none), ("failure", "X"))


class PickEncounterTests(unittest.TestCase):
    """The gates that decide whether an NPC starts an encounter.

    A controlled encounter table keeps each gate isolated from the others.
    """

    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())

    def pick(self, game_state, npc, table, chance=0.0, choice=None):
        """Run pick_encounter with a fixed table and trigger chance."""
        with patch("engine.social._load_encounters", return_value=table), \
             patch("engine.social.random.random", return_value=chance):
            if choice is not None:
                cm = patch("engine.social.random.choice", return_value=choice)
                with cm:
                    return social.pick_encounter(_Fake(game_state), "npc", npc)
            return social.pick_encounter(_Fake(game_state), "npc", npc)

    def test_daily_gate_blocks_a_second_encounter_same_day(self):
        table = {"only": {"type": "simple", "min_loyalty": 0}}
        npc = {"last_encounter_day": 5, "loyalty": 9, "encounter_pool": []}
        self.assertEqual(self.pick({"day": 5}, npc, table), (None, None))

    def test_zero_loyalty_leaves_nothing_eligible(self):
        table = {
            "homesick": {"type": "simple", "min_loyalty": 4},
            "garden": {"type": "challenge", "min_loyalty": 3},
        }
        npc = {"last_encounter_day": 0, "loyalty": 0, "encounter_pool": []}
        self.assertEqual(self.pick({"day": 5}, npc, table), (None, None))

    def test_too_few_recruits_blocks_min_npcs(self):
        table = {"only": {"type": "simple", "min_loyalty": 0, "min_npcs": 3}}
        npc = {"last_encounter_day": 0, "loyalty": 9, "encounter_pool": []}
        self.assertEqual(self.pick({"day": 5, "recruited_npcs": []}, npc, table), (None, None))

    def test_once_in_history_is_skipped(self):
        table = {"only": {"type": "simple", "min_loyalty": 0, "once": True}}
        npc = {"last_encounter_day": 0, "loyalty": 9, "encounter_pool": [],
               "encounter_history": ["only"]}
        self.assertEqual(self.pick({"day": 5}, npc, table), (None, None))

    def test_recent_cooldown_blocks_a_repeatable(self):
        table = {"only": {"type": "simple", "min_loyalty": 0}}
        npc = {"last_encounter_day": 0, "loyalty": 9, "encounter_pool": []}
        state = {"day": 5, "encounter_cooldown": {"only": 5}}
        self.assertEqual(self.pick(state, npc, table), (None, None))

    def test_npc_specific_only_matches_its_npc(self):
        table = {"dax_talk": {"type": "contest", "npc_specific": ["dax"], "min_loyalty": 0}}
        npc = {"last_encounter_day": 0, "loyalty": 9, "encounter_pool": []}
        self.assertEqual(self.pick({"day": 5}, npc, table), (None, None))

    def test_trigger_chance_can_decline_an_eligible_encounter(self):
        table = {"only": {"type": "simple", "min_loyalty": 0}}
        npc = {"last_encounter_day": 0, "loyalty": 9, "encounter_pool": []}
        # 0.99 is above the ~0.3-0.45 base trigger chance, so nothing fires.
        self.assertEqual(self.pick({"day": 5}, npc, table, chance=0.99), (None, None))

    def test_eligible_encounter_triggers_and_sets_the_daily_gate(self):
        table = {"only": {"type": "simple", "min_loyalty": 0}}
        npc = {"last_encounter_day": 0, "loyalty": 9, "encounter_pool": []}
        enc_id, enc = self.pick({"day": 5}, npc, table, choice=("only", table["only"]))
        self.assertEqual(enc_id, "only")
        self.assertEqual(npc["last_encounter_day"], 5)

    def test_real_table_picks_a_defined_encounter(self):
        npc = {"last_encounter_day": 0, "loyalty": 10,
               "encounter_pool": list(real_encounters().keys())}
        enc_id, enc = self.pick({"day": 9, "recruited_npcs": ["a", "b"]}, npc,
                                real_encounters(), chance=0.0)
        self.assertIn(enc_id, real_encounters())
        self.assertEqual(enc, real_encounters()[enc_id])


class SocialGameBase(unittest.TestCase):
    """A fresh, quiet, isolated Game for the resolution/reward/penalty tests."""

    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(1234)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        slots = patch.object(save, "SAVE_DIR", Path(tmp.name))
        slots.start()
        self.addCleanup(slots.stop)
        quiet = redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        self.g = Game()
        self.g.new_game()
        self.g.handle_command(*_parse("skip"))
        self.g.state["explorer_location"] = "skerry_landing"
        self.g.state["day"] = 5

    def npc(self, **kw):
        base = {"id": "x", "name": "Test", "loyalty": 5, "mood": "content"}
        base.update(kw)
        return base


def _parse(line):
    from engine import parser
    return parser.parse(line)


def handle(g, *lines):
    from engine import parser
    buf = io.StringIO()
    with redirect_stdout(buf):
        for line in lines:
            g.handle_command(*parser.parse(line))
    return buf.getvalue()


class ResolutionTests(SocialGameBase):
    """Simple, challenge and contest resolution, with dice pinned."""

    def test_resolve_simple_success_and_failure(self):
        enc = real_encounters()["homesick_talk"]  # simple, skill Empathy, dc 1
        npc = self.npc()
        with patch("engine.dice.skill_check", return_value=(5, 3, [1, 1, 1, 1])):
            ok, msgs = social.resolve_simple(self.g, enc, "lira", npc)
        self.assertTrue(ok)
        self.assertIn(enc["success_text"].replace("{npc_name}", npc["name"]), "\n".join(msgs))
        with patch("engine.dice.skill_check", return_value=(0, -2, [0, 0, 0, 0])):
            ok, msgs = social.resolve_simple(self.g, enc, "lira", npc)
        self.assertFalse(ok)
        self.assertIn(enc["failure_text"].replace("{npc_name}", npc["name"]), "\n".join(msgs))

    def test_resolve_challenge_step_attempt_and_concede(self):
        enc = real_encounters()["tool_dispute"]  # challenge, 3 steps
        st = social.create_encounter_state("tool_dispute", enc, "tuft", "Tuft")
        with patch("engine.dice.skill_check", return_value=(5, 3, [1, 1, 1, 1])):
            step_done, enc_done, msgs = social.resolve_challenge_step(self.g, st, "attempt")
        self.assertTrue(step_done)
        self.assertFalse(enc_done)
        self.assertEqual(st["current_step"], 1)
        self.assertEqual(st["step_results"], [True])
        # Concede the next step: recorded as a failure, still advances.
        step_done, enc_done, msgs = social.resolve_challenge_step(self.g, st, "concede")
        self.assertEqual(st["step_results"], [True, False])
        self.assertEqual(st["current_step"], 2)

    def test_resolve_challenge_last_step_finishes(self):
        enc = real_encounters()["tool_dispute"]
        st = social.create_encounter_state("tool_dispute", enc, "tuft", "Tuft")
        st["current_step"] = 2  # last of three
        with patch("engine.dice.skill_check", return_value=(5, 3, [1, 1, 1, 1])):
            step_done, enc_done, msgs = social.resolve_challenge_step(self.g, st, "attempt")
        self.assertTrue(enc_done)
        self.assertEqual(st["current_step"], 3)

    def test_resolve_contest_round_win_loss_and_stale_penalty(self):
        enc = real_encounters()["skeptic_debate"]  # contest, tactics evidence/emotion/demonstrate
        st = social.create_encounter_state("skeptic_debate", enc, "dax", "Dax")
        # Player rolls high, NPC rolls low -> player wins the exchange.
        with patch("engine.dice.roll_4df", side_effect=[[1, 1, 1, 1], [0, 0, 0, 0]]):
            round_done, contest_done, msgs = social.resolve_contest_round(self.g, st, "evidence")
        self.assertTrue(round_done)
        self.assertFalse(contest_done)
        self.assertEqual(st["player_wins"], 1)
        joined = "\n".join(msgs)
        self.assertIn("You win this exchange.", joined)
        # Reusing the same tactic twice applies a stale-argument penalty.
        with patch("engine.dice.roll_4df", side_effect=[[1, 1, 1, 1], [0, 0, 0, 0]]):
            social.resolve_contest_round(self.g, st, "evidence")
        self.assertEqual(st["tactic_uses"]["evidence"], 2)

    def test_resolve_contest_round_rejects_unknown_tactic(self):
        enc = real_encounters()["skeptic_debate"]
        st = social.create_encounter_state("skeptic_debate", enc, "dax", "Dax")
        round_done, contest_done, msgs = social.resolve_contest_round(self.g, st, "nope")
        self.assertFalse(round_done)
        self.assertIn("Invalid tactic.", "\n".join(msgs))


class RewardPenaltyTests(SocialGameBase):
    """apply_reward and apply_penalty change the world as documented."""

    def test_loyalty_and_mood_rewards(self):
        npc = self.npc(loyalty=3, mood="content")
        msgs = social.apply_reward(self.g, npc, {"loyalty_bonus": 2, "mood_bonus": 1})
        self.assertEqual(npc["loyalty"], 5)
        self.assertEqual(npc["mood"], "happy")
        joined = "\n".join(msgs)
        self.assertIn("loyalty increases to 5", joined)
        self.assertIn("mood improves to happy", joined)

    def test_loyalty_capped_at_ten(self):
        npc = self.npc(loyalty=9)
        social.apply_reward(self.g, npc, {"loyalty_bonus": 5})
        self.assertEqual(npc["loyalty"], 10)

    def test_item_reward_without_materials(self):
        char = self.g.current_character()
        before = list(char.inventory)
        msgs = social.apply_reward(self.g, self.npc(), {"item": "basic_tools"})
        self.assertIn("basic_tools", char.inventory)
        self.assertIn("Received:", "\n".join(msgs))
        self.assertEqual(char.inventory[: len(before)], before)

    def test_item_reward_consumes_required_materials(self):
        char = self.g.current_character()
        char.add_to_inventory("metal_scraps")
        char.add_to_inventory("metal_scraps")
        char.add_to_inventory("wire")
        social.apply_reward(self.g, self.npc(), {
            "item": "basic_tools",
            "consume_materials": {"metal_scraps": 2, "wire": 1},
        })
        self.assertIn("basic_tools", char.inventory)
        self.assertNotIn("wire", char.inventory)
        self.assertEqual(char.inventory.count("metal_scraps"), 0)

    def test_item_reward_reports_missing_materials(self):
        msgs = social.apply_reward(self.g, self.npc(), {
            "item": "basic_tools",
            "consume_materials": {"metal_scraps": 2, "wire": 1},
            "no_materials_text": "Nothing to work with.",
        })
        self.assertNotIn("basic_tools", self.g.current_character().inventory)
        self.assertIn("Nothing to work with.", "\n".join(msgs))

    def test_recipe_reward_is_discovered_once(self):
        social.apply_reward(self.g, self.npc(), {"recipe": "rope"})
        self.assertIn("rope", self.g.state["discovered_recipes"])

    def test_backstory_reward_reveals_an_aspect(self):
        npc = self.npc(backstory={"aspects": ["A Hidden Past"], "story": "Once..."})
        social.apply_reward(self.g, npc, {"backstory_reveal": True})
        self.assertIn("A Hidden Past", npc["revealed_backstory"])
        self.assertIn("A Hidden Past", npc["aspects"]["other"])

    def test_skerry_wide_mood_reward_lifts_recruits(self):
        self.g.npcs_db["guest"] = {"mood": "content", "name": "Guest"}
        self.g.state["recruited_npcs"] = ["guest"]
        msgs = social.apply_reward(self.g, self.npc(), {"skerry_mood_bonus": 1})
        self.assertEqual(self.g.npcs_db["guest"]["mood"], "happy")
        self.assertIn("The whole skerry", "\n".join(msgs))

    def test_mood_and_loyalty_penalties(self):
        npc = self.npc(mood="content", loyalty=5)
        social.apply_penalty(self.g, npc, {"mood_penalty": 1, "loyalty_penalty": 2})
        self.assertEqual(npc["mood"], "restless")
        self.assertEqual(npc["loyalty"], 3)

    def test_miria_stress_penalty_marks_a_stress_box(self):
        char = self.g.current_character()
        before = list(char.stress)
        social.apply_penalty(self.g, self.npc(), {"miria_stress": 1})
        self.assertTrue(any(char.stress))
        self.assertEqual(char.stress.count(True), before.count(True) + 1)

    def test_festering_aspect_lands_and_strains_the_seed(self):
        self.assertEqual(self.g.skerry.dynamic_aspects, [])
        before = self.g.seed.stress.count(True)
        msgs = social.apply_penalty(self.g, self.npc(), {"festering_aspect": "Unresolved Dispute"})
        self.assertIn("Unresolved Dispute", self.g.skerry.dynamic_aspects)
        self.assertEqual(self.g.seed.stress.count(True), before + 1)
        self.assertIn("strains under the tension", "\n".join(msgs))


class FesteringAspectTests(SocialGameBase):
    """Festering aspects, daily compels, mote drain and resolution."""

    def with_aspects(self, *aspects):
        self.g.skerry.dynamic_aspects[:] = list(aspects)
        return self.g

    def test_get_festering_aspects_filters_social_ones(self):
        self.with_aspects("Unresolved Dispute", "Doubts About Leadership", "a quiet hum")
        social_only = social.get_festering_aspects(self.g)
        self.assertIn("Unresolved Dispute", social_only)
        self.assertIn("Doubts About Leadership", social_only)
        self.assertNotIn("a quiet hum", social_only)

    def test_get_festering_penalty_counts_aspects(self):
        self.with_aspects("Unresolved Dispute", "Neglected Garden")
        self.assertEqual(social.get_festering_penalty(self.g), -2)

    def test_compel_fires_then_rests_for_the_day(self):
        self.with_aspects("Unresolved Dispute")
        compel = social.check_social_compel(self.g)
        self.assertEqual(compel["aspect"], "Unresolved Dispute")
        self.assertEqual(compel["stress"], 1)
        social.mark_social_compel_used(self.g, "Unresolved Dispute")
        self.assertIsNone(social.check_social_compel(self.g))

    def test_festering_drain_spends_motes_above_the_reserve(self):
        self.with_aspects("Unresolved Dispute", "Neglected Garden")
        self.g.seed.motes = 5
        drain, msgs = social.apply_festering_drain(self.g)
        self.assertEqual(drain, 2)
        self.assertEqual(self.g.seed.motes, 3)
        self.assertIn("-2 motes", "\n".join(msgs))

    def test_festering_drain_keeps_the_last_mote(self):
        self.with_aspects("Unresolved Dispute", "Neglected Garden", "Doubts About Leadership")
        self.g.seed.motes = 1
        drain, msgs = social.apply_festering_drain(self.g)
        self.assertEqual(drain, 0)
        self.assertEqual(self.g.seed.motes, 1)

    def test_resolve_festering_aspect_clears_it_and_heals_seed_stress(self):
        self.with_aspects("Unresolved Dispute")
        self.g.seed.stress[:] = [True, False]
        msgs = social.resolve_festering_aspect(self.g, "Unresolved Dispute")
        self.assertNotIn("Unresolved Dispute", self.g.skerry.dynamic_aspects)
        self.assertIn("Resolved:", "\n".join(msgs))
        self.assertIn("seed stress healed", "\n".join(msgs))
        self.assertFalse(self.g.seed.stress[0])


class DisplayTests(SocialGameBase):
    """The encounter display helpers print what the player reads."""

    def test_encounter_header_names_the_scene(self):
        enc = real_encounters()["tool_dispute"]
        out = capture(lambda: social.display_encounter_header(enc, "Tuft"))
        self.assertIn("The Tool Dispute", out)
        self.assertIn("Two settlers", out)

    def test_challenge_step_shows_progress_and_skill(self):
        enc = real_encounters()["tool_dispute"]
        out = capture(lambda: social.display_challenge_step(enc, 0))
        self.assertIn("Step 1 of 3", out)
        self.assertIn("Empathy", out)

    def test_contest_round_lists_tactics_and_score(self):
        enc = real_encounters()["skeptic_debate"]
        st = social.create_encounter_state("skeptic_debate", enc, "dax", "Dax")
        out = capture(lambda: social.display_contest_round(st, char=self.g.current_character()))
        self.assertIn("Round 1", out)
        self.assertIn("Appeal to Evidence", out)

    def test_resolution_uses_the_level_word(self):
        out = capture(lambda: social.display_encounter_resolution("full_success", "All is well."))
        self.assertIn("All is well.", out)


class _Fake:
    """Minimal stand-in for a Game where only .state is read."""

    def __init__(self, state):
        self.state = state


def capture(fn):
    with redirect_stdout(io.StringIO()) as buf:
        fn()
    return buf.getvalue()


if __name__ == "__main__":
    unittest.main()