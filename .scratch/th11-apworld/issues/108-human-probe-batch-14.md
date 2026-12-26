# 108: [human] Probe batch 14: selects open on an unlocked choice

Status: ready-for-human
Blocked by: None

Needs the `105-locked-menu-choices` client and a seed where Normal and Reimu A are locked (`examples/template.yaml` starts on Lunatic with one random shot; if it gave you Reimu A, generate again). Start the game fresh (so the game's remembered choices are its defaults: Normal, Reimu, A), connect, then wait a second on the title.

## R1 — the first visit opens on an unlocked choice (105)
1. Title → **Start**: which difficulty is the cursor on when the screen appears?
2. Pick it → character select: which character? → shot select: which shot?
3. Back out to the title → **Practice Start**: the same.
4. Title → **Extra Start** (if your save has it): does its difficulty select still show only Extra?
- **Paste:** per screen, the choice it opened on, and whether you saw any jump.
- **Expected:** every select opens on an unlocked choice, no jump. A shot jump is still possible if you change character on the character select (the game then opens the shot select on A).
