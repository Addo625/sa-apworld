# Address provenance

Where each address in th11/game/addresses.py came from, verbatim as it stood before the comments were shortened.

Conventions of the original notes:

- Numbers in parentheses, or bare (`source: 40`), are ticket numbers in `.scratch/th11-apworld/`.
- "probe 06 Sx" = verified against ticket 06's /probe capture of state Sx (fixtures in test/test_state.py).
- "probe 32 Rn" / "probe batch 44 Rn" = request Rn of that `[human] Probe batch` ticket.
- thprac = touhouworldcup/thprac thprac_th11.cpp; Globals struct at 0x4A56E0.
- A None entry was not sourced yet (its TODO marked it not reached in 06).

Each entry is `NAME: original comment`; block comments are quoted as they stood above their group.

## General

```
ADDR_MENU_PTR: source: probe 06 S0-S2, S9: menu object ptr, 0 in play but also 0 on some menus (S8b); not a game mode
ADDR_ENEMY_MANAGER: source: thprac enemy manager ptr; probe 06 S8b: 0 outside a stage, so non-zero = in a stage
ADDR_MENU: source: probe 06 S0-S2, S9 (menu ptr + 0xB0)
ADDR_MENU_CURSOR: source: probe 06 S1/S1b (Normal 1, Lunatic 3)
MENU_DIFFICULTY: source: probe 06 S1/S1b: difficulty select, cursor Easy 0 .. Lunatic 3
MENU_CHARACTER: source: probe 32 R6 M1: character select, cursor Reimu 0, Marisa 1; ADDR_CHARACTER follows it
MENU_SHOT: source: probe 32 R6 M1: shot select, cursor A 0 .. C 2 for ADDR_CHARACTER; ADDR_SHOT_TYPE set on confirm
ADDR_MENU_CHOICES: source: static disassembly (move helper 0x459160 reads [eax+8]); probe 106 R4: difficulty 4, Extra's difficulty 1, Option 5
ADDR_MENU_TITLE_CHOICE: source: static disassembly (cursor stack, one int per depth); probe 106 R4: the title entry that opened the screen
MENU_TITLE_RUNS: source: probe 106 R4: Start 0, Extra Start 1, Practice Start 2; Option 6 is also depth 1
ADDR_MENU_DISABLED: source: static disassembly (move helper loop 0x4591B8; Extra Start 0x43A0BC, Extra-mode character 0x43CC58 and shot 0x43D14C); probe 106 R1/R3: written indexes are skipped
ADDR_MENU_DISABLED_COUNT: source: static disassembly (0x45916B, confirmed by Cheat Engine in probe 106 R1); probe 106 R2: cleared on every screen change (0x459116, 0x459158)
ADDR_MENU_WRAP: source: static disassembly: set 1 by the title menu (0x43943C) and character select (0x43CB3A); 0 clamps the cursor, and a disabled choice at the clamped edge loops forever
ADDR_LAST_DIFFICULTY: source: static disassembly: Start and Practice Start open the difficulty select on it through 0x40DF10 (0x43A5A2; 4 and up = Extra, read as Normal 1); Extra Start sets 4 (0x43A534); confirm writes it (0x43CB23); probe 107 R1: the first visit opened on Normal
ADDR_LAST_CHARACTER: source: static disassembly: the character select opens on it (0x43CB30); character confirm writes it (0x43CFBC)
ADDR_LAST_SHOT: source: static disassembly: the shot select opens on it when the character is the last one (0x43D026), else on A (0x43CFE1)
MENU_DISABLED_MAX: source: static disassembly: the list runs from +0xB4 up to the wrap flag at +0xF4
ADDR_GAME_FLAGS: source: probe 06: 0x10 in Practice play (S3-S7, S11), 4 on character select (S2), 0 in Extra (S10); probe 32 R8: 0x20 in title demos, 0 in a normal run, 0x14 at a Practice Game Over
ADDR_STAGE: source: probe 06 S3-S10: 1-6, Extra = 7
ADDR_DIFFICULTY: source: probe 06 S3-S11: Easy 0 .. Lunatic 3, Extra 4; set on confirm, not on cursor move
ADDR_CHARACTER: source: probe 06 S2-S7: Reimu 0, Marisa 1
ADDR_SHOT_TYPE: source: probe 06 S2-S7: A 0, B 1, C 2
ADDR_IS_BOSS_PRESENT: source: 06 /bossrec + /bosswatch stages 1, 2, 5, 6: boss object ptr, non-zero while a midboss or boss is up
ADDR_REPLAY_MGR_PTR: source: thprac REPLAY_MGR_PTR; probe 32 R8: non-zero in real play too, so not a demo flag
```

