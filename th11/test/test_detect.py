import unittest

from ..Locations import location_table
from ..client.detect import step
from ..game.state import decode_state
from .test_state import PRACTICE_S1, S0

BOSS = 0x3100000


def play(stage=1, boss=False, **values):
	return decode_state({**PRACTICE_S1, "ADDR_STAGE": stage, "ADDR_IS_BOSS_PRESENT": BOSS if boss else 0, **values})


def ids(*names):
	return [location_table[name] for name in names]


def run_stage(stage, runs, **values):
	"""Plays `runs` boss-field on/off pairs from the stage start; returns every location sent."""
	sent, count = [], 0
	states = [decode_state(S0), play(stage, **values)] + [play(stage, boss, **values) for _ in range(runs) for boss in (True, False)]
	for prev, state in zip(states, states[1:]):
		locations, count = step(prev, state, count)
		sent += locations
	return sent


class TestDetect(unittest.TestCase):
	def test_detect_midboss(self):
		self.assertEqual(run_stage(1, 1), ids("[Reimu] Kisume - Midboss"))

	def test_detect_ignores_demo(self):
		"""A title demo replays a run: its boss drops and clear send nothing."""
		self.assertEqual(run_stage(1, 2, ADDR_GAME_FLAGS=0x20), [])
		self.assertEqual(run_stage(1, 2, ADDR_GAME_FLAGS=0), ids("[Reimu] Kisume - Midboss", "[Reimu] Yamame Defeated", "[Reimu] Stage 1 Clear"))

	def test_detect_boss(self):
		self.assertEqual(step(play(boss=True), play(), 1), (ids("[Reimu] Yamame Defeated", "[Reimu] Stage 1 Clear"), 2))

	def test_detect_clear(self):
		"""The stage boss leaving (1.7 s before the tally, 06 bossrec) is the clear."""
		self.assertEqual(run_stage(1, 2)[-1:], ids("[Reimu] Stage 1 Clear"))
		self.assertEqual(run_stage(7, 2)[-1:], ids("[Reimu] Stage Extra Clear"))

	def test_detect_negative_menu_exit(self):
		quit_to_menu = decode_state({**S0, "ADDR_STAGE": 1, "ADDR_LIVES": 6})  # S9: enemy manager gone, menu up
		self.assertEqual(step(play(boss=True), quit_to_menu, 1), ([], 1))
		# The field drops on the same poll the menu pointer comes back.
		self.assertEqual(step(play(boss=True), play(boss=False, ADDR_MENU=0), 1), ([], 1))

	def test_detect_negative_game_over(self):
		self.assertEqual(step(play(boss=True), play(ADDR_LIVES=-1), 1), ([], 1))

	def test_detect_stage3_midboss_alone(self):
		"""73: Yuugi leaves after her midboss (one card): only the midboss check; the boss run (three cards) the rest."""
		midboss, runs = step(play(3, True), play(3), 0, cards=1)
		self.assertEqual(midboss, ids("[Reimu] Yuugi - Midboss"))
		self.assertEqual(step(play(3, True), play(3), runs, cards=3)[0],
			ids("[Reimu] Yuugi - Midboss", "[Reimu] Yuugi Defeated", "[Reimu] Stage 3 Clear"))
		self.assertEqual(step(play(3, True), play(3), 0)[0], ids("[Reimu] Yuugi - Midboss"))  # timed out, no card seen

	def test_detect_stage3_midboss_card_ends(self):
		"""89: Yuugi stays up; her first card ending sends only the midboss check and leaves the run count alone."""
		self.assertEqual(step(play(3, True), play(3, True), 0, cards=1, card_ended=True),
			(ids("[Reimu] Yuugi - Midboss"), 0))
		self.assertEqual(step(play(3, True), play(3, True), 0, cards=2, card_ended=True), ([], 0))  # a boss card
		self.assertEqual(step(play(3, True), play(3, True), 0, cards=1), ([], 0))  # the card still running
		self.assertEqual(step(play(1, True), play(1, True), 0, cards=1, card_ended=True), ([], 0))  # Stage 3 only

	def test_detect_stage3_midboss_card_end_on_a_quit(self):
		self.assertEqual(step(play(3, True), play(3, True, ADDR_MENU=0), 0, cards=1, card_ended=True)[0], [])
		self.assertEqual(step(play(3, True), play(3, True, ADDR_LIVES=-1), 0, cards=1, card_ended=True)[0], [])
		retry = step(play(3, True, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=500), play(3, True, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=0),
			0, cards=1, card_ended=True)
		self.assertEqual(retry[0], [])

	def test_detect_stage3_single_run(self):
		"""Yuugi stays from midboss into boss (22): one run, four cards, every check."""
		self.assertEqual(step(play(3, True), play(3), 0, cards=4)[0],
			ids("[Reimu] Yuugi - Midboss", "[Reimu] Yuugi Defeated", "[Reimu] Stage 3 Clear"))

	def test_detect_stage4_first_appearance(self):
		self.assertEqual(run_stage(4, 1), ids("[Reimu] Cat Orin - First Appearance"))

	def test_detect_stage4_second_appearance(self):
		self.assertEqual(step(play(4, boss=True), play(4), 1), (ids("[Reimu] Cat Orin - Second Appearance"), 2))

	def test_detect_stage4_satori_after_two_runs(self):
		self.assertEqual(run_stage(4, 3), ids(
			"[Reimu] Cat Orin - First Appearance", "[Reimu] Cat Orin - Second Appearance",
			"[Reimu] Satori Defeated", "[Reimu] Stage 4 Clear",
		))

	def test_detect_stage4_quit_mid_encounter_sends_nothing(self):
		quit_to_menu = decode_state({**S0, "ADDR_STAGE": 4, "ADDR_LIVES": 6})  # S9
		self.assertEqual(step(play(4, boss=True), quit_to_menu, 0), ([], 0))
		self.assertEqual(step(play(4, boss=True), play(4, ADDR_MENU=0), 1), ([], 1))

	def test_detect_full_stage(self):
		self.assertEqual(run_stage(6, 2), ids("[Reimu] Orin - Midboss", "[Reimu] Utsuho Defeated", "[Reimu] Stage 6 Clear"))

	def test_detect_extra_runs_send_nothing(self):
		self.assertEqual(run_stage(1, 3), run_stage(1, 2))

	def test_detect_restart_resets_runs(self):
		"""Back to the menu and into the stage again: the next run is the midboss again."""
		self.assertEqual(step(decode_state(S0), play(), 1), ([], 0))
		self.assertEqual(step(play(stage=1), play(stage=2), 1), ([], 0))

	def test_detect_marisa(self):
		self.assertEqual(run_stage(2, 1, ADDR_CHARACTER=1), ids("[Marisa] Parsee - Midboss"))


