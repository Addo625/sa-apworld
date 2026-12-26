# 110: One branch: the dev commands ship hidden behind /devmode

Status: done
Blocked by: None

## Problem
101 kept the dev commands on a `dev` branch (`main` + one commit). Every shared fix then needs two PRs: 105 had to be cherry-picked onto main as #18 because its branch started from dev. The human asked for one codebase.

## DoD
`cd .ap; ..\.venv\Scripts\python -m pytest worlds/th11/test -q` → 0 failures. On main, a fresh client's `/help` lists only the gameplay commands (`TestPlayerCommands`); `/probe` is an unknown command until `/devmode`, after which all nine dev commands work.

## Design
- `th11/dev/`, `test_dev.py`, `tools/frametimes.py` and `tools/scoredat.py` come back to main as they are on dev.
- `DevCommands.__init__` drops its own commands from the instance's `commands` dict, which AP uses for dispatch, `/help` and the unknown-command list. `/devmode` isn't a command: `_error_unknown_command` catches it and restores the full dict. Per client, until it closes; there's no off.
- Kept public: `/selftest` (the README sends players to it) and `/limits` (a gameplay setting).
- Considered and dropped: a player build without `th11/dev/` plus a dev build. It keeps the dev code out of players' hands but needs two apworlds and a `dev` switch on the install script; the human preferred the hidden command. The cost: anyone who types `/devmode` gets `/poke`, which writes anywhere in the game.

## Test plan
- Fresh processor: commands beyond AP's = the ten gameplay ones; `/help` names neither `/probe` nor `devmode`.
- `/probe` → "Could not find command probe"; `/devmode` → the gameplay ones plus `DEV_COMMANDS`, `/poke` in `/help`.
- `/devmode` on one processor leaves a new one hidden.
- `DEV_COMMANDS` = the nine dev commands.

## Steps
1. Bring the dev files from `origin/dev`.
2. The gate in `DevCommands`, the tests, README and code map.
3. Human: merge, then retire the `dev` branch (and close #17, since #18 carries 105 to main).

## Deferred
- None.
