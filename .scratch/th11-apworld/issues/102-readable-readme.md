# 102: A README players can read

Status: done
Blocked by: None

## Problem
The README is the release's front page, and it read as notes: options as dense paragraphs, no list of client commands, and outdated claims (Death Link "not implemented", Normal-mode continues "need ticket 34", which is done). Traps, RingLink, `min_lives`/`limit_lives` and `/launch` were missing. The Stutters and Wine/macOS sections are for us, not for players.

## DoD
README on main: getting started, how it works, locations, items (table), options (table, keys as in `examples/th11.yaml`), client commands (table matching `TestPlayerCommands.test_only_player_commands`), tracker, development, building. No Stutters or Linux/macOS section; nothing says Death Link or continues are unimplemented.

## Test plan
- Every option key named in the README exists in `TH11Options` (checked by hand against `Options.py`).
- Every command in the table is a player command on main.

## Steps
1. Rewrite the player sections; keep Development and Building as they were.

## Deferred
- None.
