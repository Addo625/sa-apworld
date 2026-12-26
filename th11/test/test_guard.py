import unittest

from ..game.addresses import MENU_CHARACTER as CHARACTER_MENU, MENU_DIFFICULTY as DIFFICULTY_MENU, MENU_SHOT as SHOT_MENU
from ..client.guard import correct, disabled, remembered, unlocked_difficulties, unlocked_shots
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
		self.assertIsNone(locks(menu(DIFFICULTY_MENU, 0, title=OPTION), range(3, 4), set(), choices=5))
		self.assertIsNone(correct(menu(DIFFICULTY_MENU, 0, title=None), range(3, 4), set()))  # unreadable

	def test_extra_difficulty_untouched(self):
		"""Extra Start's difficulty select has one choice, Extra, at cursor 0: not Easy."""
		self.assertIsNone(correct(menu(DIFFICULTY_MENU, 0, title=EXTRA), range(3, 4), set()))
		self.assertIsNone(locks(menu(DIFFICULTY_MENU, 0, title=EXTRA), range(3, 4), set(), choices=1))
		self.assertEqual(correct(menu(SHOT_MENU, 0, title=EXTRA), range(4), {"Reimu B"}), 1)

	def test_practice_guarded(self):
		self.assertEqual(correct(menu(DIFFICULTY_MENU, 0, title=PRACTICE), range(2, 4), set()), 2)


def locks(state, difficulties, shots, listed=(), choices=None, wrap=1):
	"""disabled() on a fresh screen (the game's list empty) whose choice count matches, wrapping."""
	return disabled(state, difficulties, shots, list(listed), choices or {1: 4, 2: 2, 3: 3}.get(state.menu), wrap)


class TestDisabled(unittest.TestCase):
	def test_each_screen(self):
		self.assertEqual(locks(menu(DIFFICULTY_MENU, 3), range(2, 4), set()), [0, 1])
		self.assertEqual(locks(menu(DIFFICULTY_MENU, 3, title=PRACTICE), range(2, 4), set()), [0, 1])
		self.assertEqual(locks(menu(CHARACTER_MENU, 0), range(4), {"Reimu C"}), [1])
		self.assertEqual(locks(menu(SHOT_MENU, 0), range(4), {"Reimu A", "Reimu C", "Marisa B"}), [1])
		self.assertEqual(locks(menu(SHOT_MENU, 0, character=1), range(4), {"Reimu A", "Marisa B"}), [0, 2])

	def test_written_list_left_alone(self):
		self.assertIsNone(locks(menu(DIFFICULTY_MENU, 3), range(2, 4), set(), listed=[0, 1]))
		self.assertIsNone(locks(menu(DIFFICULTY_MENU, 3), range(4), set()))  # nothing locked, nothing listed

	def test_stale_entries_replaced(self):
		"""An item opened Hard: the list shrinks; anything else on it (a leftover) goes too."""
		self.assertEqual(locks(menu(DIFFICULTY_MENU, 3), range(1, 4), set(), listed=[0, 1]), [0])
		self.assertEqual(locks(menu(DIFFICULTY_MENU, 3), range(4), set(), listed=[2]), [])

	def test_nothing_unlocked_or_elsewhere(self):
		self.assertIsNone(locks(menu(SHOT_MENU, 0), range(4), {"Marisa A"}))  # no Reimu shot: the snap's case
		self.assertIsNone(locks(menu(SHOT_MENU, 0), range(4), None))
		self.assertIsNone(locks(menu(0, 0), range(3, 4), set()))  # title
		self.assertIsNone(locks(menu(DIFFICULTY_MENU, 0, title=OPTION), range(3, 4), set(), choices=5))
		self.assertIsNone(locks(decode_state(PRACTICE_S1), range(3, 4), set()))

	def test_never_in_extra_mode(self):
		"""Only Extra mode has the game's own entries; ours could join them into every choice, and the skip would hang."""
		self.assertIsNone(locks(menu(SHOT_MENU, 0, title=EXTRA), range(4), {"Reimu B"}))
		self.assertIsNone(locks(menu(CHARACTER_MENU, 0, title=EXTRA), range(4), {"Reimu B"}))

	def test_no_wrap_no_list(self):
		"""A clamped cursor stops on a disabled edge choice and loops forever too."""
		self.assertIsNone(locks(menu(DIFFICULTY_MENU, 3), range(2, 4), set(), wrap=0))

	def test_screen_changed_since_read(self):
		"""The state says difficulty select, but the menu has 2 choices: it's the character select now."""
		self.assertIsNone(locks(menu(DIFFICULTY_MENU, 3), range(2, 4), set(), choices=2))