## Resources

Block comment: `Resources; outside a run these hold leftovers from the last run or the title demo (probe 06 S1, S9).`

```
ADDR_LIVES: source: probe 06 S3-S11; -1 = game over (S10)
ADDR_LIFE_PIECES: source: probe 06 S6, S11b
ADDR_POWER: source: probe 06 S4-S12: units of 0.05, max 80 (4.00), a bomb costs 20
ADDR_SCORE: source: probe 06 S4-S11: stored /10
ADDR_CONTINUES: source: thprac Globals.continues (offset 0x5C); 0 in every 06 probe, no continue used
```

## Player movement speeds

Block comment:

```
Player movement speeds, D = diagonal. Unlike MoF's floats (player + 0x3D4..0x3E0), SA keeps int32 = speed x 128:
the player init (0x42F8A0) scales the shot's .sht floats (+0x10..+0x1C, sht ptr at player + 0x92C) by 128.0
into player + 0x890..0x89C, and the movement code (0x4303AD) reads the focus pair while player + 0x8D20 is set.
```

```
ADDR_PLAYER_PTR: source: thprac `#define player (*(Player**)0x4a8eb4)`; static (35): the 0x8D24-byte player's constructor stores it here (0x42F852)
ADDR_SPEED_NORMAL: source: static disassembly (35), as above; P3-style poke in probe batch 44 R4
ADDR_SPEED_FOCUS: source: static disassembly (35)
ADDR_SPEED_NORMAL_D: source: static disassembly (35)
ADDR_SPEED_FOCUS_D: source: static disassembly (35)
```

## Player state

Block comment:

```
The player calc 0x431070 switches on this (table 0x431BA4): 0 respawn, 1 play, 2 dying, 4 hit. A bullet's hit routine
0x432A90 sets 4; in 4 the bomb key deathbombs (back to 1), else once player + 0x948 >= 8 frames 0x4327D0 takes the life.
```

```
ADDR_PLAYER_STATE: source: static disassembly (36), as above TODO(44 R5)
PLAYER_STATE_PLAY: source: 36, as above
PLAYER_STATE_HIT: source: 36, as above
```

## Spell captures

Block comment:

```
Spell captures: the save's spell history, live in the save struct like ADDR_PRACTICE_UNLOCK. The CR chunk's card
records follow its practice table (ThScoreFileConverter Th10.SpellCard: name[0x80], clear count, trial count, ID,
level); the 6 CR chunks' sizes (0x664 + 175 x 0x90 = scoredat.CLEAR_SIZE) and the saves' decoded records confirm the
layout (IDs 0-174 in order, Kisume's Lunatic card at 1). The next shot's records are scoredat.CLEAR_SIZE further.
```

```
ADDR_SPELL_CARDS: source: save layout (24), chunk + 0x664 at the live offset ADDR_PRACTICE_UNLOCK uses (chunk + 8); static 0x40CE4C: the capture handler adds 1 at + id * 0x90 + 0x80 the moment a card ends captured
```

## Running spell card

Block comment:

```
The running spell card (66): the spell-card object [0x4A8D6C]. Declaring a card (0x40C650, from the ECL handler at
0x415BF1) stores its ID at +0x8DC (0x40C6B8) and sets +0x8E0 |= 3 (1 active, 2 capture still possible); the card's
end (0x40CD60) clears bit 1, and with bit 2 still set adds the bonus and the capture count (not in replays).
```

```
ADDR_SPELL_ID: source: static disassembly (66), as above
ADDR_SPELL_FLAGS: source: static disassembly (66), as above
SPELL_CLEAR_OFFSET: the card's capture count (u32); trial count at 0x84
```

## Save data (score.dat)

Block comment:

```
Save data (score.dat), live in the save struct the static 0x4A8EBC points to (not the file buffer copy).
Reimu A's practice table: scoredat.PRACTICE_SIZE entries, levels outer, stages inner; byte 5 is `unlocked`, which the
Practice menu reads live. The next shot's table is scoredat.CLEAR_SIZE further, in scoredat.CHARAS order.
```

```
ADDR_PRACTICE_UNLOCK: source: probe 32 R7 (poking Normal Stage 3's `unlocked` at + 0x45 opened/locked it)
```

Block comment:

```
Save struct + 0x2DDEA: one ending byte per shot (char * 3 + shot), bad endings 0-5 then good endings 6-11. A good ending
on Normal+ sets bit 0x10, which is Extra unlocked for that shot (thcrap fix_extra_stage_relocking at 0x40EDE8 keeps it).
```

```
ADDR_EXTRA_UNLOCK: source: probe 32 R1 failed (ST bytes), so static disassembly (33): every Extra menu tests bit 0x10 here (0x43CC17, 0x43D0EF, any-shot 0x439350)
EXTRA_UNLOCK_BIT: source: 33, as above
```

## Code patch sites

Block comment: `Code patch sites; each carries its original bytes in EXPECTED_BYTES.`

```
ADDR_PRACTICE_STARTING_LIVES: source: static (49): the game init's Practice branch, `mov dword [0x4A5718], 9`; rewritten by PRACTICE_STARTING_LIVES_CODE so a Practice run starts with the lives from items
PRACTICE_STARTING_LIVES_CODE: source: 49; mov dword [lives], lives
ADDR_NORMAL_CONTINUE_LIVES: source: static disassembly (34): the run init's non-Practice branch stores esi (mov esi, 2 at 0x41F947, shared with an ANM interrupt) into lives; Cheat Engine (80) saw it write lives on an Extra start. A continue re-runs the init too. Rewritten by NORMAL_CONTINUE_LIVES_CODE
NORMAL_CONTINUE_LIVES_CODE: source: 34; mov eax, lives; jmp 0x41FA56 (the Practice branch's mov [lives], eax); nop
ADDR_PRACTICE_STARTING_POWER: source: Cheat Engine (80): 0x41FA7D, in the run init's power block 0x41FA68-0x41FA98, wrote power on every run start and retry (stage 1 and Extra set 0 at 0x41FA8C/0x41FA94); the block's start is rewritten by PRACTICE_STARTING_POWER_CODE
PRACTICE_STARTING_POWER_CODE: source: 80; mov dword [power], power; jmp 0x41FA99 (past the block; its own branches only target 0x41FA85 and 0x41FA99)
```

## Item sounds

Block comment:

```
Item sounds (MoF initSoundHack): a code cave plays the sound ID the client writes to a spare dword, then zeroes it.
Static disassembly (40); relocations are stripped, so the absolute addresses in the cave are fixed. TODO(32 R9)
```

```
ADDR_CUSTOM_SOUND_ID: source: 40: .data slack past its virtual end 0x4CAE40, mapped (page) and zero, never referenced
ADDR_SOUND_HACK_1: source: 40: call 0x44A340 (sound queue update) in the supervisor's per-frame calc 0x429030; becomes call cave
ADDR_SOUND_HACK_2: source: 40: zero slack past .text's end 0x48AE15, executable; holds SOUND_CAVE
SOUND_IDS: source: 40: sound table 0x4A34F0 -> se_extend, se_powerup, se_ok00; extend 0x420950 and item pickup 0x423ABA play the first two. trap: 0x25 se_invalid, the menu buzzer, played when any trap begins (84; human decision Q2 for -1 Life, was 43's 0x04 se_pldead00), so a trap reads as a trap, not a death
SOUND_HOOK: source: 40; call 0x48AF00 (the cave), which tail-jumps to the replaced call's 0x44A340
SOUND_CAVE: source: 40
```

The SOUND_CAVE instruction comments and the EXPECTED_BYTES comments carry no provenance and stay unchanged in the file.

## Module docstring (original)

```
Addresses for th11.exe v1.00a, relative to the image base 0x400000 (MoF style).
A list is a pointer chain [base, off, ...]; None is not sourced yet (its TODO marks it not reached in 06).
"probe 06 Sx" = verified against ticket 06's /probe capture of state Sx (fixtures in test/test_state.py).
thprac = touhouworldcup/thprac thprac_th11.cpp; Globals struct at 0x4A56E0.
```
