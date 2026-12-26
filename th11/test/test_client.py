import importlib
import json
import re
import sys
import unittest
from pathlib import Path

from .. import data
from ..game import addresses
from ..dev.commands import DEV_COMMANDS
from ..game.patching import PatchMismatch, safe_patch

BASE = 0x400000
CAPTURE_ENTRIES = ["ADDR_SPELL_CARDS"]
THCRAP =Path(__file__).resolve().parents[2] / ".games/sa/thcrap/repos/nmlgc/base_tsa"
GAME = Path(__file__).resolve().parents[2] / ".games/sa/th11.exe"


class FakeMemory:
	"""Sparse byte memory; reading an unset byte raises like pymem does."""
	base_address = BASE

	def __init__(self):
		self.bytes = {}
		self.writes = []

	def set(self, address, data: bytes):
		for i, byte in enumerate(data):
			self.bytes[address + i] = byte

	def read_bytes(self, address, size):
		return bytes(self.bytes[address + i] for i in range(size))

	def write_bytes(self, address, data):
		self.writes.append((address, data))
		self.set(address, data)


class TestAddressTable(unittest.TestCase):
	def test_address_table_covers_every_address(self):
		self.assertIn("ADDR_LIVES", addresses.ADDRESS_TABLE)
		self.assertEqual(set(addresses.ADDRESS_TABLE), {name for name in vars(addresses) if name.startswith("ADDR_")})

	def test_capture_entries_present(self):
		for name in CAPTURE_ENTRIES:
			self.assertIn(name, addresses.ADDRESS_TABLE)


class TestSelftest(unittest.TestCase):
	"""/selftest and the attach line: which th11.exe this is, and whether each patch site holds what the client expects."""
	def test_build_names(self):
		from ..game.patching import build_name
		self.assertEqual(build_name("2978B17F6184D100D249D4311348DD30C5C32EC75C014B667A525B797D3D8813"), "v1.00a (original)")
		self.assertIn("Steam", build_name("47cbcfdba984e32ba2887bc0a8c35e21aa8a039c1d87675da8493544d86e2a42"))
		self.assertIsNone(build_name("00" * 32))

	def test_sites_original_patched_or_changed(self):
		from ..game.patching import selftest
		memory = FakeMemory()
		for name, original in addresses.EXPECTED_BYTES.items():
			memory.set(BASE + getattr(addresses, name), original)
		self.assertTrue(all("OK (original game code)" in line for line in selftest(memory)))
		memory.set(BASE + addresses.ADDR_PRACTICE_STARTING_LIVES, addresses.PRACTICE_STARTING_LIVES_CODE(3))
		memory.set(BASE + addresses.ADDR_SOUND_HACK_1, b"\x90" * 5)  # someone else's patch
		lines = {line.split(" ")[0]: line for line in selftest(memory)}
		self.assertIn("already patched by this client", lines["ADDR_PRACTICE_STARTING_LIVES"])
		self.assertIn("CHANGED by something else", lines["ADDR_SOUND_HACK_1"])
		self.assertIn("found 90 90 90 90 90", lines["ADDR_SOUND_HACK_1"])


class TestPatchSites(unittest.TestCase):
	def test_patch_sites_refuse_on_mismatch(self):
		memory = FakeMemory()
		memory.set(0x1000, b"\x6a\x02")
		with self.assertRaises(PatchMismatch):
			safe_patch(memory, 0x1000, b"\x6a\x03", b"\x6a\x09")
		self.assertEqual(memory.writes, [])
		self.assertEqual(memory.read_bytes(0x1000, 2), b"\x6a\x02")

	def test_patch_sites_write_on_match(self):
		memory = FakeMemory()
		memory.set(0x1000, b"\x6a\x02")
		safe_patch(memory, 0x1000, b"\x6a\x02", b"\x6a\x09")
		self.assertEqual(memory.writes, [(0x1000, b"\x6a\x09")])

	@unittest.skipUnless(GAME.exists(), ".games/ is gitignored")
	def test_sound_cave_sites_bytes(self):
		"""th11.exe v1.00a: vanilla bytes at both sites, and each rel32 in the hook and cave lands on the function
		the notes name (40). .text maps RVA 0x1000 to file offset 0x400 and holds 0x8A000 bytes, slack included."""
		exe = GAME.read_bytes()

		def code(rva, size):
			return exe[rva - 0x1000 + 0x400:rva - 0x1000 + 0x400 + size]

		def target(rva, code_bytes, at):  # the E8/E9 at code_bytes[at], placed at rva
			return rva + at + 5 + int.from_bytes(code_bytes[at + 1:at + 5], "little", signed=True)

		hook, cave, cave_code = addresses.ADDR_SOUND_HACK_1, addresses.ADDR_SOUND_HACK_2, addresses.SOUND_CAVE
		self.assertLessEqual(cave + len(cave_code), 0x1000 + 0x8A000)
		for name in ("ADDR_SOUND_HACK_1", "ADDR_SOUND_HACK_2"):
			expected = addresses.EXPECTED_BYTES[name]
			self.assertEqual(code(getattr(addresses, name), len(expected)), expected)
		self.assertEqual(target(hook, addresses.EXPECTED_BYTES["ADDR_SOUND_HACK_1"], 0), 0x4A340)  # sound queue update
		self.assertEqual(target(hook, addresses.SOUND_HOOK, 0), cave)
		self.assertEqual(code(0x4A340, 3), bytes.fromhex("83 ec 08"))  # sub esp, 8: its entry
		self.assertEqual(target(cave, cave_code, 0x15), 0x4A1E0)  # play sound esi
		self.assertEqual(code(0x4A1E0, 9), bytes.fromhex("57 0f bf 3c f5 f6 34 4a 00"))  # push edi; movsx edi, [0x4A34F6 + esi*8]
		self.assertEqual(target(cave, cave_code, 0x23), 0x2098A)  # extend's HUD tail
		self.assertEqual(code(0x2098A, 0x1A), bytes.fromhex("a1 1c 57 4a 00 8b 15 18 57 4a 00 57 8b 3d 84 8d 4a 00 50 e8 be 96 ff ff 5f c3"))  # ... call 0x41A060 (HUD lives/pieces, ret 4); pop edi; ret
		self.assertEqual(target(cave, cave_code, 0x29), 0x4A340)
		self.assertEqual(cave_code[0x28], 0x61)  # popad, where both jz land
		self.assertEqual(cave + 0x0B + cave_code[0x0A], cave + 0x28)
		self.assertEqual(cave + 0x23 + cave_code[0x22], cave + 0x28)
		sound_id = (BASE + addresses.ADDR_CUSTOM_SOUND_ID).to_bytes(4, "little")
		self.assertEqual((cave_code[3:7], cave_code[0x0D:0x11]), (sound_id, sound_id))

	@unittest.skipUnless(GAME.exists(), ".games/ is gitignored")
	def test_sound_hook_replaces_exactly_one_call(self):
		"""42: the hook's 5 bytes are one whole instruction, call 0x44A340, so the cave's tail jmp replays it exactly:
		the 10-byte mov before it ends at the hook and the next call starts right after it."""
		exe = GAME.read_bytes()
		code = lambda rva, size: exe[rva - 0x1000 + 0x400:][:size]
		hook, cave = addresses.ADDR_SOUND_HACK_1, addresses.SOUND_CAVE
		self.assertEqual(code(hook - 10, 2), bytes.fromhex("c7 05"))  # mov dword [0x4C37D8], 3
		self.assertEqual(code(hook, 5), b"\xe8" + (0x4A340 - hook - 5).to_bytes(4, "little"))
		self.assertEqual(code(hook + 5, 1), b"\xe8")  # call 0x42B8E0
		tail = addresses.ADDR_SOUND_HACK_2 + len(cave) - 5
		self.assertEqual(cave[-5:], b"\xe9" + (0x4A340 - tail - 5).to_bytes(4, "little", signed=True))

	@unittest.skipUnless(GAME.exists(), ".games/ is gitignored")
	def test_no_jump_into_hooked_bytes(self):
		"""42: no rel8/rel32 jump or call in .text, and no absolute pointer anywhere in the file, lands inside the hooked
		call. A byte scan, not a disassembly, so it over-reports; it found nothing."""
		exe = GAME.read_bytes()
		inside = range(BASE + addresses.ADDR_SOUND_HACK_1 + 1, BASE + addresses.ADDR_SOUND_HACK_1 + 5)
		start, end = 0x400, 0x400 + 0x8A000
		va = lambda offset: BASE + offset - 0x400 + 0x1000
		hits = []
		for i in range(start, end - 6):
			op, targets = exe[i], []
			if op in (0xE8, 0xE9):
				targets.append(va(i) + 5 + int.from_bytes(exe[i + 1:i + 5], "little", signed=True))
			if op == 0xEB or 0x70 <= op <= 0x7F or 0xE0 <= op <= 0xE3:
				targets.append(va(i) + 2 + int.from_bytes(exe[i + 1:i + 2], "little", signed=True))
			if op == 0x0F and 0x80 <= exe[i + 1] <= 0x8F:
				targets.append(va(i) + 6 + int.from_bytes(exe[i + 2:i + 6], "little", signed=True))
			hits += [hex(va(i)) for target in targets if target in inside]
		hits += [f"pointer at file offset {exe.find(p.to_bytes(4, 'little')):#x}" for p in inside if p.to_bytes(4, "little") in exe]
		self.assertEqual(hits, [])

	@unittest.skipUnless(GAME.exists(), ".games/ is gitignored")
	def test_extra_unlock_is_what_the_menus_read(self):
		"""33: the any-shot Extra check and the shot select's Extra row test bit 0x10 at [0x4A8EBC] + 0x2DDF0 (+ char * 3)."""
		exe = GAME.read_bytes()
		code = lambda rva, size: exe[rva - 0x1000 + 0x400:][:size]
		save, offset = addresses.ADDR_EXTRA_UNLOCK
		pointer, field = (BASE + save).to_bytes(4, "little"), offset.to_bytes(4, "little")
		bit = bytes([addresses.EXTRA_UNLOCK_BIT])
		# mov eax, [save]; mov cl, 0x10; test [eax + field], cl
		self.assertEqual(code(0x39350, 13), b"\xa1" + pointer + b"\xb1" + bit + b"\x84\x88" + field)
		# mov eax, [character]; mov edx, [save]; lea ecx, [edx + eax * 2]; add ecx, eax; test byte [ecx + field], 0x10
		self.assertEqual(code(0x3D0DF, 23), bytes.fromhex("a1 10 57 4a 00 8b 15") + pointer + bytes.fromhex("8d 0c 42 03 c8 f6 81") + field + bit)

	def test_patch_sites_have_expected_bytes(self):
		for name, expected in addresses.EXPECTED_BYTES.items():
			self.assertIn(name, addresses.ADDRESS_TABLE)
			if getattr(addresses, name) is not None:
				self.assertTrue(expected, f"{name} has an address but no EXPECTED_BYTES")

	@unittest.skipUnless(THCRAP.exists(), ".games/ is gitignored")
	def test_patch_sites_dont_overlap_thcrap(self):
		ranges = thcrap_ranges()
		self.assertGreater(len(ranges), 20)  # the parse found the binhacks and breakpoints
		for name, expected in addresses.EXPECTED_BYTES.items():
			offset = getattr(addresses, name)
			if offset is None:
				continue
			start, end = BASE + offset, BASE + offset + len(expected)
			for hack, hack_start, hack_end in ranges:
				self.assertFalse(start < hack_end and hack_start < end, f"{name} overlaps thcrap {hack}")


