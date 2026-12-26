# 109: [human] Probe batch 15: where do the selects open from?

Status: done
Blocked by: None

108 showed the selects still opening on Normal, Reimu, A. This tells apart "the client doesn't write" from "the game doesn't read what we think". Cheat Engine with `tools/ce/th11-menu.CT` (reload it: it has three new rows, `last difficulty`, `last character`, `last shot`).

## R1 — does the client write them? (105)
1. Start the game fresh, connect the client (the same seed as 108: Lunatic, Marisa C), wait 2 s on the title with the cursor on **Start**.
2. Read the three new rows.
```
3
1
0
```
3. Press Start: which difficulty does the screen open on? Read `last difficulty` again.
`Lunatic - Perfect!`
- **Paste:** the three values on the title (expected 3, 1, 2), the screen's opening choice, any error lines in the client log.

`So far, looks fixed`

## R2 — does the game open where the value says? (105)
1. Close the client (so it writes nothing). Fresh game, on the title.
2. In Cheat Engine set `last difficulty` = 3, then press Start.
3. Back to the title. Set `last character` = 1, then Start → pick a difficulty: which character does the character select open on?
4. On the character select, with the cursor on Marisa, set `last shot` = 2, then confirm Marisa: which shot does the shot select open on?
- **Paste:** each screen's opening choice, and whether a value changed back by itself before you pressed the button.
*All good here!*
## Outcome
- Claude 2026-12-26: fixed. R1: on the title the client wrote 3 (Lunatic) and 1 (Marisa), and Start opened straight on Lunatic. `last shot` read 0 there, as it should: it's only written on the character select, for the character under the cursor (the "expected 2" above was wrong). R2: the game opens each select on these values. 108 most likely ran a client started before the new apworld was installed; nothing in 109 points elsewhere. Not checked here: the character and shot selects opening with the client connected (the game reads the values, per R2, and the client writes the character, per R1).
