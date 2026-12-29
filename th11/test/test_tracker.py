import unittest

from ..Locations import location_table
from ..client.tracker import location_stage, report, setup

# Playtest1's gates: stages 3-4 lives 1-2, power 1-2, Hard; 5-6 up to 4/4, Normal.
SLOT = {"mode": 0, "stage_unlock": 0, "progressive_stage": 1, "stage_requirements": [
	[0, 0, 0, 0], [0, 0, 0, 0], [1, 1, 1, 0], [2, 2, 1, 0], [3, 3, 1, 0], [4, 4, 2, 0]]}
MARISA = [name for name in location_table if name.startswith("[Marisa] ") and "Capture" not in name]


def stage_line(lines, shot, stage):
	"""The stage line in the block whose title starts with `shot` (a character block: its name)."""
	start = next(i for i, line in enumerate(lines) if line.startswith(shot))
	return next(line for line in lines[start:] if line.strip().startswith(f"Stage {stage}:"))


class TestTracker(unittest.TestCase):
	def test_fresh_start_opens_stage_1_only(self):
		lines = report(["Marisa C - Nitori"], MARISA, SLOT)
		self.assertIn("OPEN", stage_line(lines, "Marisa", 1))
		self.assertIn("LOCKED, needs Next Stage 0/1", stage_line(lines, "Marisa", 2))

	def test_open_stage_with_unmet_gate_is_playable(self):
		lines = report(["Marisa C - Nitori", "Next Stage", "Next Stage", "+1 Life"], MARISA, SLOT)
		line = stage_line(lines, "Marisa", 3)
		self.assertIn("PLAYABLE", line)
		self.assertIn("+0.50 Power 0/1", line)
		self.assertIn("Hard: Lower Difficulty 0/1", line)
		self.assertNotIn("+1 Life", line)

	def test_met_gate_is_open(self):
		items = ["Marisa C - Nitori", "Next Stage", "Next Stage", "+1 Life", "+0.50 Power", "Lower Difficulty"]
		self.assertIn("Stage 3: OPEN", stage_line(report(items, MARISA, SLOT), "Marisa", 3))

	def test_checks_left_drop_when_checked(self):
		line = lambda missing: stage_line(report(["Marisa C - Nitori"], missing, SLOT), "Marisa", 1)
		self.assertIn("3 boss checks left", line(MARISA))
		self.assertIn("2 boss checks left", line([name for name in MARISA if name != "[Marisa] Kisume - Midboss"]))
		self.assertIn("all checked", line([]))

	def test_one_block_per_character_unless_shots_differ(self):
		"""Q1 (batch 61): without shot_type or by_shot_type, a character's shots share everything: one block."""
		items = ["Reimu A - Yukari", "Reimu C - Aya", "Marisa C - Nitori"]
		lines = report(items, MARISA, SLOT)
		self.assertIn("Reimu (A, C)", lines)
		self.assertIn("Marisa (C)", lines)
		self.assertFalse(any(line.startswith("Reimu A") for line in lines))
		per_shot = report(items, MARISA, {**SLOT, "stage_unlock": 2})
		self.assertIn("Reimu A (checks shared with Reimu)", per_shot)

	def test_capture_progress(self):
		"""69: captures read k/slots per stage, and each owner block says how many spells this seed captured."""
		slot = {**SLOT, "spell_card_keys": 1, "captures_per_stage": 2}
		missing = MARISA + ["[Marisa] Stage 1 - Capture 2", "[Marisa] Stage 2 - Capture 1", "[Marisa] Stage 2 - Capture 2"]
		lines = report(["Marisa C - Nitori"], missing, slot, {"Marisa:0", "Reimu:3"})
		self.assertIn("captures 1/2", stage_line(lines, "Marisa", 1))
		self.assertIn("captures 0/2", stage_line(lines, "Marisa", 2))
		self.assertIn("captures done", stage_line(lines, "Marisa", 3))
		self.assertTrue(any("Spells captured this seed: 1." in line for line in lines))
		self.assertNotIn("captures", stage_line(report(["Marisa C - Nitori"], MARISA, SLOT), "Marisa", 1))  # keys off

	def test_key_row_only_with_locks(self):
		"""75: one key row under the goal line, only when the YAML set a lock; it says what each lock opens at."""
		locks = {**SLOT, "spell_card_keys": 1, "key_lock_toll": 3, "key_lock_toll_stage": 5, "key_lock_final": 6}
		items = ["Marisa C - Nitori"] + ["Next Stage"] * 5
		lines = report(items + ["Spell Card Key"] * 4, MARISA, locks)
		self.assertEqual(lines[2], "Keys 4 held  ·  Stage 5 opens at 3 (open)  ·  Stage 6 opens at 6 (2 more)")
		self.assertIn("LOCKED, needs Spell Card Key 4/6", stage_line(lines, "Marisa", 6))  # Next Stage is there: keys only
		self.assertNotIn("Spell Card Key", stage_line(lines, "Marisa", 5))
		self.assertIn("Keys 7 held (all locks open)", report(items + ["Spell Card Key"] * 7, MARISA, locks))
		self.assertFalse(any("Keys" in line for line in report(items, MARISA, {**locks, "key_lock_toll": 0, "key_lock_final": 0})))
		goal = report(items, MARISA, {**locks, "key_lock_toll": 0, "key_lock_final_target": 1})
		self.assertEqual(goal[2], "Keys 0 held  ·  Goal needs 6 (6 more)")

	def test_goal_line(self):
		self.assertIn("not yet", report([], [], SLOT)[0])
		self.assertIn("DONE", report(["[Marisa] Ending - Utsuho"], [], SLOT)[0])

	def test_location_stage(self):
		self.assertEqual(location_stage("[Hard][Marisa C] Parsee Defeated"), ("Marisa C", 2, False))
		self.assertEqual(location_stage("[Reimu] Stage Extra Clear"), ("Reimu", 7, False))
		self.assertEqual(location_stage("Stage 3 - Capture 2"), (None, 3, True))
		self.assertEqual(location_stage("[Marisa] Cat Orin - Second Appearance"), ("Marisa", 4, False))


class TestSetup(unittest.TestCase):
	"""113: the client's connect line names the stage items that count."""

	def test_defaults(self):
		self.assertEqual(setup({}), "Seed: practice, stages: Next Stage, no Extra")

	def test_by_character_apart(self):
		self.assertEqual(setup({"stage_unlock": 1, "extra_stage": 2}), "Seed: practice, stages: [Reimu] Next Stage / "
			"[Marisa] Next Stage, Extra: [Reimu] Extra Stage / [Marisa] Extra Stage")

	def test_linear_extra(self):
		self.assertIn("Extra: one more Next Stage", setup({"extra_stage": 1}))
		self.assertIn("stages: Stage 2-6, Extra: Extra Stage", setup({"extra_stage": 1, "progressive_stage": 0}))
		self.assertEqual(setup({"mode": 2, "extra_stage": 1}), "Seed: normal_static, Extra: after Stage 6, no item")

	def test_by_shot_type(self):
		self.assertIn("[Marisa C] Next Stage", setup({"stage_unlock": 2}))
