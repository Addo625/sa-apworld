# 107: [human] Probe batch 13: locked choices in play

Status: ready-for-human
Blocked by: None

Needs this branch's client (`105-locked-menu-choices`, or `dev` once merged) and a seed where something is locked: e.g. `examples/template.yaml` (Lunatic only at the start, one shot type). Connect, then start the game.

## R1 — the client's lock (105)
1. Title → **Start** → difficulty select. Press up/down a few times.
2. Pick an open difficulty → character select: left/right. → shot select: up/down.
3. Back out to the title → **Practice Start**: the same three screens.
4. Title → **Option**: move the cursor through every row, change the BGM volume.
- **Paste:** on each screen, did the cursor skip the locked choices (yes/no)? Any moment it landed on one and jumped back (the ≤ 0.5 s window when a screen opens)? Did the Option screen behave normally? Any freeze?

## Decisions to confirm
- If the jump-back in the first half second bothers you, the follow-up is a small code patch that refills the list as the game clears it (105 Design 2).
