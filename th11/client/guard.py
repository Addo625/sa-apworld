"""
Menu guard rail: keeps the menu cursor off locked difficulties, characters and shot types. Pure, no memory access.
The game's own disabled-choice list makes up/down skip locked choices (disabled); the cursor snap (correct) covers
the moment before the list is written, since the game clears it on every screen change.
"""
from ..data import CHARACTER_TO_ITEM, CHARACTERS_LIST, SHOT_TYPE_LIST, lowest_unlocked
from ..game.addresses import (MENU_CHARACTER, MENU_DIFFICULTY, MENU_DISABLED_MAX, MENU_SHOT, MENU_TITLE_EXTRA,
	MENU_TITLE_RUNS)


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


def correct(state, difficulties, shots):
	"""-> the cursor to write, or None to leave it. A cursor with nothing unlocked to move to is left too."""
	found = choices(state, difficulties, shots)
	if found is None or state.menu_cursor not in found[0] or state.menu_cursor in found[1]:
		return None
	return nearest(state.menu_cursor, found[1])


def disabled(state, difficulties, shots):
	"""-> the locked choices for the game's disabled list, or None to write nothing (nothing unlocked: the snap is all)."""
	found = choices(state, difficulties, shots)
	if found is None or not found[1]:
		return None
	return [i for i in found[0] if i not in found[1]]


def merge(listed, ours, count, wrap, screen, memo):
	"""-> (the disabled list to write or None to leave it, the memo for the next poll).
	listed: the list the game holds now; screen: what identifies this screen; memo: the last call's (screen, the game's
	entries, the list we wanted), or None. The game's own entries (Extra-mode characters and shots) are kept: a list
	that isn't the one we wanted last poll on this screen is the game's, fresh from a screen change.
	The game's skip loops forever when a move has no choice to land on, so ours are added only if the menu wraps
	(a clamped cursor stops on a disabled edge too) and at least one of its count choices stays open."""
	game = memo[1] if memo and memo[0] == screen and listed == memo[2] else listed
	wanted = game + [i for i in ours if i not in game]
	if not wrap or all(i in wanted for i in range(count)) or len(wanted) > MENU_DISABLED_MAX:
		wanted = game
	return (None if wanted == listed else wanted), (screen, game, wanted)
