# 108: [human] Probe batch 14: selects open on an unlocked choice

Status: done
Blocked by: None

Needs the `105-locked-menu-choices` client and a seed where Normal and Reimu A are locked (`examples/template.yaml` starts on Lunatic with one random shot; if it gave you Reimu A, generate again). Start the game fresh (so the game's remembered choices are its defaults: Normal, Reimu, A), connect, then wait a second on the title.

## R1 — the first visit opens on an unlocked choice (105)
1. Title → **Start**: which difficulty is the cursor on when the screen appears?
*Normal, only Lunatic unlocked*
2. Pick it → character select: which character? → shot select: which shot?
*Reimu - only Marisa unlocked. Shot A, only C unlocked*
3. Back out to the title → **Practice Start**: the same.
*The same*
4. Title → **Extra Start** (if your save has it): does its difficulty select still show only Extra?
*Extra has its own internal lock - shows only Extra and only Marisa C*
- **Paste:** per screen, the choice it opened on, and whether you saw any jump.
- **Expected:** every select opens on an unlocked choice, no jump. A shot jump is still possible if you change character on the character select (the game then opens the shot select on A).

## Outcome
- Claude 2026-12-26: not fixed: every select still opened on Normal, Reimu, A. The installed apworld (16:11) holds `guard.remembered`, and the disassembly says Start and Practice open the difficulty select on `[0x4A3824]` (`0x43A4F3` → `0x43A585` → `0x43A5A2` → `0x40DF10`, which only clamps). So either the client doesn't write on the title or the game doesn't read what we think. 109 tells them apart.
