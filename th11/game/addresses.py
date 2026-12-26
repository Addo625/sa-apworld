"""
Addresses for th11.exe v1.00a, relative to the image base 0x400000 (MoF style).
A list is a pointer chain [base, off, ...]; None is not sourced yet.
Each `source:` names the kind of evidence; docs/addresses.md has the full provenance of every address.
thprac = touhouworldcup/thprac thprac_th11.cpp; Globals struct at 0x4A56E0.
"""

GAME_NAME = "th11.exe"
# th11.exe builds by SHA-256, from thcrap's own table (thcrap/repos/nmlgc/base_tsa/versions.js). Every address below
# was sourced on the original v1.00a. The Steam builds wrap the same game in Steam's DRM stub, which normally keeps
# its code in place, but nobody has checked them yet: /selftest does.
KNOWN_BUILDS = {
	"2978b17f6184d100d249d4311348dd30c5c32ec75c014b667a525b797d3d8813": "v1.00a (original)",
	"47cbcfdba984e32ba2887bc0a8c35e21aa8a039c1d87675da8493544d86e2a42": "v1.00a (Steam release, not verified yet: run /selftest)",
	"e42c8df5ba2d704fb6bd5c50d9fb35c49ebf3122dab75b19b7ed17b6bc84166d": "v1.00a (older Steam release, not verified yet: run /selftest)",
	"399e05c82912890501e644d0e1113d63db1a0e9bdb50080c2c456f9d66f548d2": "v1.00a (Steam, unpacked by Steamless, not verified yet: run /selftest)",
}

# General
ADDR_MENU_PTR = 0x000A8ECC  # source: in-game probe: menu object ptr, 0 in play but also 0 on some menus; not a game mode
ADDR_ENEMY_MANAGER = 0x000A8D7C  # source: thprac enemy manager ptr; in-game probe: 0 outside a stage, so non-zero = in a stage
ADDR_MENU = [ADDR_MENU_PTR, 0xB0]  # source: in-game probe (menu ptr + 0xB0)
ADDR_MENU_CURSOR = [ADDR_MENU_PTR, 0x24]  # source: in-game probe (Normal 1, Lunatic 3)
MENU_DIFFICULTY = 1  # source: in-game probe: difficulty select, cursor Easy 0 .. Lunatic 3
MENU_CHARACTER = 2  # source: in-game probe: character select, cursor Reimu 0, Marisa 1; ADDR_CHARACTER follows it
MENU_SHOT = 3  # source: in-game probe: shot select, cursor A 0 .. C 2 for ADDR_CHARACTER; ADDR_SHOT_TYPE set on confirm
# The menu's cursor struct at +0x24 (cursor init 0x40DFC0, move helper 0x459160) also holds:
ADDR_MENU_CHOICES = [ADDR_MENU_PTR, 0x2C]  # source: static disassembly (helper's [eax+8]); in-game probe: difficulty 4, Extra's difficulty 1, Option 5
ADDR_MENU_TITLE_CHOICE = [ADDR_MENU_PTR, 0x30]  # source: static disassembly (cursor stack); in-game probe: the title entry that opened this screen
MENU_TITLE_RUNS = (0, 1, 2)  # source: in-game probe: Start 0, Extra Start 1, Practice Start 2 (Option is 6, also depth 1)
MENU_TITLE_EXTRA = MENU_TITLE_RUNS[1]  # source: in-game probe, as above; its difficulty select has one choice, Extra
ADDR_MENU_DISABLED = [ADDR_MENU_PTR, 0xB4]  # source: static disassembly (helper loop 0x4591B8); in-game probe: written indexes are skipped
ADDR_MENU_DISABLED_COUNT = [ADDR_MENU_PTR, 0xF8]  # source: static disassembly (0x45916B); in-game probe: cleared on every screen change
ADDR_MENU_WRAP = [ADDR_MENU_PTR, 0xF4]  # source: static disassembly: 1 wraps the cursor; 0 clamps it, and a disabled edge choice then loops forever
# Where each select opens: 0x40DF10 sets the new screen's cursor (clamped) from these remembered choices.
ADDR_LAST_DIFFICULTY = 0x000A3824  # source: static disassembly: Start/Practice open the difficulty select on it (0x43A5A2; 4 and up = Extra, read as Normal), confirm writes it (0x43CB23)
ADDR_LAST_CHARACTER = 0x000C325C  # source: static disassembly: the character select opens on it (0x43CB30), confirm writes it (0x43CFBC)
ADDR_LAST_SHOT = 0x000C3260  # source: static disassembly: the shot select opens on it for the same character as last time, else on A (0x43D026)
MENU_DISABLED_MAX = 16  # source: static disassembly: the list's room, +0xB4 up to the wrap flag
ADDR_GAME_FLAGS = 0x000A5758  # source: in-game probe: 0x10 in Practice play, 4 on character select, 0 in Extra and a normal run, 0x20 in title demos, 0x14 at a Practice Game Over
ADDR_STAGE = 0x000A5728  # source: in-game probe: 1-6, Extra = 7
ADDR_DIFFICULTY = 0x000A5720  # source: in-game probe: Easy 0 .. Lunatic 3, Extra 4; set on confirm, not on cursor move
ADDR_CHARACTER = 0x000A5710  # source: in-game probe: Reimu 0, Marisa 1
ADDR_SHOT_TYPE = 0x000A5714  # source: in-game probe: A 0, B 1, C 2
ADDR_IS_BOSS_PRESENT = [ADDR_ENEMY_MANAGER, 0x1C]  # source: in-game probe: boss object ptr, non-zero while a midboss or boss is up
ADDR_REPLAY_MGR_PTR = 0x000A8EB8  # source: thprac REPLAY_MGR_PTR; in-game probe: non-zero in real play too, so not a demo flag

