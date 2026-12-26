# 105: Locked choices can't be selected in any menu (the game's own disabled list, not a snap-back)

Status: done
Blocked by: None

## Problem
The guard (16/38) writes `ADDR_MENU_CURSOR` back every 0.5 s poll, so the cursor visibly lands on a locked difficulty, character or shot and snaps back. Playing Nepley's TH6 rando side by side (2026-12-25), the human found theirs feels properly locked and named this the top UX priority. It's also why the Options screen fights the cursor (48): the guard keys on `ADDR_MENU`, which turns out to be the menu depth, and the Options screen is depth 1 too.

## Static findings (th11.exe v1.00a, SHA-256 2978B17F…8813, base 0x400000)
- The title-menu object (`[0x4A8ECC]`, built at `0x439420`) embeds a **cursor struct at +0x24**:

  | Offset | Struct offset | Meaning |
  |---|---|---|
  | +0x24 | +0x00 | cursor (`ADDR_MENU_CURSOR`) |
  | +0x28 | +0x04 | previous cursor |
  | +0x2C | +0x08 | number of choices |
  | +0x30.. | +0x0C.. | cursor stack, one int per depth (+0x30 = the title choice that opened this screen) |
  | +0xB0 | +0x8C | depth (what we call `ADDR_MENU`: title 0, difficulty 1, character 2, shot 3) |
  | +0xB4.. | +0x90.. | **disabled choices**, int32 indexes |
  | +0xF8 | +0xD4 | **number of disabled choices** |
  | +0xF4 | +0xD0 | wrap-around flag |

- **The move helper `0x459160`** (called with ±1 on up/down for every menu built on this struct) adds the step, wraps, then loops over the disabled list (`0x4591B8`): a disabled cursor takes another step in the same direction. So a disabled choice is skipped by the game itself; the cursor never lands on it.
- The game already uses this: the title menu (`0x43A0BC`) disables entry 1, Extra Start, when no shot has cleared the game (`0x439350`); in Extra mode the character select (`0x43CC58`, `0x43CCAE`) and the shot select (`0x43D14C`…`0x43D24C`) disable characters and shots without the Extra bit (`+0x2DDF0`, bit 0x10).
- **Lifetime:** going one menu deeper (`0x4590F0`, `mov [eax+0xd4], 0` at `0x459116`) or back (`0x459130`, at `0x459158`) clears the list. Each screen's first frame then adds its own entries.

## Design
1. **Data only, no code patch:** while the menu sits on difficulty, character or shot select, the client writes the locked indexes to +0xB4.. and their count to +0xF8. It keeps any entries the game added itself (Extra mode), so the result is the union of those and ours.
   - **Window:** from entering a screen until the next poll (≤ 0.5 s), the list is empty, so `guard.correct`'s snap stays as the fallback. A cursor already on a locked choice when the screen opens is moved once, as today.
   - **Options screen (folds in 48):** whitelist the run starts by the stack's title choice at +0x30 (106 R4: Start 0, Extra Start 1, Practice 2; Option 6), the human's idea. Extra Start's difficulty select (one choice) is left alone too.
   - **No hang:** the move helper (`0x459160`) loops forever when a move has nothing to land on: with every choice disabled, or with wrap off (+0xF4 = 0, the cursor clamps) and a disabled edge choice. So ours are written only while the menu wraps and one choice stays open; otherwise the snap alone guards.
2. **Later, only if the window shows in play:** add a code cave at `0x459116`/`0x459158` that refills the list from a client-written table as the game clears it. Ticket after 106.

## DoD
`cd .ap; ..\.venv\Scripts\python -m pytest worlds/th11/test -q` → 0 failures, including the tests below; then a probe batch request confirms in game that up/down skips locked difficulties, characters and shots with no flicker, and the Options screen is left alone.

## Test plan
- `guard.disabled(state, difficulties, shots)` → the index list for the current screen: difficulty → indexes outside `difficulties`; character → characters with no unlocked shot; shot → this character's locked shots; Options screen, title, in game → `None` (write nothing).
- The write: `FakeMemory` with a menu object → `+0xB4..` holds the indexes and `+0xF8` the count; entries already there (Extra mode) are kept, not duplicated; more than 16 entries is impossible (at most 4 choices).
- `guard.correct` unchanged as the fallback; a test that the Options screen (title choice at +0x30 = Option) gets neither a correction nor a list.
- The addresses (`ADDR_MENU_DISABLED = [ADDR_MENU_PTR, 0xB4]`, `ADDR_MENU_DISABLED_COUNT = [ADDR_MENU_PTR, 0xF8]`, `ADDR_MENU_TITLE_CHOICE = [ADDR_MENU_PTR, 0x30]`) join `ADDRESS_TABLE`, so the write guard test covers them.

## Steps
1. 106: confirm in game with Cheat Engine (`tools/ce/th11-menu.CT`) that a written list makes up/down skip, and read the Options screen's +0x30.
2. Addresses, `guard.disabled`, the write in the menu step, tests.
3. Replace 46 (its cave plan is no longer needed) and 48 (done here).

## Deferred
- The refill cave (Design 2), only if the ≤ 0.5 s window is noticeable.
- Greying the locked choices: unknown whether the game greys disabled entries or only skips them (106 R1 looks).

## Comments
- 2026-12-25 Claude: static search done (capstone on the human's v1.00a `th11.exe`), see findings. Tooling lives in the session scratchpad, not the repo.
- 2026-12-25 Claude: 106 confirmed skip, clearing and the title choices. Built: `guard.choices` (whitelist), `guard.disabled`, `guard.merge` (keeps the game's own entries through a memo of what we wrote; never every choice; only with wrap), `TouhouContext.guard_menu` writes the entries then the count. The README's "set the volume before connecting" note is gone. In-game check: 107 R1. The refill cave stays deferred (Design 2).
- 2026-12-26 Claude: code review fixes (PR #17). The list is never written in Extra mode, the only place the game adds its own entries: our write could land before its first frame, and the union could disable every choice (a hang). There the snap alone guards, and it avoids the game's own entries. `guard_menu` reads the state again before writing (the earlier steps await the server) and writes only when the menu's choice count is the screen's (difficulty 4, character 2, shot 3). The memo is gone: the list is simply ours, and a stale one is replaced. Write failures (menu closed) no longer abort the poll.
- 2026-12-26 Claude: 107 R1: the first visit to each select opened on the game's remembered choice (Normal, Reimu, A), then snapped. Each select opens through `0x40DF10` on a remembered value: the difficulty on `0x4A3824` (4+ = Extra, read as Normal), the character on `0x4C325C`, the shot on `0x4C3260` (same character as last time, else A). `guard.remembered` points them at unlocked choices on the screen before: the difficulty on the title (not with the cursor on Extra Start, whose confirm sets 4), the character on the title and difficulty select, the shot on the character select for the character under the cursor. Check: 108 R1.
