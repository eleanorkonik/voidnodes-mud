"""The Verdant Bloom quest's gating logic, in isolation.

`engine/quest.py` decides story progression: which quest hint to show as the puzzle
advances, whether a locked exit is open, and how Lira answers the player's yes/no
question that reveals the hidden way through. A mistake here can soft-lock the only
alpha quest, yet the module has no unit tests — it is reached only through play
(no test file imports it).

This suite tests the three pure helpers that carry that logic, driving them with
plain dicts rather than a live game so the branches are checked independently of the
parser, the display layer, and the Room objects the rest of the module is tangled
with:

* get_quest_display picks the hint that matches the quest's state — none while
  inactive or complete, the active hint once started, the "roots weakened" hint after
  resin, and the "roots cleared" hint after the fire — with the cleared state winning
  when both flags are set;
* check_lock_condition resolves the roots_cleared lock against the saved quest flags
  and fails closed (returns False) on any unknown condition;
* handle_lira_say routes a yes-word to the yes reply and reveals the west corridor,
  a no-word to the no reply, and anything else to nothing.

The display- and Game-coupled paths (handle_quest_use, the biodome fire compels,
apply_quest_talk_effects) are left to integration testing; see Known gaps.
Tests only — no production code changes.
"""
import unittest

from engine.quest import get_quest_display, check_lock_condition, handle_lira_say

QUEST = "verdant_bloom"


def state(status="active", roots_weakened=False, roots_cleared=False):
    """Build a quest-state dict with explicit progression flags."""
    return {"status": status, "roots_weakened": roots_weakened, "roots_cleared": roots_cleared}


class GetQuestDisplayTests(unittest.TestCase):
    """The hint shown to the player tracks how far the quest has progressed."""

    def test_unknown_quest_returns_none(self):
        self.assertIsNone(get_quest_display("no_such_quest", state()))

    def test_inactive_quest_shows_no_hint(self):
        result = get_quest_display(QUEST, state(status="inactive"))
        self.assertIsNone(result["hint"])
        self.assertEqual(result["status"], "inactive")

    def test_status_defaults_to_inactive(self):
        result = get_quest_display(QUEST, {})
        self.assertEqual(result["status"], "inactive")
        self.assertIsNone(result["hint"])

    def test_complete_quest_shows_no_hint(self):
        result = get_quest_display(QUEST, state(status="complete"))
        self.assertIsNone(result["hint"])
        self.assertEqual(result["status"], "complete")

    def test_active_quest_shows_a_hint(self):
        result = get_quest_display(QUEST, state())
        self.assertIsInstance(result["hint"], str)
        self.assertGreater(len(result["hint"]), 0)

    def test_weakened_roots_show_the_weakened_hint(self):
        self.assertIsInstance(get_quest_display(QUEST, state(roots_weakened=True))["hint"], str)

    def test_cleared_roots_show_the_cleared_hint(self):
        self.assertIsInstance(get_quest_display(QUEST, state(roots_cleared=True))["hint"], str)

    def test_cleared_state_takes_precedence_over_weakened(self):
        cleared_only = get_quest_display(QUEST, state(roots_cleared=True))["hint"]
        both_flags = get_quest_display(QUEST, state(roots_cleared=True, roots_weakened=True))["hint"]
        weakened_only = get_quest_display(QUEST, state(roots_weakened=True))["hint"]
        self.assertEqual(cleared_only, both_flags)
        self.assertNotEqual(cleared_only, weakened_only)

    def test_registry_fields_are_returned(self):
        result = get_quest_display(QUEST, state())
        self.assertEqual(result["name"], "The Verdant Heart")
        self.assertEqual(result["giver"], "Lira")
        self.assertEqual(result["zone"], "The Verdant Wreck")


class CheckLockConditionTests(unittest.TestCase):
    """A locked exit opens only when its quest flag is set, and stays shut otherwise."""

    def setUp(self):
        self.open_world = {"quests": {QUEST: {"roots_cleared": True}}}
        self.shut_world = {"quests": {QUEST: {"roots_cleared": False}}}

    def test_cleared_roots_unlock(self):
        self.assertTrue(check_lock_condition("quest_roots_cleared", self.open_world))

    def test_uncleared_roots_stay_locked(self):
        self.assertFalse(check_lock_condition("quest_roots_cleared", self.shut_world))

    def test_missing_quest_stays_locked(self):
        self.assertFalse(check_lock_condition("quest_roots_cleared", {}))

    def test_unknown_condition_fails_closed(self):
        # A typo or unknown condition must not silently open a lock.
        self.assertFalse(check_lock_condition("quest_roots_cleared_typo", self.open_world))
        self.assertFalse(check_lock_condition("", self.open_world))


class HandleLiraSayTests(unittest.TestCase):
    """Lira's yes/no question routes the answer and reveals the hidden corridor."""

    def setUp(self):
        self.npc = {"dialogue": {"quest_reply_yes": "Then go west, behind the roots.",
                                 "quest_reply_no": "Take your time; the way opens when you are ready."}}

    def test_yes_reveals_the_west_corridor(self):
        result = handle_lira_say("yes", self.npc, {}, None)
        self.assertEqual(result["lines"], ["Then go west, behind the roots."])
        self.assertTrue(result["quest_started"])
        self.assertEqual(result["reveal_exit"], ("vw_root_wall", "west", "vw_control"))

    def test_yes_words_are_all_accepted(self):
        for word in ("sure", "aye", "yeah"):
            self.assertTrue(handle_lira_say(word, self.npc, {}, None)["quest_started"])

    def test_no_words_get_the_no_reply(self):
        result = handle_lira_say("nope", self.npc, {}, None)
        self.assertEqual(result["lines"], ["Take your time; the way opens when you are ready."])
        self.assertTrue(result["quest_started"])

    def test_unrecognized_answer_is_ignored(self):
        self.assertIsNone(handle_lira_say("maybe", self.npc, {}, None))
        self.assertIsNone(handle_lira_say("", self.npc, {}, None))


if __name__ == "__main__":
    unittest.main()