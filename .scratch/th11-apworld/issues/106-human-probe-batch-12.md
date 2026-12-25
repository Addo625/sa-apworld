# 106: [human] Probe batch 12: the menus' own disabled list

Status: ready-for-human
Blocked by: None

**Setup: Cheat Engine and the game only, no Archipelago.** Close the client: while it's connected it moves the menu cursor itself, which would hide what the game does. Any branch, any save.
1. Start th11.exe. In Cheat Engine: open the process (`th11.exe`), then File → Load → `tools\ce\th11-menu.CT`.
2. The table follows the menu object through `[th11.exe+A8ECC]` and shows live values: cursor, choice count, title choice, depth, `disabled[0]`, `disabled[1]`, disabled count. To set a value, double-click it. **Don't freeze anything** (the list is per screen; a frozen count would also lock Start on the title).
3. After every "set", glance at the table: if a value jumps back on its own, say so.

## R1 — difficulty select: does the list make up/down skip? (105)
1. Title → **Start** → difficulty select. Put the cursor on Hard.
2. Note the table (the disabled count should be 0).
3. Set `disabled[0]` = 0, `disabled[1]` = 1, then the disabled count = 2 (that disables Easy and Normal; set the count last).
4. Press up and down a few times.
5. Optional: right-click the disabled count → *Find out what accesses this address*, press down once, then paste the instruction addresses it lists (I expect `th11.exe+591xx`, the move helper).
- **Paste:** the table from step 2. Does the cursor skip Easy and Normal (yes/no, any flicker)? Are they greyed out, or only skipped?

## R2 — leaving clears it (105)
1. From R1, press X (back) to the title, then Start again.
- **Paste:** the disabled count (expect 0).

## R3 — character and shot select (105)
1. Title → **Practice** → difficulty → character select. Set `disabled[0]` = 1, then the count = 1 (disables Marisa). Press left/right.
2. Pick Reimu → shot select. Set `disabled[0]` = 1, then the count = 1 (disables shot B). Press up/down.
- **Paste:** skipped yes/no on each screen, plus the table on each screen.

## R4 — telling the Options screen apart (105, 48)
1. On the **Option** screen: the table.
2. On the difficulty select reached from **Start**, then **Practice**, then **Extra Start** (if your save has it): the title choice each time.
- **Paste:** the values, labeled by screen. If "menu object (P)" changes on the Option screen, say so.

## Decisions to confirm
- Data-only first: the client rewrites the list every poll, and the old snap-back covers the first ≤ 0.5 s on a screen. A code patch that closes that window comes only if you notice it.
