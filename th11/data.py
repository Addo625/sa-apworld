"""
Game facts the world and the client share: characters, shots, difficulties, stages and their checks.
"""

DISPLAY_NAME = "Touhou Chireiden ~ Subterranean Animism"
SHORT_NAME = "Touhou SA"
STARTING_ID = 110000

CHARACTERS_LIST = ["Reimu", "Marisa"]
SHOT_TYPE_LIST = ["Reimu A", "Reimu B", "Reimu C", "Marisa A", "Marisa B", "Marisa C"]
ALL_CHARACTERS_LIST = CHARACTERS_LIST + SHOT_TYPE_LIST
CHARACTER_TO_ITEM = {
	"Reimu": ["Reimu A - Yukari", "Reimu B - Suika", "Reimu C - Aya"],
	"Marisa": ["Marisa A - Alice", "Marisa B - Patchouli", "Marisa C - Nitori"],
}
CHARACTER_TO_ITEM.update({shot: [item] for shot, item in zip(SHOT_TYPE_LIST, CHARACTER_TO_ITEM["Reimu"] + CHARACTER_TO_ITEM["Marisa"])})
SHOT_TO_CHARACTER = {shot: shot.split()[0] for shot in SHOT_TYPE_LIST}
DIFFICULTY_LIST = ["Easy", "Normal", "Hard", "Lunatic"]


def lower_difficulty_needed(index, exclude_lunatic):
	"""Lower Difficulty items that unlock DIFFICULTY_LIST[index]; without Lunatic the game starts on Hard."""
	return max(0, 3 - index - (1 if exclude_lunatic else 0))


def lowest_unlocked(lower, exclude_lunatic):
	"""Easiest DIFFICULTY_LIST index that `lower` Lower Difficulty items open."""
	return next(i for i in range(4) if lower_difficulty_needed(i, exclude_lunatic) <= lower)


EXTRA_CHECKS = ["Sanae - Midboss", "Koishi Defeated"]
# Stage 4's cat Orin leaves on a timer, twice; her checks are STAGE4_APPEARANCES, appended
# after the captures in the ID table so these IDs don't shift.
STAGES_LIST = [
	["Kisume - Midboss", "Yamame Defeated"],
	["Parsee - Midboss", "Parsee Defeated"],
	["Yuugi - Midboss", "Yuugi Defeated"],
	["Satori Defeated"],
	["Cat Orin - Midboss", "Orin Defeated"],
	["Orin - Midboss", "Utsuho Defeated"],
	EXTRA_CHECKS,
]
STAGE4_APPEARANCES = ["Cat Orin - First Appearance", "Cat Orin - Second Appearance"]
# Capture slots per stage 1-6: the most spell cards the stage has on any difficulty (Extra: CAPTURE_IDS_EXTRA), a hard
# cap on captures_per_stage. Stage 1's third is Kisume's, Hard/Lunatic only (captures.capture_caps).
CAPTURE_CAPS = [3, 4, 4, 4, 5, 6]
# IDs are reserved up to these counts (Extra has 13 cards); only stages 1-6 are created.
CAPTURE_IDS_PER_STAGE = 6
CAPTURE_IDS_EXTRA = 13
ENDING_NORMAL_ITEM = "Ending - Utsuho"
ENDING_EXTRA_ITEM = "Ending - Koishi"
