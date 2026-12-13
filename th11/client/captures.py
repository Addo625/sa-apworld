"""
Spell captures: the live save's per-card capture counts -> capture checks (21's slots). Pure, no memory access.
"""
from ..Options import Mode
from ..game.scoredat import CLEAR_SIZE
from ..data import CAPTURE_CAPS, SHOT_TO_CHARACTER, SHOT_TYPE_LIST
from ..game.addresses import SPELL_CARD_SIZE, SPELL_CLEAR_OFFSET


def count_address(table, shot, card):
	"""Address of `shot`'s capture count for `card`; table: the resolved ADDR_SPELL_CARDS (Reimu A's first record)."""
	return table + SHOT_TYPE_LIST.index(shot) * CLEAR_SIZE + card * SPELL_CARD_SIZE + SPELL_CLEAR_OFFSET


def spell_slot(card):
	"""Card ID -> the attack it is, whatever the difficulty (63). The save's records: 0-1 Kisume Hard/Lunatic, then each
	4 IDs one attack on Easy, Normal, Hard, Lunatic (2-161), then Extra's 13 cards (162-174)."""
	if card < 2:
		return 0
	if card < 162:
		return 1 + (card - 2) // 4
	return 41 + card - 162


def capture_caps(mode):
	"""Capture slots stages 1-6 can hold in `mode`: CAPTURE_CAPS, but normal_dynamic may force Normal, where Kisume's
	Hard/Lunatic card (stage 1's third) never shows up, so stage 1 keeps 2 there."""
	return [2, *CAPTURE_CAPS[1:]] if mode == Mode.option_normal_dynamic else CAPTURE_CAPS


def captures_per_stage(slot_data):
	"""Capture checks in each of stages 1-6: captures_per_stage within each stage's cap, none without spell_card_keys."""
	wanted = slot_data.get("captures_per_stage", 0) if slot_data.get("spell_card_keys") else 0
	return [min(wanted, cap) for cap in capture_caps(slot_data.get("mode", Mode.option_practice))]


def owner(shot, slot_data):
	"""Whose capture slots `shot` fills: "" when shared, the shot with shot_type, else its character."""
	if slot_data.get("capture_slots"):
		return ""
	return shot if slot_data.get("shot_type") else SHOT_TO_CHARACTER[shot]


def capture_location(shot, stage, captured_before, slot_data, sent_names):
	"""-> the capture location a newly captured card sends, or None.
	captured_before: whether the owner captured this spell before in this seed. Only a card new to the owner counts
	(21: the k-th *different* card); it fills the stage's lowest capture check not checked yet. Not "sent + 1": a
	collect or release marks capture checks found out of order, and the next spell then re-sent a checked one forever
	while a lower one (holding a Next Stage) was never sent (Windows playtest, 2026-10-22)."""
	if not slot_data.get("spell_card_keys") or stage not in range(1, 7) or captured_before:
		return None
	slots = captures_per_stage(slot_data)[stage - 1]
	prefix = f"[{owner(shot, slot_data)}] " if owner(shot, slot_data) else ""
	sent = set(sent_names)
	return next((name for k in range(1, slots + 1) if (name := f"{prefix}Stage {stage} - Capture {k}") not in sent), None)