class TestCorrectExtra(unittest.TestCase):
	def test_snap_avoids_the_games_own_locks(self):
		"""Extra shot select: A locked by items, B disabled by the game (no Extra clear): the snap goes to C."""
		state = menu(SHOT_MENU, 0, title=EXTRA)
		self.assertEqual(correct(state, range(4), {"Reimu B", "Reimu C"}, listed=[1]), 2)
		self.assertIsNone(correct(state, range(4), {"Reimu B"}, listed=[1]))  # nowhere to go: left
		self.assertEqual(correct(menu(SHOT_MENU, 0), range(4), {"Reimu B", "Reimu C"}, listed=[1]), 1)  # outside Extra: ours


class TestRemembered(unittest.TestCase):
	"""107 R1: each select opened on the game's remembered choice (Normal, Reimu, A) until the snap moved it."""
	def test_title_points_the_difficulty_at_an_unlocked_one(self):
		self.assertEqual(remembered(menu(0, 0), range(3, 4), None, 1, 0, 0), [("ADDR_LAST_DIFFICULTY", 3)])
		self.assertEqual(remembered(menu(0, 2), range(2, 4), None, 0, 0, 0), [("ADDR_LAST_DIFFICULTY", 2)])
		self.assertEqual(remembered(menu(0, 0), range(3, 4), None, 4, 0, 0), [("ADDR_LAST_DIFFICULTY", 3)])  # after Extra: read as Normal
		self.assertEqual(remembered(menu(0, 0), range(1, 4), None, 4, 0, 0), [])  # Normal is open
		self.assertEqual(remembered(menu(0, 0), range(3, 4), None, 3, 0, 0), [])

	def test_not_with_the_cursor_on_extra_start(self):
		"""Its confirm sets the value to 4 for Extra's own select; a write right after would break that select."""
		self.assertEqual(remembered(menu(0, EXTRA), range(3, 4), None, 1, 0, 0), [])

	def test_difficulty_only_on_the_title(self):
		self.assertEqual(remembered(menu(DIFFICULTY_MENU, 0), range(3, 4), None, 1, 0, 0), [])

	def test_character_on_title_and_difficulty_select(self):
		self.assertEqual(remembered(menu(DIFFICULTY_MENU, 3), range(4), {"Marisa B"}, 3, 0, 0), [("ADDR_LAST_CHARACTER", 1)])
		self.assertEqual(remembered(menu(0, 0), range(4), {"Marisa B"}, 3, 0, 0), [("ADDR_LAST_CHARACTER", 1)])
		self.assertEqual(remembered(menu(DIFFICULTY_MENU, 3), range(4), {"Reimu B"}, 3, 0, 0), [])
		self.assertEqual(remembered(menu(DIFFICULTY_MENU, 3, title=OPTION), range(4), {"Marisa B"}, 3, 0, 0), [])

	def test_shot_on_character_select_for_the_cursor(self):
		self.assertEqual(remembered(menu(CHARACTER_MENU, 0), range(4), {"Reimu B"}, 3, 0, 0), [("ADDR_LAST_SHOT", 1)])
		self.assertEqual(remembered(menu(CHARACTER_MENU, 1), range(4), {"Reimu A", "Marisa C"}, 3, 1, 0), [("ADDR_LAST_SHOT", 2)])
		self.assertEqual(remembered(menu(CHARACTER_MENU, 0), range(4), {"Reimu A"}, 3, 0, 0), [])

	def test_nothing_in_play_or_before_items(self):
		self.assertEqual(remembered(decode_state(PRACTICE_S1), range(3, 4), {"Marisa B"}, 1, 0, 0), [])
		self.assertEqual(remembered(menu(CHARACTER_MENU, 0), range(4), None, 3, 0, 0), [])
		self.assertEqual(remembered(menu(0, 0), range(3, 4), None, None, None, None), [])  # unreadable
