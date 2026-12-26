"""
Menu guard rail: keeps the menu cursor off locked difficulties, characters and shot types. Pure, no memory access.
The game's own disabled-choice list makes up/down skip locked choices (disabled); the cursor snap (correct) covers
the moment before the list is written, since the game clears it on every screen change.
"""
from ..data import CHARACTER_TO_ITEM, CHARACTERS_LIST, SHOT_TYPE_LIST, lowest_unlocked
from ..game.addresses import MENU_CHARACTER, MENU_DIFFICULTY, MENU_SHOT, MENU_TITLE_EXTRA, MENU_TITLE_RUNS


def unlocked_shots(item_names):
	return {shot for shot in SHOT_TYPE_LIST if CHARACTER_TO_ITEM[shot][0] in item_names}


def unlocked_difficulties(lower, slot_data):
	return range(lowest_unlocked(lower, slot_data.get("exclude_lunatic")), 4)


def nearest(cursor, allowed):
	return min(allowed, key=lambda i: (abs(i - cursor), i), default=None)


def choices(state, difficulties, shots):
	"""-> (this screen's choices, the unlocked ones), or None to leave the screen alone: anything but a run's
	difficulty, character or shot select. Only the selects opened from Start, Extra Start and Practice Start count
	(the Option screen is also depth 1); Extra's own difficulty select has one choice and no lock.
	shots None (items not in yet): shot and character selects are left."""
	if state.in_game or state.menu_cursor is None or state.title_choice not in MENU_TITLE_RUNS:
		return None
	if state.menu == MENU_DIFFICULTY:
		return None if state.title_choice == MENU_TITLE_EXTRA else (range(4), [i for i in range(4) if i in difficulties])
	if shots is None:
		return None
	if state.menu == MENU_CHARACTER:
		return range(2), [i for i in range(2) if any(SHOT_TYPE_LIST.index(shot) // 3 == i for shot in shots)]
	if state.menu == MENU_SHOT and state.character is not None:
		character_shots = SHOT_TYPE_LIST[CHARACTERS_LIST.index(state.character) * 3:][:3]
		return range(3), [i for i, shot in enumerate(character_shots) if shot in shots]
	return None


def correct(state, difficulties, shots, listed=()):
	"""-> the cursor to write, or None to leave it. A cursor with nothing unlocked to move to is left too.
	listed: the game's disabled list; in Extra mode it holds the game's own locks (shots without an Extra clear),
	which the snap mustn't land on either. Elsewhere it only ever holds ours."""
	found = choices(state, difficulties, shots)
	if found is None or state.menu_cursor not in found[0]:
		return None
	allowed = [i for i in found[1] if state.title_choice != MENU_TITLE_EXTRA or i not in listed]
	return None if state.menu_cursor in allowed else nearest(state.menu_cursor, allowed)


def disabled(state, difficulties, shots, listed, menu_choices, wrap):
	"""-> the disabled list for the game to hold (the locked choices), or None to leave its list as it is.
	The game's skip loops forever when a move has nothing to land on: with every choice disabled, or with wrap off
	(the cursor clamps onto a disabled edge choice). So nothing is written without wrap, with nothing unlocked, or
	when the menu's choice count isn't this screen's (the screen changed since state was read). Not in Extra mode
	either: only there does the game add entries of its own, and ours could join them into all of them."""
	found = choices(state, difficulties, shots)
	if found is None or not found[1] or state.title_choice == MENU_TITLE_EXTRA or not wrap or menu_choices != len(found[0]):
		return None
	ours = [i for i in found[0] if i not in found[1]]
	return None if listed == ours else ours
