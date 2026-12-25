import unittest

from ..game.addresses import MENU_CHARACTER as CHARACTER_MENU, MENU_DIFFICULTY as DIFFICULTY_MENU, MENU_SHOT as SHOT_MENU
from ..client.guard import correct, disabled, merge, unlocked_difficulties, unlocked_shots
from ..game.state import decode_state
from .test_state import PRACTICE_S1, S1


START, EXTRA, PRACTICE, OPTION = 0, 1, 2, 6  # title choices (106 R4)


def menu(menu, cursor, character=0, title=START):
	return decode_state({**S1, "ADDR_MENU": menu, "ADDR_MENU_CURSOR": cursor, "ADDR_CHARACTER": character,
		"ADDR_MENU_TITLE_CHOICE": title})


class TestGuard(unittest.TestCase):
	def test_unlocked(self):
		self.assertEqual(unlocked_shots(["Reimu B - Suika", "+1 Life", "Marisa C - Nitori"]), {"Reimu B", "Marisa C"})
		self.assertEqual(list(unlocked_difficulties(0, {})), [3])
		self.assertEqual(list(unlocked_difficulties(1, {"exclude_lunatic": True})), [1, 2, 3])

	def test_difficulty_menu_moves_off_locked(self):
		self.assertEqual(correct(menu(DIFFICULTY_MENU, 0), range(2, 4), set()), 2)
		self.assertEqual(correct(menu(DIFFICULTY_MENU, 1), range(3, 4), set()), 3)

	def test_difficulty_menu_leaves_unlocked(self):
		self.assertIsNone(correct(menu(DIFFICULTY_MENU, 3), range(2, 4), set()))
		self.assertIsNone(correct(menu(DIFFICULTY_MENU, 0), range(4), set()))

	def test_shot_menu_from_probe(self):
		self.assertEqual((CHARACTER_MENU, SHOT_MENU), (2, 3))  # probe 32 R6 M1
		self.assertEqual(correct(menu(3, 0), range(4), {"Reimu B"}), 1)

	def test_shot_menu_moves_to_nearest_unlocked(self):
		self.assertEqual(correct(menu(SHOT_MENU, 0), range(4), {"Reimu B", "Reimu C"}), 1)
		self.assertEqual(correct(menu(SHOT_MENU, 1), range(4), {"Reimu A", "Reimu C"}), 0)  # tie: first
		self.assertEqual(correct(menu(SHOT_MENU, 0, character=1), range(4), {"Reimu A", "Marisa C"}), 2)

	def test_shot_menu_leaves_unlocked_or_hopeless(self):
		self.assertIsNone(correct(menu(SHOT_MENU, 1), range(4), {"Reimu B"}))
		self.assertIsNone(correct(menu(SHOT_MENU, 1), range(4), {"Marisa A"}))  # no Reimu shot to move to

	def test_character_menu_moves_off_character_without_shots(self):
		self.assertEqual(correct(menu(CHARACTER_MENU, 0), range(4), {"Marisa B"}), 1)
		self.assertEqual(correct(menu(CHARACTER_MENU, 1), range(4), {"Reimu C"}), 0)
		self.assertIsNone(correct(menu(CHARACTER_MENU, 1), range(4), {"Reimu C", "Marisa A"}))

	def test_shot_and_character_menus_wait_for_items(self):
		self.assertIsNone(correct(menu(SHOT_MENU, 0), range(4), None))
		self.assertIsNone(correct(menu(CHARACTER_MENU, 0), range(4), None))

	def test_other_menus_and_play_untouched(self):
		self.assertIsNone(correct(menu(0, 0), range(3, 4), set()))  # title
		self.assertIsNone(correct(decode_state(PRACTICE_S1), range(3, 4), set()))

	def test_option_screen_untouched(self):
		"""48: the Option screen is depth 1 like the difficulty select; only the run starts are guarded (106 R4)."""
		self.assertIsNone(correct(menu(DIFFICULTY_MENU, 0, title=OPTION), range(3, 4), set()))
		self.assertIsNone(disabled(menu(DIFFICULTY_MENU, 0, title=OPTION), range(3, 4), set()))
		self.assertIsNone(correct(menu(DIFFICULTY_MENU, 0, title=None), range(3, 4), set()))  # unreadable

	def test_extra_difficulty_untouched(self):
		"""Extra Start's difficulty select has one choice, Extra, at cursor 0: not Easy."""
		self.assertIsNone(correct(menu(DIFFICULTY_MENU, 0, title=EXTRA), range(3, 4), set()))
		self.assertIsNone(disabled(menu(DIFFICULTY_MENU, 0, title=EXTRA), range(3, 4), set()))
		self.assertEqual(correct(menu(SHOT_MENU, 0, title=EXTRA), range(4), {"Reimu B"}), 1)

	def test_practice_guarded(self):
		self.assertEqual(correct(menu(DIFFICULTY_MENU, 0, title=PRACTICE), range(2, 4), set()), 2)


