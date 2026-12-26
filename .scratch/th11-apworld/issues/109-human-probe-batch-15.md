# 109: [human] Probe batch 15: where do the selects open from?

Status: ready-for-human
Blocked by: None

108 showed the selects still opening on Normal, Reimu, A. This tells apart "the client doesn't write" from "the game doesn't read what we think". Cheat Engine with `tools/ce/th11-menu.CT` (reload it: it has three new rows, `last difficulty`, `last character`, `last shot`).

## R1 — does the client write them? (105)
1. Start the game fresh, connect the client (the same seed as 108: Lunatic, Marisa C), wait 2 s on the title with the cursor on **Start**.
2. Read the three new rows.
3. Press Start: which difficulty does the screen open on? Read `last difficulty` again.
- **Paste:** the three values on the title (expected 3, 1, 2), the screen's opening choice, any error lines in the client log.

## R2 — does the game open where the value says? (105)
1. Close the client (so it writes nothing). Fresh game, on the title.
2. In Cheat Engine set `last difficulty` = 3, then press Start.
3. Back to the title. Set `last character` = 1, then Start → pick a difficulty: which character does the character select open on?
4. On the character select, with the cursor on Marisa, set `last shot` = 2, then confirm Marisa: which shot does the shot select open on?
- **Paste:** each screen's opening choice, and whether a value changed back by itself before you pressed the button.