def thcrap_address(text):
	return BASE + int(text[2:], 16) if text.startswith("Rx") else int(text, 16)


# [symbol] and <option> references assemble to 4 bytes.
# ponytail: other thcrap code syntax (expressions) is counted as hex, extend if a v1.00a hack uses it.
REFERENCE = re.compile(r"\[[^\]]*\]|<[^>]*>")


def code_length(code):
	return len(REFERENCE.sub("", code).replace(" ", "")) // 2 + 4 * len(REFERENCE.findall(code))


def thcrap_ranges():
	"""(name, start, end) for every v1.00a binhack and breakpoint, merging th11.js into the version file."""
	base, version = (json.loads((THCRAP / f).read_text()) for f in ("th11.js", "th11.v1.00a.js"))
	ranges = []
	for kind in ("binhacks", "breakpoints"):
		for name, hack in version[kind].items():
			hack = {**base.get(kind, {}).get(name, {}), **hack}
			addresses = hack["addr"] if isinstance(hack["addr"], list) else [hack["addr"]]
			if "code" in hack:
				length = max(code_length(hack["code"]), code_length(hack.get("expected", "")))
			else:
				length = int(hack.get("cavesize", 1))
			ranges += [(name, thcrap_address(a), thcrap_address(a) + length) for a in addresses]
	return ranges


def game_memory(lives=2, boss=0, **fields):
	"""FakeMemory holding a Practice Stage 1 run (probe 06 S3) with the given lives, boss field and other entries."""
	from .test_state import PRACTICE_S1
	memory, manager = FakeMemory(), 0x3000000
	for name, value in {**PRACTICE_S1, "ADDR_ENEMY_MANAGER": manager, "ADDR_LIVES": lives, **fields}.items():
		entry = getattr(addresses, name)
		if isinstance(entry, int) and value is not None:
			memory.set(BASE + entry, value.to_bytes(4, "little", signed=True))
	memory.set(manager + addresses.ADDR_IS_BOSS_PRESENT[1], boss.to_bytes(4, "little"))
	for site in ("ADDR_SOUND_HACK_1", "ADDR_SOUND_HACK_2"):  # vanilla code, so the sound cave installs
		memory.set(BASE + getattr(addresses, site), addresses.EXPECTED_BYTES[site])
	return memory


# Practice S3's Reimu A on Normal; checks need both unlocked (ticket 16).
UNLOCKED = ("Reimu A - Yukari", "Lower Difficulty", "Lower Difficulty")


MENU_CHOICES = {0: 8, 1: 4, 2: 2, 3: 3}  # the title's count is a guess; the rest are the screens' choices


def menu_memory(menu, cursor, title_choice=0, listed=(), wrap=1):
	"""FakeMemory on a menu (probe 06 S1, 106 R4): menu object with its depth, cursor, the title choice that opened it
	(Start by default) and its disabled list, no stage."""
	memory, menu_object = FakeMemory(), 0x3100000
	memory.set(BASE + addresses.ADDR_MENU_PTR, menu_object.to_bytes(4, "little"))
	memory.set(BASE + addresses.ADDR_ENEMY_MANAGER, bytes(4))
	for site in ("ADDR_PRACTICE_STARTING_LIVES", "ADDR_NORMAL_CONTINUE_LIVES", "ADDR_PRACTICE_STARTING_POWER"):  # vanilla code
		memory.set(BASE + getattr(addresses, site), addresses.EXPECTED_BYTES[site])
	memory.set(menu_object + addresses.ADDR_MENU[1], menu.to_bytes(4, "little"))
	memory.set(menu_object + addresses.ADDR_MENU_CURSOR[1], cursor.to_bytes(4, "little"))
	for entry, value in (("ADDR_MENU_CHOICES", MENU_CHOICES[menu]), ("ADDR_MENU_TITLE_CHOICE", title_choice),
			("ADDR_MENU_WRAP", wrap), ("ADDR_MENU_DISABLED_COUNT", len(listed))):
		memory.set(menu_object + getattr(addresses, entry)[1], value.to_bytes(4, "little"))
	memory.set(menu_object + addresses.ADDR_MENU_DISABLED[1], disabled_bytes([*listed] + [0] * (16 - len(listed))))
	return memory