# Resources; outside a run these hold leftovers from the last run or the title demo.
ADDR_LIVES = 0x000A5718  # source: in-game probe; -1 = game over
ADDR_LIFE_PIECES = 0x000A571C  # source: in-game probe
ADDR_POWER = 0x000A56E8  # source: in-game probe: units of 0.05, max 80 (4.00), a bomb costs 20
ADDR_SCORE = 0x000A56E4  # source: in-game probe: stored /10
ADDR_CONTINUES = 0x000A573C  # source: thprac Globals.continues (offset 0x5C)

# Player movement speeds, D = diagonal. Unlike MoF's floats (player + 0x3D4..0x3E0), SA keeps int32 = speed x 128:
# the player init (0x42F8A0) scales the shot's .sht floats (+0x10..+0x1C, sht ptr at player + 0x92C) by 128.0
# into player + 0x890..0x89C, and the movement code (0x4303AD) reads the focus pair while player + 0x8D20 is set.
ADDR_PLAYER_PTR = 0x000A8EB4  # source: thprac `#define player (*(Player**)0x4a8eb4)`; static disassembly: the 0x8D24-byte player's constructor stores it here (0x42F852)
ADDR_SPEED_NORMAL = [ADDR_PLAYER_PTR, 0x890]  # source: static disassembly, as above; in-game poke
ADDR_SPEED_FOCUS = [ADDR_PLAYER_PTR, 0x894]  # source: static disassembly
ADDR_SPEED_NORMAL_D = [ADDR_PLAYER_PTR, 0x898]  # source: static disassembly
ADDR_SPEED_FOCUS_D = [ADDR_PLAYER_PTR, 0x89C]  # source: static disassembly
# The player calc 0x431070 switches on this (table 0x431BA4): 0 respawn, 1 play, 2 dying, 4 hit. A bullet's hit routine
# 0x432A90 sets 4; in 4 the bomb key deathbombs (back to 1), else once player + 0x948 >= 8 frames 0x4327D0 takes the life.
ADDR_PLAYER_STATE = [ADDR_PLAYER_PTR, 0x928]  # source: static disassembly, as above; not yet confirmed in game
PLAYER_STATE_PLAY = 1  # source: static disassembly, as above
PLAYER_STATE_HIT = 4  # source: static disassembly, as above