SHOT = {"shot_type": True}
DIFFICULTY = {"difficulty_check": True}
MULTIPLE = {"difficulty_check": True, "check_multiple_difficulty": True}


def boss_kill(slot_data, lower=0, **values):
	"""Stage 1 boss leaves (the second run): Normal, Reimu A unless overridden."""
	return step(play(boss=True, **values), play(**values), 1, slot_data, lower)[0]


class TestDetectGranularity(unittest.TestCase):
	def test_detect_shot_type(self):
		self.assertEqual(boss_kill(SHOT, ADDR_CHARACTER=1, ADDR_SHOT_TYPE=2), ids("[Marisa C] Yamame Defeated", "[Marisa C] Stage 1 Clear"))

	def test_detect_difficulty(self):
		self.assertEqual(boss_kill(DIFFICULTY), ids("[Normal][Reimu] Yamame Defeated", "[Reimu] Stage 1 Clear"))

	def test_detect_shot_type_and_difficulty(self):
		self.assertEqual(boss_kill({**SHOT, **DIFFICULTY}, ADDR_DIFFICULTY=3, ADDR_SHOT_TYPE=1), ids(
			"[Lunatic][Reimu B] Yamame Defeated", "[Reimu B] Stage 1 Clear",
		))

	def test_detect_difficulty_without_multiple_sends_one(self):
		self.assertEqual(boss_kill(DIFFICULTY, lower=3, ADDR_DIFFICULTY=2), ids("[Hard][Reimu] Yamame Defeated", "[Reimu] Stage 1 Clear"))

	def test_detect_multiple_difficulty_sends_unlocked_lower(self):
		# Hard with 2 Lower Difficulty: Normal is unlocked, Easy isn't.
		self.assertEqual(boss_kill(MULTIPLE, lower=2, ADDR_DIFFICULTY=2), ids(
			"[Normal][Reimu] Yamame Defeated", "[Hard][Reimu] Yamame Defeated", "[Reimu] Stage 1 Clear",
		))
		self.assertEqual(boss_kill(MULTIPLE, lower=3, ADDR_DIFFICULTY=3)[:4], ids(
			"[Easy][Reimu] Yamame Defeated", "[Normal][Reimu] Yamame Defeated",
			"[Hard][Reimu] Yamame Defeated", "[Lunatic][Reimu] Yamame Defeated",
		))

	def test_detect_multiple_difficulty_exclude_lunatic(self):
		# Without Lunatic the game starts on Hard: 1 Lower Difficulty opens Normal.
		self.assertEqual(boss_kill({**MULTIPLE, "exclude_lunatic": True}, lower=1, ADDR_DIFFICULTY=2)[:2], ids(
			"[Normal][Reimu] Yamame Defeated", "[Hard][Reimu] Yamame Defeated",
		))

	def test_detect_unreadable_difficulty_still_clears(self):
		self.assertEqual(boss_kill(DIFFICULTY, ADDR_DIFFICULTY=None), ids("[Reimu] Stage 1 Clear"))

	def test_detect_extra_has_no_difficulty_checks(self):
		self.assertEqual(
			step(play(7, boss=True, ADDR_DIFFICULTY=4), play(7, ADDR_DIFFICULTY=4), 1, DIFFICULTY)[0],
			ids("[Reimu] Koishi Defeated", "[Reimu] Stage Extra Clear"),
		)

	def test_detect_ignores_locked_shot(self):
		"""Practice S3 is Reimu A on Normal: without Reimu A's item the run counts but sends nothing."""
		self.assertEqual(step(play(boss=True), play(), 0, shots={"Reimu B"}, lower=3), ([], 1))
		self.assertEqual(step(play(boss=True), play(), 0, shots={"Reimu A"}, lower=3)[0], ids("[Reimu] Kisume - Midboss"))

	def test_detect_ignores_locked_difficulty(self):
		self.assertEqual(step(play(boss=True), play(), 0, shots={"Reimu A"}, lower=1), ([], 1))  # Normal needs 2
		self.assertEqual(step(play(boss=True), play(), 0, shots={"Reimu A"}, lower=2)[0], ids("[Reimu] Kisume - Midboss"))
		extra = step(play(7, boss=True, ADDR_DIFFICULTY=4), play(7, ADDR_DIFFICULTY=4), 1, shots={"Reimu A"})[0]
		self.assertEqual(extra, ids("[Reimu] Koishi Defeated", "[Reimu] Stage Extra Clear"))  # Extra has no difficulty lock


