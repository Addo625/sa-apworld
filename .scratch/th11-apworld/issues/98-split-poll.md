# 98: Client.poll reads as a list of named steps

Status: done
Blocked by: None

## Problem
The human finds the code hard to read, `Client.poll` first: one ~128-line function did stage tracking, spell cards, check detection, captures, the menu guard, items, unlocks, traps, DeathLink, RingLink and code patches.

## DoD
- `pytest worlds/th11/test -q` passes with **no test changed** except the new `perf.traced` test (the refactor's guard).
- `poll` is about 40 lines: each line one step, in the order they always ran.

## Design
- Steps, as methods: `track_stage`, `track_cards`, `announce_stage`, `collect_checks`, `guard_menu`, `server_counts`, `apply_items`, `queue_traps`, `store_counts`, `run_traps`, `run_links`, `patch_code` (with the existing `unlock_extra`/`unlock_practice`, `detect_captures`, `patch_*`).
- What a tick read is handed from step to step in a `Tick` dataclass: controller, prev, state, lower, shots, received, stage_continues.
- The order of every read, write, sound and server message is unchanged. `names` is read again after the awaits, as before.
- The steps that touch the game carry `@perf.traced`, so a `/perf` trace (95) names the step a stutter overlaps.

## Test plan
- The whole suite unchanged (481 with the new test). `test_perf.test_traced_names_the_step`: off → plain call; on → a span named after the function.

## Steps
1. Split `poll`. 2. `perf.traced` on the game-touching steps. 3. Tests, install.

## Deferred
- None. Next: 99 (module layout), 100 (comments).
