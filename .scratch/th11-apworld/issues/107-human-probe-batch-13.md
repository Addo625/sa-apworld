# 107: [human] Probe batch 13: locked choices in play

Status: done
Blocked by: None

Needs this branch's client (`105-locked-menu-choices`, or `dev` once merged) and a seed where something is locked: e.g. `examples/template.yaml` (Lunatic only at the start, one shot type). Connect, then start the game.

## R1 — the client's lock (105)
1. Title → **Start** → difficulty select. Press up/down a few times.
*The menu was completely locked as expected. What was not expected was that the first time I entered the menu, it defaulted to normal difficulty (UI only, of course). The rest of the times, Lunatic as expected*
2. Pick an open difficulty → character select: left/right. → shot select: up/down.
*Same as before*
3. Back out to the title → **Practice Start**: the same three screens.
*Same as before*
4. Title → **Option**: move the cursor through every row, change the BGM volume.
*Works smoothly!*
- **Paste:** on each screen, did the cursor skip the locked choices (yes/no)? Any moment it landed on one and jumped back (the ≤ 0.5 s window when a screen opens)? Did the Option screen behave normally? Any freeze?

## R2 — wrap on each screen (105)
The client writes the list only where the menu wraps (+F4 = 1); the code shows the title menu and character select setting it, not the difficulty or shot select. With Cheat Engine and `tools/ce/th11-menu.CT` (the client can stay connected):
1. On the difficulty select (from Start), the character select and the shot select: read `wrap (+F4)`.
*For all 3 menus, the value is 1* 
2. Title → **Extra Start** (if your save has it) → character and shot select: does the cursor stay off locked shots? (There the game's own locks stay, and the client only snaps.)
*It does stay off locked shots and characters*
- **Paste:** wrap per screen; the Extra observation. If a screen shows 0, R1 will have shown snap-back there instead of a skip.
*`wraps` still `1` this whole time*

## Decisions to confirm
- If the jump-back in the first half second bothers you, the follow-up is a small code patch that refills the list as the game clears it (105 Design 2).

## Outcome
- Claude 2026-12-26: skip, Option screen and Extra all as designed; wrap is 1 on all three selects. The first visit to each select opened on the game's remembered choice (Normal, Reimu, A) until the snap: fixed in 105 by writing unlocked choices into those remembered values on the screen before (`ADDR_LAST_DIFFICULTY`, `ADDR_LAST_CHARACTER`, `ADDR_LAST_SHOT`, static disassembly). Checked in game by 108 R1.
