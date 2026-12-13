# 99: th11's modules sit in world, game and client layers

Status: done
Blocked by: None

## Problem
The human finds it unclear which file does what. All 24 modules sat flat in `th11/`, and `Variables.py` mixed game facts (shots, stages) with the memory map (addresses, code patches).

## DoD
- `pytest worlds/th11/test -q` passes, with tests changed only in their imports and in the three spots the layout forces (below).
- `docs/code-map.md` names every module and what it owns.
- The built `.apworld` contains `game/` and `client/`.

## Design
- **World** (top level, Archipelago's own names): `__init__`, `Options`, `Items`, `Locations`, `Regions`, `Rules`, plus `data.py` (the game facts half of `Variables`).
- **`game/`**: `addresses` (the memory map half of `Variables`), `memory` (was `gameController`), `probe`, `state`, `patching`, `scoredat`, `perf`.
- **`client/`**: `context` (was `Client`), `detect`, `captures`, `receive`, `guard`, `traps`, `deathlink`, `ringlink`, `tracker`, `commands/`.
- Modules move whole; nothing is renamed inside them, and no shims are left behind, so each name has one home. (The plan's merges, detect+captures and deathlink+ringlink, were dropped: they'd rename call sites for little gain.)
- The rewrite was scripted (AST import rewriting, `Variables.X` → `data.X`/`addresses.X`).
- Forced test changes:
  - `test_state`'s write guard scans `rglob` (it scanned only the top folder, so it would have skipped the client);
  - the import-isolation test lists the new module paths;
  - one test's local variable `addresses` was renamed so it no longer shadows the module.
- `tools/scoredat.py` loads `th11/game/scoredat.py`.

## Test plan
- The whole suite: 481 passed, 12 skipped, the same as before.

## Steps
1. Split `Variables`. 2. Move modules (git mv). 3. Rewrite imports. 4. The forced test spots, the tool path. 5. `docs/code-map.md`. 6. Tests, build, install.

## Deferred
- 100: comments say what and why, without ticket and batch references.
