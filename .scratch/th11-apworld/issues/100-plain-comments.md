# 100: comments say what and why, without ticket and batch references

Status: done
Blocked by: None

## Problem
The human finds the code hard to read because of comment noise: comments and docstrings in production code were full of provenance ("(49, 80)", "batch 58 R5", "probe 32 R6 M3", "Q2", "TODO(32 R9)").

## DoD
- No ticket, batch, probe-state or question references left in comments or docstrings under `th11/` outside `th11/test/` (the two left are inside log messages, which are strings).
- Only comments and docstrings changed: every changed file's AST, docstrings removed, equals the old one.
- `pytest worlds/th11/test -q` passes unchanged (481).
- No provenance is lost: `docs/addresses.md` keeps every original `addresses.py` comment verbatim.

## Design
- A reference that stood for a reason became the reason in a few words ("(they would double the lives)", "a torn hook write crashed the game"); one that added nothing was dropped.
- `game/addresses.py`:
  - each `source:` names the kind of evidence (in-game probe, static disassembly, thprac, Cheat Engine, save layout) and keeps what the code needs (units, ranges, meanings);
  - the full history moved to `docs/addresses.md`;
  - `TODO(44 R5)` became "not yet confirmed in game";
  - `TODO(32 R9)` (the sound cave's in-game check) was dropped, since item sounds play in game.
- Tests keep their references: they document the regression each one guards. `ponytail:` comments stay, de-referenced.

## Test plan
- The AST comparison against 99 (docstrings stripped): no file differs in code.
- The whole suite: 481 passed, 12 skipped.

## Steps
1. `docs/addresses.md` from the original comments. 2. Rewrite comments and docstrings in the 18 production files. 3. AST check, tests, install.

## Deferred
- None.