# Spell captures: the save's spell history, live in the save struct like ADDR_PRACTICE_UNLOCK. The CR chunk's card
# records follow its practice table (ThScoreFileConverter Th10.SpellCard: name[0x80], clear count, trial count, ID,
# level); the 6 CR chunks' sizes (0x664 + 175 x 0x90 = scoredat.CLEAR_SIZE) and the saves' decoded records confirm the
# layout (IDs 0-174 in order, Kisume's Lunatic card at 1). The next shot's records are scoredat.CLEAR_SIZE further.
ADDR_SPELL_CARDS = [0x000A8EBC, 0x66C]  # source: save layout, chunk + 0x664 at the live offset ADDR_PRACTICE_UNLOCK uses (chunk + 8); static 0x40CE4C: the capture handler adds 1 at + id * 0x90 + 0x80 the moment a card ends captured
# The running spell card: the spell-card object [0x4A8D6C]. Declaring a card (0x40C650, from the ECL handler at
# 0x415BF1) stores its ID at +0x8DC (0x40C6B8) and sets +0x8E0 |= 3 (1 active, 2 capture still possible); the card's
# end (0x40CD60) clears bit 1, and with bit 2 still set adds the bonus and the capture count (not in replays).
ADDR_SPELL_ID = [0x000A8D6C, 0x8DC]  # source: static disassembly, as above
ADDR_SPELL_FLAGS = [0x000A8D6C, 0x8E0]  # source: static disassembly, as above
SPELL_ACTIVE = 1
SPELL_CARD_COUNT = 175
SPELL_CARD_SIZE = 0x90
SPELL_CLEAR_OFFSET = 0x80  # the card's capture count (u32); trial count at 0x84

# Save data (score.dat), live in the save struct the static 0x4A8EBC points to (not the file buffer copy).
# Reimu A's practice table: scoredat.PRACTICE_SIZE entries, levels outer, stages inner; byte 5 is `unlocked`, which the
# Practice menu reads live. The next shot's table is scoredat.CLEAR_SIZE further, in scoredat.CHARAS order.
ADDR_PRACTICE_UNLOCK = [0x000A8EBC, 0x5AC]  # source: in-game poke (Normal Stage 3's `unlocked` at + 0x45 opened/locked it)
# Save struct + 0x2DDEA: one ending byte per shot (char * 3 + shot), bad endings 0-5 then good endings 6-11. A good ending
# on Normal+ sets bit 0x10, which is Extra unlocked for that shot (thcrap fix_extra_stage_relocking at 0x40EDE8 keeps it).
ADDR_EXTRA_UNLOCK = [0x000A8EBC, 0x2DDF0]  # source: static disassembly: every Extra menu tests bit 0x10 here (0x43CC17, 0x43D0EF, any-shot 0x439350)
EXTRA_UNLOCK_BIT = 0x10  # source: static disassembly, as above

# Code patch sites; each carries its original bytes in EXPECTED_BYTES.
ADDR_PRACTICE_STARTING_LIVES = 0x0001FA49  # source: static disassembly: the game init's Practice branch, `mov dword [0x4A5718], 9`; rewritten by PRACTICE_STARTING_LIVES_CODE so a Practice run starts with the lives from items
PRACTICE_STARTING_LIVES_CODE = lambda lives: bytes([0xC7, 0x05, 0x18, 0x57, 0x4A, 0x00, lives, 0, 0, 0])  # source: static disassembly; mov dword [lives], lives
ADDR_NORMAL_CONTINUE_LIVES = 0x0001FA38  # source: static disassembly: the run init's non-Practice branch stores esi (mov esi, 2 at 0x41F947, shared with an ANM interrupt) into lives; Cheat Engine saw it write lives on an Extra start. A continue re-runs the init too. Rewritten by NORMAL_CONTINUE_LIVES_CODE
NORMAL_CONTINUE_LIVES_CODE = lambda lives: bytes([0xB8, lives, 0, 0, 0, 0xEB, 0x17, 0x90])  # source: static disassembly; mov eax, lives; jmp 0x41FA56 (the Practice branch's mov [lives], eax); nop
ADDR_PRACTICE_STARTING_POWER = 0x0001FA68  # source: Cheat Engine: 0x41FA7D, in the run init's power block 0x41FA68-0x41FA98, wrote power on every run start and retry (stage 1 and Extra set 0 at 0x41FA8C/0x41FA94); the block's start is rewritten by PRACTICE_STARTING_POWER_CODE
PRACTICE_STARTING_POWER_CODE = lambda power: bytes([0xC7, 0x05, 0xE8, 0x56, 0x4A, 0x00, power, 0, 0, 0, 0xEB, 0x25])  # source: Cheat Engine; mov dword [power], power; jmp 0x41FA99 (past the block; its own branches only target 0x41FA85 and 0x41FA99)

