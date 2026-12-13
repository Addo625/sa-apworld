# 101: players get a client without dev commands; the dev commands live on a `dev` branch

Status: done
Blocked by: None

## Problem
The released client carried the tools used to build it: memory probes (`/probe`, `/memsearch`, `/peek`, `/poke`, `/ptrscan`, `/playerfloats`), write logging (`/writelog`), the stutter trace (`/perf`) and a test kill (`/receivedeath`). Players see them in `/help`, and `/poke` can write anywhere in the game. The human wants the player's client (`main`) free of them, and the dev tools kept on a `dev` branch.

## DoD
- `main`: no dev command in `TouhouClientProcessor`, no `perf` or write-log code in the client, no dev tools in `tools/`; the whole suite passes.
- `dev` = `main` + one commit: the dev commands and tools are back, and the whole suite (dev tests included) passes there.
- `dev`'s commit adds files only, plus the two lines in `client/commands/__init__.py` that register the dev commands. So `git merge main` into `dev` conflicts only if those lines change.

## Design
- **Kept for players:** `/tracker`, `/messages`, `/itemsound`, `/launch`, the link commands, `/limits`, `/selftest` (the README tells players to run it) and the build line on attach. `/selftest` and `log_build` move from `debug.py` to `commands/selftest.py`.
- **`game/probe.py` → `game/entries.py`:** its core (resolve, read and write table entries) is how the client touches the game. The dev helpers (`format_probe`, `memsearch`, `ptrscan`, `parse_address`, `parse_pattern`, `float_candidates`, the write log) move to `dev/probe.py`. `addresses.PROBE_TABLE` becomes `ADDRESS_TABLE`: in prod it's the list of entries a write may target.
- **`dev/` (dev branch only):** `commands.py` (`DevCommands`), `probe.py`, `perf.py`, `hooks.py`.
  - The instrumentation is no longer in the client's code: `hooks.install()` wraps the client's methods (`poll`, its traced steps, `read_state`, `tracker_lines`) and `gameController.write_bytes`/`suspended` the first time `/perf` or `/writelog` turns on. Off, it costs nothing; never turned on, nothing is wrapped.
  - Dropped: the "Run start (stage N)…" line `/writelog` added to `apply_items`. It was a one-off for a probe batch; re-adding it would need a hook inside that method.
- **Tools:** `tools/frametimes.py` and `tools/scoredat.py` (save decoder, memsearch patterns, `--repair`) go to `dev`. Docs that explain them (README's measuring paragraph, code map) say they're on `dev`.

## Test plan
- `main`: the whole suite. The probe/perf/write-log/receivedeath tests move to `dev`'s `test_dev.py`.
- `dev`: `test_dev.py` covers each moved helper as before, plus:
  - `hooks.install()` wraps once (installing twice traces each step once);
  - with `/perf` on, a `poll` records `poll`, `read_state` and the traced steps; a game freeze records `suspend`; a write records `write`;
  - `/writelog on` logs each write with its callers;
  - `TouhouClientProcessor` has every dev command on `dev`, none on `main` (a test on `main`).

## Steps
1. `entries.py`, `ADDRESS_TABLE`; `selftest.py`; strip perf/write-log from the client. 2. `dev/` package and `test_dev.py`. 3. Tests on the dev tree; commit `main`'s part; tests on it alone. 4. `dev` branch with the dev commit; tests. 5. Docs; PR into main; push `dev`.

## Deferred
- None.
