# 106: [human] Probe batch 12: the menus' own disabled list

Status: done
Blocked by: None

**Setup: Cheat Engine and the game only, no Archipelago.** Close the client: while it's connected it moves the menu cursor itself, which would hide what the game does. Any branch, any save.
1. Start th11.exe. In Cheat Engine: open the process (`th11.exe`), then File → Load → `tools\ce\th11-menu.CT`.
2. The table follows the menu object through `[th11.exe+A8ECC]` and shows live values: cursor, choice count, title choice, depth, `disabled[0]`, `disabled[1]`, disabled count. To set a value, double-click it. **Don't freeze anything** (the list is per screen; a frozen count would also lock Start on the title).
3. After every "set", glance at the table: if a value jumps back on its own, say so.

## R1 — difficulty select: does the list make up/down skip? (105)
1. Title → **Start** → difficulty select. Put the cursor on Hard.
2. Note the table (the disabled count should be 0). - ~CONFIRMED, WORKS~
3. Set `disabled[0]` = 0, `disabled[1]` = 1, then the disabled count = 2 (that disables Easy and Normal; set the count last). - ~CONFIRMED, WORKS~
4. Press up and down a few times. - ~CONFIRMED, WORKS~
5. Optional: right-click the disabled count → *Find out what accesses this address*, press down once, then paste the instruction addresses it lists (I expect `th11.exe+591xx`, the move helper). - ~th11.exe+5916B | 0045916B - 8B B8 D4000000  - mov edi,[eax+000000D4]~

## R2 — leaving clears it (105)
1. From R1, press X (back) to the title, then Start again.
- **Paste:** the disabled count (expect 0).  - ~CONFIRMED, WORKS - 0~

## R3 — character and shot select (105)
1. Title → **Practice** → difficulty → character select. Set `disabled[0]` = 1, then the count = 1 (disables Marisa). Press left/right.
2. Pick Reimu → shot select. Set `disabled[0]` = 1, then the count = 1 (disables shot B). Press up/down.
- **Paste:** skipped yes/no on each screen, plus the table on each screen.
~CONFIRMED, BOTH WORK AS EXPECTED~
*Note: For most of these menus so far, disabled[0] started at 1 while disabled[1] is 0.* (Claude: a leftover from the title menu, which disables entry 1, Extra Start, on a save without a clear; the count was 0, so the game ignores it.)

## R4 — telling the Options screen apart (105, 48)
1. On the **Option** screen: the table.
2. On the difficulty select reached from **Start**, then **Practice**, then **Extra Start** (if your save has it): the title choice each time.
- **Paste:** the values, labeled by screen. If "menu object (P)" changes on the Option screen, say so.

**Results (human, 2026-12-25; Cheat Engine screenshots transcribed):** the menu object stayed `10667C40` on every screen, the Option screen included.

| Screen | cursor (+24) | choices (+2C) | title choice (+30) | depth (+B0) | disabled count (+F8) |
|---|---|---|---|---|---|
| Option | 0 | 5 | 6 | 1 | 0 |
| difficulty select from Game Start | 3 | 4 | 0 | 1 | 0 |
| difficulty select from Practice Start | 3 | 4 | 2 | 1 | 0 |
| difficulty select from Extra Start (unlocked with a cheat code) | 0 | 1 | 1 | 1 | 0 |

So the title choices are Start 0, Extra Start 1, Practice 2 and Option 6. The human's idea, adopted in 105: **whitelist** the three run starts (0, 1, 2) instead of blacklisting Option.

## Decisions to confirm
- Data-only first: the client rewrites the list every poll, and the old snap-back covers the first ≤ 0.5 s on a screen. A code patch that closes that window comes only if you notice it.