class TestRetry(unittest.TestCase):
	"""62 (batch 61): a retry never leaves play, and its boss drop isn't a kill."""
	def test_retry_at_game_over_sends_nothing(self):
		over = play(1, True, ADDR_LIVES=-1, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=20000)
		retry = play(1, False, ADDR_LIVES=2, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=0)
		self.assertEqual(step(over, retry, 1), ([], 0))

	def test_pause_retry_during_boss_sends_nothing_and_restarts_the_count(self):
		fight = play(1, True, ADDR_LIVES=2, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=20000)
		retry = play(1, False, ADDR_LIVES=2, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=0)
		self.assertEqual(step(fight, retry, 1), ([], 0))
		midboss_up = play(1, True, ADDR_LIVES=2, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=100)
		midboss_gone = play(1, False, ADDR_LIVES=2, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=200)
		self.assertEqual(step(midboss_up, midboss_gone, 0), (ids("[Reimu] Kisume - Midboss"), 1))  # run 0 again

	def test_normal_continue_keeps_counting(self):
		"""A continue resets lives with the boss still up; beating it afterwards still counts."""
		over = play(1, True, ADDR_LIVES=-1, ADDR_GAME_FLAGS=0, ADDR_SCORE=20000)
		continued = play(1, True, ADDR_LIVES=2, ADDR_GAME_FLAGS=0, ADDR_SCORE=1)
		self.assertEqual(step(over, continued, 1), ([], 1))
		beaten = play(1, False, ADDR_LIVES=2, ADDR_GAME_FLAGS=0, ADDR_SCORE=50)
		self.assertEqual(step(continued, beaten, 1), (ids("[Reimu] Yamame Defeated", "[Reimu] Stage 1 Clear"), 2))