def disabled_bytes(indexes):
	return b"".join(i.to_bytes(4, "little") for i in indexes)


def received(*names):
	from NetUtils import NetworkItem
	from ..Items import item_table
	return [NetworkItem(item_table[name].code, 0, 1) for name in names]


class TestClientLoop(unittest.IsolatedAsyncioTestCase):
	def context(self, *items, sound=False):
		from ..client.context import TouhouContext
		ctx = TouhouContext()  # needs the running loop
		ctx.patch_practice_lives = lambda controller, lives: None  # tested on its own (49)
		ctx.patch_practice_power = lambda controller, power: None  # tested on its own (80)
		ctx.patch_continue_lives = lambda controller, lives: None  # tested on its own (34, 80)
		ctx.item_sound = sound
		ctx.slot = 1
		ctx.missing_locations = set(range(data.STARTING_ID, data.STARTING_ID + 1000))
		ctx.items_received = received(*items)
		ctx.stored_data.update(dict.fromkeys(ctx.count_keys()))  # the server's counts arrived, none stored yet (91)
		ctx.sent, ctx.counts_sent = [], []  # counts_sent: the item/trap counts stored on the server (91)

		async def send_msgs(msgs):
			for msg in msgs:
				(ctx.counts_sent if msg.get("key") in ctx.count_keys() else ctx.sent).append(msg)
		ctx.send_msgs = send_msgs
		return ctx

	async def test_other_players_item_events_hidden_by_default(self):
		"""Windows playtest: "Janania found their +1 Life" showed in Addo's client. Others' item events are dropped
		unless /messages all; ours (sent or received), chat and the rest always show."""
		from unittest import mock
		from CommonClient import CommonContext
		from NetUtils import NetworkItem
		ctx = self.context()
		event = lambda finder, receiver: {"cmd": "PrintJSON", "type": "ItemSend", "data": [], "receiving": receiver,
			"item": NetworkItem(1, 1, finder)}
		with mock.patch.object(CommonContext, "on_print_json") as shown:
			ctx.on_print_json(event(2, 2))  # another player's find
			self.assertEqual(shown.call_count, 0)
			ctx.on_print_json(event(2, 1))  # sent to us
			ctx.on_print_json(event(1, 2))  # we sent it
			ctx.on_print_json({"cmd": "PrintJSON", "type": "Chat", "data": []})
			self.assertEqual(shown.call_count, 3)
			ctx.all_messages = True
			ctx.on_print_json(event(2, 2))
			self.assertEqual(shown.call_count, 4)

	async def test_goal_sent_on_ending_item(self):
		from NetUtils import ClientStatus
		ctx = self.context("+1 Life")
		await ctx.check_goal()
		self.assertEqual(ctx.sent, [])
		ctx.items_received = received("+1 Life", "[Reimu] Ending - Utsuho")
		await ctx.check_goal()
		await ctx.check_goal()
		self.assertEqual(ctx.sent, [{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

	async def test_poll_sends_check_and_writes_items(self):
		from ..Locations import location_table
		ctx = self.context(*UNLOCKED, "+1 Life")
		midboss_up = game_memory(lives=2, boss=0x3100000)
		prev, runs = await ctx.poll(midboss_up, None, 0)
		self.assertEqual(ctx.sent, [])
		self.assertEqual(midboss_up.writes[0], (BASE + addresses.ADDR_LIVES, (3).to_bytes(4, "little")))  # then its sound
		midboss_gone = game_memory(lives=3)
		state, runs = await ctx.poll(midboss_gone, prev, runs)
		self.assertEqual(ctx.sent, [{"cmd": "LocationChecks", "locations": (location_table["[Reimu] Kisume - Midboss"],)}])
		await ctx.poll(midboss_gone, state, runs)  # the next tick: nothing new
		self.assertEqual(len(ctx.sent), 1)
		self.assertEqual(midboss_gone.writes, [])

	async def test_restarted_client_applies_items_once(self):
		"""91: the server keeps how many items were applied and traps queued, so a restarted client gives nothing twice."""
		lives = BASE + addresses.ADDR_LIVES
		names = (*UNLOCKED, "+1 Life", "-1 Life", "+1 Life")

		async def restart(stored):
			"""A fresh client whose server counts are `stored` (None: not arrived) polls a run -> (ctx, lives writes)."""
			ctx = self.context(*names)
			for key in ctx.count_keys():
				ctx.stored_data.pop(key)
			if stored is not None:
				ctx.stored_data.update(zip(ctx.count_keys(), stored))
			memory = game_memory(lives=2)
			await ctx.poll(memory, None, 0)
			return ctx, [data for address, data in memory.writes if address == lives]

		ctx, writes = await restart((len(names), len(names)))
		self.assertEqual((writes, ctx.traps.queue, ctx.counts_sent), ([], [], []))
		ctx, writes = await restart(None)  # the counts haven't come: everything waits
		self.assertEqual((writes, ctx.items_applied, ctx.traps.queue, ctx.counts_sent), ([], 0, [], []))
		ctx, writes = await restart((len(names) - 1, len(names) - 2))  # the last +1 Life, and the trap, are new
		self.assertEqual((writes, ctx.traps.queue), ([(3).to_bytes(4, "little")], ["-1 Life"]))
		self.assertEqual(ctx.counts_sent, [{"cmd": "Set", "key": key, "default": 0, "want_reply": False,
			"operations": [{"operation": "max", "value": len(names)}]} for key in ctx.count_keys()])
		ctx, writes = await restart((None, None))  # a new room: nothing stored, everything applies once
		self.assertEqual(writes, [(3).to_bytes(4, "little"), (4).to_bytes(4, "little")])

	async def test_run_start_waits_for_the_counts(self):
		"""93: a Practice run that starts before the server's counts arrive still counts as started once they do, so
		the items its init already gave aren't added again (batch 50 R4's 2 lives becoming 4)."""
		lives = BASE + addresses.ADDR_LIVES
		ctx = self.context(*UNLOCKED, "+1 Life", "+1 Life")
		ctx.slot_data = {"mode": 0}
		for key in ctx.count_keys():
			ctx.stored_data.pop(key)
		prev, runs = await ctx.poll(menu_memory(menu=0, cursor=0), None, 0)
		memory = game_memory(lives=2)
		prev, runs = await ctx.poll(memory, prev, runs)  # the run starts, the counts haven't come
		ctx.stored_data.update(dict.fromkeys(ctx.count_keys()))
		memory = game_memory(lives=2)
		await ctx.poll(memory, prev, runs)
		self.assertEqual([data for address, data in memory.writes if address == lives], [])
		self.assertEqual(ctx.items_applied, len(ctx.items_received))
		self.assertFalse(ctx.start_pending)

	async def test_connected_waits_for_this_rooms_counts(self):
		"""91: Connected subscribes to the counts; a new seed drops the old room's until the server sends its own."""
		from unittest import mock
		ctx = self.context()
		ctx.stored_data.update(zip(ctx.count_keys(), (5, 5)))
		with mock.patch.object(ctx, "set_notify") as notify:
			ctx.on_package("Connected", {"slot_data": {}})
		notify.assert_any_call(*ctx.count_keys())
		self.assertFalse(any(key in ctx.stored_data for key in ctx.count_keys()))
		ctx.stored_data.update(zip(ctx.count_keys(), (5, 5)))
		with mock.patch.object(ctx, "set_notify"):
			ctx.on_package("Connected", {"slot_data": {}})  # a reconnect to the same room keeps them
		self.assertEqual([ctx.stored_data[key] for key in ctx.count_keys()], [5, 5])

	async def test_capture_sends_its_check_during_the_run(self):
		"""66: a card that ends with its capture count up sends the stage's next capture check right away. A card that
		ends without a rise sends nothing. 68: "captured before" is only what this seed stored on the server (any
		difficulty, any of the character's shots); captures the save had before the seed don't block."""
		from ..Locations import location_table
		from ..game import scoredat
		save, spell = 0x5000000, 0x5800000

		async def run(start, end, card=1, stored=None, reimu_b=0, hard=0, **slot):
			"""Card `card` runs with Reimu A's count `start`, then ends at `end` -> the LocationChecks sent."""
			memory = game_memory(lives=2)
			memory.set(BASE + addresses.ADDR_SPELL_CARDS[0], save.to_bytes(4, "little"))
			memory.set(BASE + addresses.ADDR_SPELL_ID[0], spell.to_bytes(4, "little"))
			memory.set(spell + addresses.ADDR_SPELL_ID[1], card.to_bytes(4, "little"))
			table = save + addresses.ADDR_SPELL_CARDS[1]
			for shot in data.SHOT_TYPE_LIST[:3]:
				for other in range(6):
					memory.set(captures_address(table, shot, other), bytes(4))
			memory.set(captures_address(table, "Reimu A", 0), hard.to_bytes(4, "little"))
			memory.set(captures_address(table, "Reimu B", 1), reimu_b.to_bytes(4, "little"))
			ctx = self.context(*UNLOCKED)
			ctx.slot_data = {"spell_card_keys": 1, "captures_per_stage": 2, **slot}
			ctx.stored_data[ctx.capture_key()] = stored
			state, runs = None, 0
			for active, count in [(1, start), (0, end)]:
				memory.set(spell + addresses.ADDR_SPELL_FLAGS[1], active.to_bytes(4, "little"))
				memory.set(captures_address(table, "Reimu A", card), count.to_bytes(4, "little"))
				state, runs = await ctx.poll(memory, state, runs)
			return [msg for msg in ctx.sent if msg["cmd"] == "LocationChecks"]

		from ..client.captures import count_address as captures_address
		capture = [{"cmd": "LocationChecks", "locations": (location_table["[Reimu] Stage 1 - Capture 1"],)}]
		self.assertEqual(await run(0, 1), capture)
		self.assertEqual(await run(0, 0), [])  # failed: the count didn't move
		self.assertEqual(await run(1, 2, reimu_b=1, hard=1), capture)  # the save's captures from before the seed don't block
		self.assertEqual(await run(0, 1, stored={"Reimu:0": 1}), [])  # Reimu (any shot, any difficulty) captured it this seed
		shot_capture = [{"cmd": "LocationChecks", "locations": (location_table["[Reimu A] Stage 1 - Capture 1"],)}]
		self.assertEqual(await run(0, 1, stored={"Reimu B:0": 1}, shot_type=1), shot_capture)  # shot_type: per shot

	async def test_retry_writes_no_power(self):
		"""80: the game's run init sets a retry's power (patched from a menu), so the client writes none of its own."""
		ctx = self.context(*UNLOCKED, "+0.50 Power")
		fight = game_memory(lives=2, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=20000, ADDR_POWER=40)
		state, runs = await ctx.poll(fight, None, 0)
		retry = game_memory(lives=2, ADDR_GAME_FLAGS=0x10, ADDR_SCORE=0, ADDR_POWER=10)
		await ctx.poll(retry, state, runs)
		self.assertNotIn(BASE + addresses.ADDR_POWER, [address for address, _ in retry.writes])

	async def test_poll_plays_item_sound_once(self):
		from unittest import mock
		lives = (BASE + addresses.ADDR_LIVES, (3).to_bytes(4, "little"))
		extend = (BASE + addresses.ADDR_CUSTOM_SOUND_ID, (0x2C).to_bytes(4, "little"))
		cave = [(BASE + addresses.ADDR_SOUND_HACK_2, addresses.SOUND_CAVE), (BASE + addresses.ADDR_SOUND_HACK_1, addresses.SOUND_HOOK)]
		ctx, memory = self.context("+1 Life", sound=True), game_memory(lives=2)
		await ctx.poll(memory, None, 0)
		self.assertEqual(memory.writes, [lives] + cave + [extend])  # lives first: the cave redraws them with the sound
		memory.writes.clear()
		await ctx.poll(memory, None, 0)  # applied already: no second sound
		self.assertEqual(memory.writes, [])
		memory.set(BASE + addresses.ADDR_LIVES, (2).to_bytes(4, "little"))
		await self.context("+1 Life", sound=True).poll(memory, None, 0)  # a restarted client, same game: the cave stays
		self.assertEqual(memory.writes, [lives, extend])
		with mock.patch.multiple(addresses, ADDR_CUSTOM_SOUND_ID=None), mock.patch.dict(addresses.ADDRESS_TABLE, {"ADDR_CUSTOM_SOUND_ID": None}):
			memory = game_memory(lives=2)
			with self.assertLogs("Client", "INFO") as logs:
				await self.context("+1 Life", sound=True).poll(memory, None, 0)
			self.assertIn("pending the sound cave", "\n".join(logs.output))
			self.assertEqual(memory.writes, [lives])

	async def test_item_sound_on_by_default(self):
		from ..client.context import TouhouContext
		self.assertTrue(TouhouContext().item_sound)  # batch 50 R2: the suspended hook install no longer crashes

	async def test_item_sound_off_writes_no_cave(self):
		memory = game_memory(lives=2)
		await self.context("+1 Life").poll(memory, None, 0)
		self.assertEqual(memory.writes, [(BASE + addresses.ADDR_LIVES, (3).to_bytes(4, "little"))])  # no cave, hook or sound id

	async def test_sound_cave_refuses_unexpected_code(self):
		memory = game_memory(lives=2)
		memory.set(BASE + addresses.ADDR_SOUND_HACK_2, b"\xcc" * len(addresses.SOUND_CAVE))  # slack used by something else
		with self.assertLogs("Client", "ERROR") as logs:
			await self.context("+1 Life", sound=True).poll(memory, None, 0)
		self.assertIn("not played, unexpected game code", "\n".join(logs.output))
		self.assertEqual(memory.writes, [(BASE + addresses.ADDR_LIVES, (3).to_bytes(4, "little"))])  # no cave, no sound id

	async def test_poll_fires_trap_once(self):
		from unittest import mock
		from ..client import traps
		ctx = self.context("-1 Life")
		with mock.patch.object(traps, "ENTER_DELAY", 0):
			memory = game_memory(lives=2)
			await ctx.poll(memory, None, 0)
			self.assertEqual(memory.writes, [(BASE + addresses.ADDR_LIVES, (1).to_bytes(4, "little"))])
			memory = game_memory(lives=1)
			await ctx.poll(memory, None, 0)  # not replayed
			self.assertEqual(memory.writes, [])

	async def test_trap_life_requests_redraw(self):
		from unittest import mock
		from ..client import traps
		lives = (BASE + addresses.ADDR_LIVES, (2).to_bytes(4, "little"))
		sound = (BASE + addresses.ADDR_CUSTOM_SOUND_ID, (addresses.SOUND_IDS["trap"]).to_bytes(4, "little"))
		with mock.patch.object(traps, "ENTER_DELAY", 0):
			memory = game_memory(lives=3)
			await self.context("-1 Life", sound=True).poll(memory, None, 0)
			self.assertEqual([w for w in memory.writes if w[0] not in (BASE + addresses.ADDR_SOUND_HACK_1, BASE + addresses.ADDR_SOUND_HACK_2)], [lives, sound])
			memory = game_memory(lives=3)
			await self.context("-1 Life").poll(memory, None, 0)  # /itemsound off: the value only
			self.assertEqual(memory.writes, [lives])

	async def test_trap_life_never_negative(self):
		from unittest import mock
		from ..client import traps
		with mock.patch.object(traps, "ENTER_DELAY", 0):
			memory = game_memory(lives=0)
			await self.context("-1 Life").poll(memory, None, 0)
		self.assertEqual(memory.writes, [])  # no lives write (and no sound with /itemsound off)

	async def test_every_trap_buzzes_when_it_begins(self):
		"""84: a speed trap buzzes the moment it starts; while it waits (speeds unreadable, or another trap on), silence."""
		from unittest import mock
		from ..client import traps
		buzz = (BASE + addresses.ADDR_CUSTOM_SOUND_ID, addresses.SOUND_IDS["trap"].to_bytes(4, "little"))
		with mock.patch.object(traps, "ENTER_DELAY", 0):
			memory = game_memory(lives=3)
			ctx = self.context("No Focus", sound=True)
			await ctx.poll(memory, None, 0)  # no player object: the speeds are unreadable, so it waits
			self.assertNotIn(buzz, memory.writes)
			player = 0x3200000
			memory.set(BASE + addresses.ADDR_PLAYER_PTR, player.to_bytes(4, "little"))
			for entry, speed in zip(traps.SPEED_ENTRIES, (576, 256, 407, 181)):
				memory.set(player + getattr(addresses, entry)[1], speed.to_bytes(4, "little"))
			await ctx.poll(memory, None, 0)
			self.assertIn(buzz, memory.writes)

	async def test_poll_trap_sees_item_written_same_tick(self):
		from unittest import mock
		from ..client import traps
		ctx = self.context("+1 Life", "-1 Life")
		with mock.patch.object(traps, "ENTER_DELAY", 0):
			memory = game_memory(lives=2)
			await ctx.poll(memory, None, 0)
		lives = [int.from_bytes(data, "little") for address, data in memory.writes if address == BASE + addresses.ADDR_LIVES]
		self.assertEqual(lives, [3, 2])

	async def test_poll_maps_checks_with_slot_data(self):
		from ..Locations import location_table
		ctx = self.context(*UNLOCKED)
		ctx.on_package("Connected", {"slot_data": {"difficulty_check": True, "check_multiple_difficulty": True}})
		prev, runs = await ctx.poll(game_memory(boss=0x3100000), None, 0)
		await ctx.poll(game_memory(), prev, runs)  # Practice S3 is Normal; 2 Lower Difficulty open Normal, not Easy
		self.assertEqual(ctx.sent, [{"cmd": "LocationChecks", "locations": (location_table["[Normal][Reimu] Kisume - Midboss"],)}])

	async def test_checks_before_connect_use_slot_data(self):
		from ..Locations import location_table
		ctx = self.context()
		ctx.slot = None
		hard_reimu_b = {"ADDR_DIFFICULTY": 2, "ADDR_SHOT_TYPE": 1}
		prev, runs = await ctx.poll(game_memory(boss=0x3100000, **hard_reimu_b), None, 0)
		state, runs = await ctx.poll(game_memory(**hard_reimu_b), prev, runs)
		self.assertEqual(ctx.sent, [])
		ctx.slot = 1
		ctx.on_package("Connected", {"slot_data": {"shot_type": True, "difficulty_check": True}})
		state, runs = await ctx.poll(game_memory(**hard_reimu_b), state, runs)
		self.assertEqual(ctx.sent, [])  # waits for ReceivedItems: the lock filter needs them
		ctx.items_received = received("Reimu B - Suika", "Lower Difficulty")  # Hard open
		await ctx.poll(game_memory(**hard_reimu_b), state, runs)
		self.assertEqual(ctx.sent, [{"cmd": "LocationChecks", "locations": (location_table["[Hard][Reimu B] Kisume - Midboss"],)}])

	async def test_checks_before_connect_skip_locked_shot(self):
		ctx = self.context()
		ctx.slot = None
		prev, runs = await ctx.poll(game_memory(boss=0x3100000, ADDR_DIFFICULTY=2, ADDR_SHOT_TYPE=1), None, 0)
		state, runs = await ctx.poll(game_memory(ADDR_DIFFICULTY=2, ADDR_SHOT_TYPE=1), prev, runs)
		ctx.slot = 1
		ctx.items_received = received("Reimu A - Yukari", "Lower Difficulty")  # Reimu B locked
		await ctx.poll(game_memory(ADDR_DIFFICULTY=2, ADDR_SHOT_TYPE=1), state, runs)
		self.assertEqual(ctx.sent, [])

	async def test_poll_ignores_locked_shot(self):
		ctx = self.context("Reimu B - Suika", "Lower Difficulty", "Lower Difficulty")
		prev, runs = await ctx.poll(game_memory(boss=0x3100000), None, 0)
		await ctx.poll(game_memory(), prev, runs)
		self.assertEqual(ctx.sent, [])

	async def test_locked_run_logs_once(self):
		ctx = self.context("Reimu B - Suika", "Lower Difficulty", "Lower Difficulty")
		prev, runs = await ctx.poll(menu_memory(menu=3, cursor=1), None, 0)
		with self.assertLogs("Client", "INFO") as logs:
			state, runs = await ctx.poll(game_memory(), prev, runs)  # Practice S3: Reimu A
			await ctx.poll(game_memory(), state, runs)
		self.assertEqual([line for line in logs.output if "isn't unlocked" in line],
			["INFO:Client:Reimu A isn't unlocked: this run sends no checks"])
		ctx = self.context("Reimu A - Yukari")  # Normal locked
		with self.assertLogs("Client", "INFO") as logs:
			await ctx.poll(game_memory(), prev, 0)
		self.assertIn("Normal isn't unlocked: this run sends no checks", "\n".join(logs.output))

	async def test_locked_run_buzzes_once(self):
		"""86: a run on anything locked plays the menu buzzer once at its start; an unlocked run doesn't."""
		buzz = (BASE + addresses.ADDR_CUSTOM_SOUND_ID, addresses.SOUND_IDS["trap"].to_bytes(4, "little"))
		ctx = self.context("Reimu B - Suika", "Lower Difficulty", "Lower Difficulty", sound=True)
		prev, runs = await ctx.poll(menu_memory(menu=3, cursor=1), None, 0)
		memory = game_memory()
		state, runs = await ctx.poll(memory, prev, runs)  # Practice S3: Reimu A, locked
		await ctx.poll(memory, state, runs)
		self.assertEqual(memory.writes.count(buzz), 1)
		ctx = self.context(*UNLOCKED, sound=True)
		memory = game_memory()
		await ctx.poll(memory, prev, 0)
		self.assertNotIn(buzz, memory.writes)

	async def test_continue_in_start_run_voids_the_stage(self):
		"""87: a Start run in a Practice seed (flags 0): a continue mid-stage logs once and the boss sends nothing; the
		next stage, entered with the counter already up, counts."""
		from ..Locations import location_table
		ctx = self.context(*UNLOCKED, "Next Stage", "Next Stage")
		ctx.slot_data = {"mode": 0, "progressive_stage": 1}  # Stages 1-3 open
		start = {"ADDR_GAME_FLAGS": 0, "ADDR_STAGE": 2}
		prev, runs = await ctx.poll(menu_memory(menu=0, cursor=0), None, 0)
		prev, runs = await ctx.poll(game_memory(ADDR_CONTINUES=0, **start), prev, runs)
		self.assertEqual(ctx.stage_continues, 0)
		with self.assertLogs("Client", "INFO") as logs:
			prev, runs = await ctx.poll(game_memory(boss=0x3100000, ADDR_CONTINUES=1, **start), prev, runs)
			prev, runs = await ctx.poll(game_memory(ADDR_CONTINUES=1, **start), prev, runs)
		self.assertEqual([line for line in logs.output if "continue" in line],
			["INFO:Client:A continue in Stage 2: its checks wait for a clear without one"])
		self.assertEqual(ctx.sent, [])
		start["ADDR_STAGE"] = 3
		prev, runs = await ctx.poll(game_memory(ADDR_CONTINUES=1, **start), prev, runs)
		self.assertEqual(ctx.stage_continues, 1)
		prev, runs = await ctx.poll(game_memory(boss=0x3100000, ADDR_CONTINUES=1, **start), prev, runs)
		await ctx.poll(game_memory(ADDR_CONTINUES=1, **start), prev, runs)
		self.assertEqual(len(ctx.sent), 1)
		self.assertIn(location_table["[Reimu] Yuugi - Midboss"], ctx.sent[0]["locations"])

	async def test_stage3_counts_cards_per_boss_run(self):
		"""73: the distinct cards declared while the boss is up reach detect, without spell_card_keys; a field drop
		clears them, so Yuugi's midboss (one card) sends only its check and her boss run (three) the rest."""
		from ..Locations import location_table
		ctx = self.context(*UNLOCKED, "Next Stage", "Next Stage")
		ctx.slot_data = {"progressive_stage": 1}
		spell = 0x3300000

		def stage3(boss=0, card=None):
			memory = game_memory(boss=boss, ADDR_STAGE=3)
			memory.set(BASE + addresses.ADDR_SPELL_ID[0], spell.to_bytes(4, "little"))
			memory.set(spell + addresses.ADDR_SPELL_ID[1], (card or 0).to_bytes(4, "little"))
			memory.set(spell + addresses.ADDR_SPELL_FLAGS[1], (addresses.SPELL_ACTIVE if card is not None else 0).to_bytes(4, "little"))
			return memory

		prev, runs = await ctx.poll(stage3(), None, 0)
		for memory in (stage3(0x3100000, 40), stage3(0x3100000, 40), stage3()):  # midboss: one card, twice read
			prev, runs = await ctx.poll(memory, prev, runs)
		self.assertEqual(ctx.sent[-1]["locations"], (location_table["[Reimu] Yuugi - Midboss"],))
		for memory in (stage3(0x3100000, 41), stage3(0x3100000), stage3(0x3100000, 42), stage3(0x3100000, 43), stage3()):
			prev, runs = await ctx.poll(memory, prev, runs)
		self.assertIn(location_table["[Reimu] Yuugi Defeated"], ctx.sent[-1]["locations"])
		self.assertEqual(ctx.run_cards, set())

	async def test_stage3_midboss_sends_when_its_card_ends(self):
		"""89, batch 74 R1: Yuugi stays up from midboss into boss; her midboss card (0x1B, flags 67) ending sends the
		midboss check at once, and the field drop after her three cards sends the rest."""
		from ..Locations import location_table
		ctx = self.context(*UNLOCKED, "Next Stage", "Next Stage")
		ctx.slot_data = {"progressive_stage": 1}
		spell, boss = 0x3300000, 0x3100000

		def stage3(boss=0, card=None):
			memory = game_memory(boss=boss, ADDR_STAGE=3)
			memory.set(BASE + addresses.ADDR_SPELL_ID[0], spell.to_bytes(4, "little"))
			memory.set(spell + addresses.ADDR_SPELL_ID[1], (card or 0).to_bytes(4, "little"))
			memory.set(spell + addresses.ADDR_SPELL_FLAGS[1], (67 if card is not None else 0).to_bytes(4, "little"))
			return memory

		prev, runs = await ctx.poll(stage3(), None, 0)
		for memory in (stage3(boss), stage3(boss, 0x1B), stage3(boss, 0x1B)):
			prev, runs = await ctx.poll(memory, prev, runs)
		self.assertEqual(ctx.sent, [])
		prev, runs = await ctx.poll(stage3(boss), prev, runs)  # the midboss card ends, Yuugi stays
		self.assertEqual(ctx.sent, [{"cmd": "LocationChecks", "locations": (location_table["[Reimu] Yuugi - Midboss"],)}])
		for memory in (stage3(boss, 0x1C), stage3(boss), stage3(boss, 0x1D), stage3(boss), stage3(boss, 0x1E)):
			prev, runs = await ctx.poll(memory, prev, runs)
		self.assertEqual(len(ctx.sent), 1)  # boss cards ending send nothing
		await ctx.poll(stage3(), prev, runs)
		self.assertIn(location_table["[Reimu] Stage 3 Clear"], ctx.sent[-1]["locations"])

	async def test_start_run_announces_a_locked_stage_on_entry(self):
		"""88: a Start run moves on by itself; entering a stage that isn't open logs and buzzes once, an open one doesn't."""
		buzz = (BASE + addresses.ADDR_CUSTOM_SOUND_ID, addresses.SOUND_IDS["trap"].to_bytes(4, "little"))
		ctx = self.context(*UNLOCKED, "Next Stage", sound=True)
		ctx.slot_data = {"mode": 0, "stage_unlock": 0, "progressive_stage": 1}  # Stages 1-2 open
		start = {"ADDR_GAME_FLAGS": 0}
		prev, runs = await ctx.poll(menu_memory(menu=0, cursor=0), None, 0)
		with self.assertLogs("Client", "INFO") as logs:
			memory = game_memory(ADDR_STAGE=2, **start)
			prev, runs = await ctx.poll(memory, prev, runs)
			self.assertNotIn(buzz, memory.writes)
			memory = game_memory(ADDR_STAGE=3, **start)
			prev, runs = await ctx.poll(memory, prev, runs)
			await ctx.poll(memory, prev, runs)
		self.assertEqual(memory.writes.count(buzz), 1)
		self.assertEqual([line for line in logs.output if "isn't unlocked" in line],
			["INFO:Client:Reimu A Stage 3 isn't unlocked: this stage sends no checks"])

	async def test_poll_moves_cursor_off_locked_difficulty(self):
		ctx = self.context("Reimu A - Yukari", "Lower Difficulty")  # Hard and Lunatic open
		memory = menu_memory(menu=1, cursor=0)
		await ctx.poll(memory, None, 0)
		self.assertEqual(memory.writes[0], (0x3100000 + addresses.ADDR_MENU_CURSOR[1], (2).to_bytes(4, "little")))
		memory = menu_memory(menu=1, cursor=3, listed=(0, 1))  # the list already written: nothing to do
		await ctx.poll(memory, None, 0)
		self.assertEqual(memory.writes, [])

	async def test_poll_disables_locked_difficulties(self):
		"""105: Easy and Normal go on the game's disabled list, entries first and then the count."""
		ctx = self.context("Reimu A - Yukari", "Lower Difficulty")  # Hard and Lunatic open
		memory = menu_memory(menu=1, cursor=3)
		await ctx.poll(memory, None, 0)
		self.assertEqual(memory.writes, [
			(0x3100000 + addresses.ADDR_MENU_DISABLED[1], disabled_bytes([0, 1])),
			(0x3100000 + addresses.ADDR_MENU_DISABLED_COUNT[1], (2).to_bytes(4, "little"))])
		memory.writes.clear()
		await ctx.poll(memory, None, 0)  # the next poll finds its own list: no write
		self.assertEqual(memory.writes, [])

	async def test_poll_extra_mode_snaps_only(self):
		"""Extra shot select: the game disabled B (no Extra clear); the cursor on the locked A snaps to C, no list write."""
		ctx = self.context("Reimu B - Suika", "Reimu C - Aya", "Lower Difficulty", "Lower Difficulty")
		memory = menu_memory(menu=3, cursor=0, title_choice=addresses.MENU_TITLE_EXTRA, listed=(1,))
		for entry in ("ADDR_CHARACTER", "ADDR_SHOT_TYPE"):  # Reimu
			memory.set(BASE + getattr(addresses, entry), bytes(4))
		await ctx.poll(memory, None, 0)
		self.assertEqual([w for w in memory.writes if w[0] >= 0x3100000],
			[(0x3100000 + addresses.ADDR_MENU_CURSOR[1], (2).to_bytes(4, "little"))])

	async def test_poll_guards_the_screen_it_finds(self):
		"""The poll started on the difficulty select (Hard and Lunatic open); by guard_menu the menu is the character
		select: the difficulty list [0, 1] would disable both characters, so guard_menu reads the screen again."""
		from ..client.context import Tick
		from ..game.state import read_state
		ctx = self.context("Reimu A - Yukari", "Lower Difficulty")
		memory = menu_memory(menu=1, cursor=3)
		tick_state = read_state(memory)
		memory.set(0x3100000 + addresses.ADDR_MENU[1], (2).to_bytes(4, "little"))
		memory.set(0x3100000 + addresses.ADDR_MENU_CHOICES[1], (2).to_bytes(4, "little"))
		ctx.guard_menu(Tick(memory, None, tick_state, 1, {"Reimu A"}, ["Reimu A - Yukari", "Lower Difficulty"]))
		self.assertIn((0x3100000 + addresses.ADDR_MENU_DISABLED[1], disabled_bytes([1])), memory.writes)  # Marisa only

	async def test_poll_survives_menu_closing_before_the_write(self):
		ctx = self.context("Reimu A - Yukari", "Lower Difficulty")
		memory = menu_memory(menu=1, cursor=0)
		memory.write_bytes = lambda address, data: (_ for _ in ()).throw(OSError("freed"))
		await ctx.poll(memory, None, 0)  # no exception out of poll

	async def test_poll_title_points_remembered_choices_at_unlocked_ones(self):
		"""107 R1: the difficulty select opened on Normal (remembered) before the snap; on the title the client writes
		an unlocked difficulty and character there, so the selects open on them."""
		ctx = self.context("Marisa B - Patchouli")  # Lunatic and Marisa only
		memory = menu_memory(menu=0, cursor=0)
		memory.set(BASE + addresses.ADDR_LAST_DIFFICULTY, (1).to_bytes(4, "little"))
		memory.set(BASE + addresses.ADDR_LAST_CHARACTER, (0).to_bytes(4, "little"))
		memory.set(BASE + addresses.ADDR_LAST_SHOT, (0).to_bytes(4, "little"))
		await ctx.poll(memory, None, 0)
		self.assertIn((BASE + addresses.ADDR_LAST_DIFFICULTY, (3).to_bytes(4, "little")), memory.writes)
		self.assertIn((BASE + addresses.ADDR_LAST_CHARACTER, (1).to_bytes(4, "little")), memory.writes)

	async def test_poll_leaves_option_screen(self):
		"""48: the Option screen is depth 1 too; opened from title choice 6, it gets no cursor or list write."""
		ctx = self.context("Reimu A - Yukari")  # only Lunatic open
		memory = menu_memory(menu=1, cursor=0, title_choice=6)
		await ctx.poll(memory, None, 0)
		self.assertFalse([w for w in memory.writes if w[0] >= 0x3100000])

	async def test_poll_without_wrap_only_snaps(self):
		"""A clamping menu would loop forever on a disabled edge choice: no list, the snap alone."""
		ctx = self.context("Reimu A - Yukari", "Lower Difficulty")
		memory = menu_memory(menu=1, cursor=0, wrap=0)
		await ctx.poll(memory, None, 0)
		self.assertEqual([w for w in memory.writes if w[0] >= 0x3100000],
			[(0x3100000 + addresses.ADDR_MENU_CURSOR[1], (2).to_bytes(4, "little"))])

	async def test_poll_before_received_items_keeps_checks(self):
		ctx = self.context()  # connected, ReceivedItems not in yet
		prev, runs = await ctx.poll(game_memory(boss=0x3100000), None, 0)
		await ctx.poll(game_memory(), prev, runs)
		self.assertEqual(len(ctx.sent), 1)

	async def test_poll_unlocks_extra_on_a_menu(self):
		save = 0x3200000
		memory = menu_memory(menu=0, cursor=0)
		ctx = self.context("Marisa B - Patchouli", "[Marisa B] Extra Stage")
		ctx.slot_data = {"extra_stage": 2, "stage_unlock": 2}
		await ctx.poll(memory, None, 0)
		self.assertEqual(memory.writes, [])  # save struct not loaded: skipped
		memory.set(BASE + addresses.ADDR_EXTRA_UNLOCK[0], save.to_bytes(4, "little"))
		memory.set(save + addresses.ADDR_EXTRA_UNLOCK[1], bytes([1, 0, 0, 0, 1, 0]))
		await ctx.poll(memory, None, 0)
		self.assertEqual(memory.writes, [(save + addresses.ADDR_EXTRA_UNLOCK[1], bytes([1, 0, 0, 0, 0x11, 0]))])
		memory.writes.clear()
		await ctx.poll(memory, None, 0)  # already set: no write
		self.assertEqual(memory.writes, [])

	async def test_practice_unlocks_received_and_keeps_the_save(self):
		"""47: locking a save's own entries froze boss dialogs. The client only adds received rows to Practice."""
		from ..client.receive import PRACTICE_TABLE_SIZE
		from ..game.scoredat import CLEAR_SIZE
		save = 0x3200000
		save_ptr, table = addresses.ADDR_PRACTICE_UNLOCK
		unlocked_save = bytes([0, 0, 0, 0, 1, 1, 0, 0] * (PRACTICE_TABLE_SIZE // 8))  # every stage cleared and unlocked
		memory = menu_memory(menu=0, cursor=0)
		memory.set(BASE + save_ptr, save.to_bytes(4, "little"))
		memory.set(save + table, bytes(PRACTICE_TABLE_SIZE))  # Reimu A: nothing yet
		for shot in range(1, 6):
			memory.set(save + table + shot * CLEAR_SIZE, unlocked_save)
		ctx = self.context()
		await ctx.poll(memory, None, 0)
		self.assertEqual(memory.writes, [])  # ReceivedItems not in yet: the save is left alone
		ctx.items_received = received("Reimu A - Yukari", "Next Stage")
		await ctx.poll(memory, None, 0)
		self.assertEqual([address for address, _ in memory.writes], [save + table])  # unreceived shots untouched
		self.assertEqual([i for i in range(5, PRACTICE_TABLE_SIZE, 8) if memory.writes[0][1][i]], [0x95, 0x9D])  # Lunatic 1, 2
		memory.writes.clear()
		await ctx.poll(memory, None, 0)  # already written: a replay writes nothing
		self.assertEqual(memory.writes, [])

	async def test_poll_unconnected_leaves_menu(self):
		ctx = self.context()
		ctx.slot = None
		memory = menu_memory(menu=1, cursor=0)
		await ctx.poll(memory, None, 0)
		self.assertEqual(memory.writes, [])


class TestClientIsolation(unittest.TestCase):
	def test_client_modules_import_without_pymem(self):
		logic = ["data", "game.addresses", "game.entries", "game.patching", "game.state", "client.detect", "client.guard",
			"client.receive", "client.traps", "client.deathlink", "client.context"]  # the context attaches lazily through game.memory
		package = __package__.rsplit(".", 1)[0]
		saved = {name: sys.modules.get(name) for name in ["pymem", "kivy"] + [f"{package}.{m}" for m in logic]}
		try:
			sys.modules["pymem"] = None  # import pymem -> ImportError
			sys.modules["kivy"] = None
			for module in logic:
				sys.modules.pop(f"{package}.{module}", None)
				importlib.import_module(f"{package}.{module}")
		finally:
			for name, module in saved.items():
				if module is None:
					sys.modules.pop(name, None)
				else:
					sys.modules[name] = module
					if name.startswith(package):  # re-imports rebound the parent package's attribute too
						parent, attribute = name.rsplit(".", 1)
						setattr(sys.modules[parent], attribute, module)


class TestPlayerCommands(unittest.TestCase):
	PLAYER = {"tracker", "messages", "itemsound", "launch", "deathlink", "ringlink", "deathlink_trigger",
		"deathlink_amnesty", "limits", "selftest"}

	def processor(self):
		from unittest import mock
		from CommonClient import ClientCommandProcessor
		from ..client.commands import TouhouClientProcessor
		processor = TouhouClientProcessor(mock.Mock())  # a stand-in client: these commands don't touch it
		processor.output = mock.Mock()
		self.commands = lambda: set(processor.commands) - set(ClientCommandProcessor.commands)
		return processor

	def test_only_player_commands(self):
		"""Players see no probe or diagnosis command, nor /devmode, in /help or the unknown-command list."""
		processor = self.processor()
		self.assertEqual(self.commands(), self.PLAYER)
		help_text = processor.get_help_text()
		self.assertNotIn("/probe", help_text)
		self.assertNotIn("devmode", help_text)

	def test_dev_command_hidden_until_devmode(self):
		processor = self.processor()
		processor("/probe")
		self.assertIn("Could not find command probe", processor.output.call_args.args[0])
		processor("/devmode")
		self.assertEqual(self.commands(), self.PLAYER | DEV_COMMANDS)
		self.assertIn("/poke", processor.get_help_text())

	def test_devmode_is_per_client(self):
		self.processor()("/devmode")
		self.processor()
		self.assertEqual(self.commands(), self.PLAYER)


def freeze_log(memory):
	"""memory records ("write", address), "suspend" and "resume" in memory.events, as game.memory's suspended runs."""
	from contextlib import contextmanager
	memory.events, original_write = [], memory.write_bytes

	def write_bytes(address, data):
		memory.events.append(("write", address))
		original_write(address, data)

	@contextmanager
	def suspended():
		memory.events.append("suspend")
		try:
			yield
		finally:
			memory.events.append("resume")

	memory.write_bytes, memory.suspended = write_bytes, suspended
	return memory


class TestCodePatchesFreezeGame(unittest.IsolatedAsyncioTestCase):
	"""Batch 44 #12: a torn 5-byte hook write crashed the game. Every code patch runs its check and write frozen (92)."""
	async def test_hook_written_while_game_is_suspended(self):
		memory = freeze_log(game_memory(lives=2))
		await TestClientLoop.context(self, "+1 Life", sound=True).poll(memory, None, 0)
		for site in (BASE + addresses.ADDR_SOUND_HACK_2, BASE + addresses.ADDR_SOUND_HACK_1):  # the cave, then the hook
			at = memory.events.index(("write", site))
			self.assertEqual((memory.events[at - 1], memory.events[at + 1]), ("suspend", "resume"))

	def test_patches_write_only_frozen(self):
		from ..game.patching import patch_value
		memory = freeze_log(FakeMemory())
		site, original, code = BASE + addresses.ADDR_PRACTICE_STARTING_LIVES, addresses.EXPECTED_BYTES["ADDR_PRACTICE_STARTING_LIVES"], addresses.PRACTICE_STARTING_LIVES_CODE
		memory.set(site, original)
		patch_value(memory, site, original, code, 3)
		safe_patch(memory, site, code(3), original)
		self.assertEqual(memory.events, ["suspend", ("write", site), "resume"] * 2)
		memory.events.clear()
		other = b"\xcc" * len(original)  # someone else's patch
		memory.set(site, other)
		with self.assertRaises(PatchMismatch):
			patch_value(memory, site, original, code, 3)
		with self.assertRaises(PatchMismatch):
			safe_patch(memory, site, original, code(3))
		self.assertEqual(memory.events, ["suspend", "resume"] * 2)  # a refused patch writes nothing and still resumes


class TestPracticeLivesPatch(unittest.IsolatedAsyncioTestCase):
	async def test_patched_from_a_menu_with_received_lives(self):
		"""49: outside a run, the Practice init's lives become the received +1 Life count; once per value."""
		from ..client.context import TouhouContext
		ctx = TouhouContext()
		ctx.slot, ctx.items_received = 1, received("Reimu A - Yukari", "+1 Life", "+1 Life")
		memory = menu_memory(0, 0)
		await ctx.poll(memory, None, 0)
		site = BASE + addresses.ADDR_PRACTICE_STARTING_LIVES
		self.assertIn((site, addresses.PRACTICE_STARTING_LIVES_CODE(2)), memory.writes)
		memory.writes.clear()
		await ctx.poll(memory, None, 0)
		self.assertNotIn(site, [address for address, _ in memory.writes])

	async def test_practice_seed_patches_power_and_extra_lives(self):
		"""80: in a Practice seed, the run init's power becomes the packs' and its non-Practice lives (Extra's) the
		Practice lives; a normal seed keeps the game's power and patches continue lives as before."""
		from ..client.context import TouhouContext
		ctx = TouhouContext()
		ctx.slot, ctx.items_received = 1, received("Reimu A - Yukari", "+1 Life", "+0.50 Power", "+0.50 Power")
		memory = menu_memory(0, 0)
		await ctx.poll(memory, None, 0)
		self.assertIn((BASE + addresses.ADDR_PRACTICE_STARTING_POWER, addresses.PRACTICE_STARTING_POWER_CODE(20)), memory.writes)
		self.assertIn((BASE + addresses.ADDR_NORMAL_CONTINUE_LIVES, addresses.NORMAL_CONTINUE_LIVES_CODE(1)), memory.writes)

		ctx = TouhouContext()
		ctx.slot, ctx.slot_data = 1, {"mode": 2}  # normal_static
		ctx.items_received = received("Reimu A - Yukari", "+1 Life", "+0.50 Power")
		memory = menu_memory(0, 0)
		await ctx.poll(memory, None, 0)
		self.assertNotIn(BASE + addresses.ADDR_PRACTICE_STARTING_POWER, [address for address, _ in memory.writes])
		self.assertIn((BASE + addresses.ADDR_NORMAL_CONTINUE_LIVES, addresses.NORMAL_CONTINUE_LIVES_CODE(1)), memory.writes)