# Item sounds (MoF initSoundHack): a code cave plays the sound ID the client writes to a spare dword, then zeroes it.
# Static disassembly; relocations are stripped, so the absolute addresses in the cave are fixed.
ADDR_CUSTOM_SOUND_ID = 0x000CAF00  # source: static disassembly: .data slack past its virtual end 0x4CAE40, mapped (page) and zero, never referenced
ADDR_SOUND_HACK_1 = 0x00029058  # source: static disassembly: call 0x44A340 (sound queue update) in the supervisor's per-frame calc 0x429030; becomes call cave
ADDR_SOUND_HACK_2 = 0x0008AF00  # source: static disassembly: zero slack past .text's end 0x48AE15, executable; holds SOUND_CAVE
SOUND_IDS = {"extend": 0x2C, "power": 0x1D, "ok": 0x0A, "trap": 0x25}  # source: static disassembly: sound table 0x4A34F0 -> se_extend, se_powerup, se_ok00; extend 0x420950 and item pickup 0x423ABA play the first two. trap: 0x25 se_invalid, the menu buzzer, played when any trap begins (-1 Life too, instead of 0x04 se_pldead00), so a trap reads as a trap, not a death
_SOUND_ID = (0x400000 + ADDR_CUSTOM_SOUND_ID).to_bytes(4, "little")
SOUND_HOOK = bytes.fromhex("e8 a3 1e 06 00")  # source: static disassembly; call 0x48AF00 (the cave), which tail-jumps to the replaced call's 0x44A340
SOUND_CAVE = (  # source: static disassembly
	bytes.fromhex("60 8b 35") + _SOUND_ID  # pushad; mov esi, [sound id]
	+ bytes.fromhex("85 f6 74 1d c7 05") + _SOUND_ID + bytes(4)  # test esi, esi; jz done; mov [sound id], 0
	+ bytes.fromhex("e8 c6 f2 fb ff")  # call 0x44A1E0: queue sound esi (what extend does)
	+ bytes.fromhex("83 3d 84 8d 4a 00 00 74 05 e8 62 5a f9 ff")  # if the HUD [0x4A8D84] is up, call 0x42098A: extend's tail redraws lives/pieces
	+ bytes.fromhex("61 e9 12 f4 fb ff")  # done: popad; jmp 0x44A340
)
EXPECTED_BYTES = {
	"ADDR_PRACTICE_STARTING_LIVES": bytes.fromhex("c7 05 18 57 4a 00 09 00 00 00"),  # mov dword [lives], 9
	"ADDR_NORMAL_CONTINUE_LIVES": bytes.fromhex("89 35 18 57 4a 00 eb 1b"),  # mov [lives], esi; jmp 0x41FA5B
	"ADDR_PRACTICE_STARTING_POWER": bytes.fromhex("a1 28 57 4a 00 83 f8 01 7e 13 83 f8"),  # mov eax, [stage]; cmp eax, 1; jle; cmp eax, 7 (start)
	"ADDR_SOUND_HACK_1": bytes.fromhex("e8 e3 12 02 00"),  # call 0x44A340
	"ADDR_SOUND_HACK_2": bytes(len(SOUND_CAVE)),
}

ADDRESS_TABLE = {name: value for name, value in globals().items() if name.startswith("ADDR_")}