class TestDisabled(unittest.TestCase):
	def test_each_screen(self):
		self.assertEqual(disabled(menu(DIFFICULTY_MENU, 3), range(2, 4), set()), [0, 1])
		self.assertEqual(disabled(menu(DIFFICULTY_MENU, 3), range(4), set()), [])
		self.assertEqual(disabled(menu(CHARACTER_MENU, 0), range(4), {"Reimu C"}), [1])
		self.assertEqual(disabled(menu(SHOT_MENU, 0), range(4), {"Reimu A", "Reimu C", "Marisa B"}), [1])
		self.assertEqual(disabled(menu(SHOT_MENU, 0, character=1), range(4), {"Reimu A", "Marisa B"}), [0, 2])

	def test_nothing_unlocked_or_elsewhere(self):
		self.assertIsNone(disabled(menu(SHOT_MENU, 0), range(4), {"Marisa A"}))  # no Reimu shot: the snap's case
		self.assertIsNone(disabled(menu(SHOT_MENU, 0), range(4), None))
		self.assertIsNone(disabled(menu(0, 0), range(3, 4), set()))  # title
		self.assertIsNone(disabled(decode_state(PRACTICE_S1), range(3, 4), set()))


class TestMerge(unittest.TestCase):
	SCREEN = (SHOT_MENU, EXTRA, "Reimu")

	def test_fresh_screen_adds_ours(self):
		self.assertEqual(merge([], [0, 1], 4, 1, self.SCREEN, None), ([0, 1], (self.SCREEN, [], [0, 1])))

	def test_written_list_left_alone(self):
		memo = (self.SCREEN, [], [0, 1])
		self.assertEqual(merge([0, 1], [0, 1], 4, 1, self.SCREEN, memo), (None, memo))

	def test_games_entries_kept(self):
		wanted, memo = merge([2], [0], 3, 1, self.SCREEN, None)
		self.assertEqual(wanted, [2, 0])
		self.assertEqual(merge([2, 0], [], 3, 1, self.SCREEN, memo)[0], [2])  # an item opened A: the game's C stays

	def test_item_shrinks_ours(self):
		memo = (self.SCREEN, [], [0, 1])
		self.assertEqual(merge([0, 1], [0], 4, 1, self.SCREEN, memo)[0], [0])

	def test_screen_change_takes_the_fresh_list(self):
		memo = ((CHARACTER_MENU, EXTRA, "Reimu"), [], [1])
		self.assertEqual(merge([1], [0], 3, 1, self.SCREEN, memo)[0], [1, 0])  # [1] is the game's here

	def test_never_every_choice(self):
		"""The game's skip loops forever with nothing to land on: ours are dropped, the game's list stays."""
		self.assertEqual(merge([1, 2], [0], 3, 1, self.SCREEN, None), (None, (self.SCREEN, [1, 2], [1, 2])))
		memo = (self.SCREEN, [1], [1, 0])
		self.assertEqual(merge([1, 0], [0, 2], 3, 1, self.SCREEN, memo)[0], [1])  # was fine, now would be all

	def test_no_wrap_no_list(self):
		"""A clamped cursor stops on a disabled edge choice and loops forever too."""
		self.assertEqual(merge([], [0, 1], 4, 0, self.SCREEN, None)[0], None)