class TestStageGate(unittest.TestCase):
	"""52/45: a run on a stage the received items don't open sends nothing (playing ahead can't skip a gate)."""
	SHOTS = {"Reimu A"}

	def test_practice_stage_beyond_next_stage_is_locked(self):
		from ..client.detect import locked
		received, slot = ["Reimu A - Yukari", "Next Stage"], {"mode": 0, "stage_unlock": 0, "progressive_stage": 1}
		self.assertIsNone(locked(play(2, ADDR_DIFFICULTY=3), self.SHOTS, 0, slot, received))
		self.assertEqual(locked(play(3, ADDR_DIFFICULTY=3), self.SHOTS, 0, slot, received), "Reimu A Stage 3")
		self.assertIsNone(locked(play(3, ADDR_DIFFICULTY=3), self.SHOTS, 0, slot, received + ["Next Stage"]))
		self.assertIsNone(locked(play(3, ADDR_DIFFICULTY=3), self.SHOTS, 0, slot))  # no received list: no stage check

	def test_practice_seed_start_runs_follow_stage_locks(self):
		"""88: a Start run (no Practice flag) in a Practice seed counts for open stages, as a Practice run would."""
		from ..client.detect import locked
		received, slot = ["Reimu A - Yukari", "Next Stage"], {"mode": 0, "stage_unlock": 0, "progressive_stage": 1}
		self.assertIsNone(locked(play(2, ADDR_DIFFICULTY=3, ADDR_GAME_FLAGS=0), self.SHOTS, 0, slot, received))
		self.assertEqual(locked(play(3, ADDR_DIFFICULTY=3, ADDR_GAME_FLAGS=0), self.SHOTS, 0, slot, received), "Reimu A Stage 3")

	def test_normal_mode_stages_are_always_open(self):
		from ..client.detect import locked
		self.assertIsNone(locked(play(6, ADDR_DIFFICULTY=3), self.SHOTS, 0, {"mode": 2}, ["Reimu A - Yukari"]))

	def test_extra_needs_its_item(self):
		from ..client.detect import locked
		slot = {"mode": 0, "stage_unlock": 0, "progressive_stage": 1, "extra_stage": 2}  # apart
		received = ["Reimu A - Yukari"] + ["Next Stage"] * 5
		self.assertEqual(locked(play(7, ADDR_DIFFICULTY=4), self.SHOTS, 0, slot, received), "Reimu A Stage Extra")
		self.assertIsNone(locked(play(7, ADDR_DIFFICULTY=4), self.SHOTS, 0, slot, received + ["Extra Stage"]))


class TestContinueVoids(unittest.TestCase):
	"""87: a continue in a Practice seed's Start run voids the rest of that stage's checks."""
	PRACTICE_SEED = {"mode": 0}

	def boss_drop(self, stage_continues, slot_data=None, **values):
		values = {"ADDR_GAME_FLAGS": 0, "ADDR_CONTINUES": 1, **values}
		return step(play(2, True, **values), play(2, **values), 1, slot_data or self.PRACTICE_SEED,
			stage_continues=stage_continues)

	def test_continue_in_stage_voids(self):
		self.assertEqual(self.boss_drop(0), ([], 2))

	def test_no_continue_counts(self):
		self.assertEqual(self.boss_drop(1)[0], ids("[Reimu] Parsee Defeated", "[Reimu] Stage 2 Clear"))

	def test_practice_run_and_normal_seed_ignore_continues(self):
		self.assertNotEqual(self.boss_drop(0, ADDR_GAME_FLAGS=0x10)[0], [])
		self.assertNotEqual(self.boss_drop(0, {"mode": 2})[0], [])

	def test_unreadable_continues_void_nothing(self):
		self.assertNotEqual(self.boss_drop(None)[0], [])
		self.assertNotEqual(self.boss_drop(0, ADDR_CONTINUES=None)[0], [])
