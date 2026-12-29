# 113: Generation says when options change or cancel each other

Status: done
Blocked by: None

## Problem
Some option combinations were changed or ignored without a word. Testing 107 on 2026-12-26, the human sent `[Reimu A] Extra Stage` to a `by_shot_type` seed without `shot_type`: generation had quietly made it `by_character`, so the item did nothing and Extra stayed locked. Audit (2026-12-27):
- **A, changed silently:** A1 `by_shot_type` without `shot_type`/`difficulty_check` → `by_character`; A2 `normal_dynamic` + `difficulty_check` → `normal_static`; A3 `normal_dynamic` with an `easy` difficulty gate → `normal`; A4 `traps` > 0 with every weight 0 → no traps; A5 `key_lock_final_target: stage_6` also closes Extra.
- **B, changed with a warning already:** `utsuho_endings: shot_types` → `shot_type`; `koishi_endings` → Extra linear; the key pool and key locks lowered to fit; gates lowered to fit.
- **C, ignored silently:** `check_multiple_difficulty` without `difficulty_check`; `utsuho_shots` unless `utsuho_endings: shot_types`; Extra's gates without Extra; `key_lock_toll_stage` with no toll; every capture and key option without `spell_card_keys`; `progressive_stage`, `min_lives` and `stage_unlock` (but for an apart Extra) in normal modes.
- **D, not a problem:** `extra_stage: exclude` makes the client ignore Extra items; only an admin `/send` can deliver one.

## Decisions (human, 2026-12-27)
- A1–A4: a generation warning, and the client says on connect which stage items count.
- A5: keep the behaviour, warn.
- C: warn only when the ignored option is set away from its default, so the defaults stay quiet.

## DoD
`cd .ap; ..\.venv\Scripts\python -m pytest worlds/th11/test -q` → 0 failures, including `TestConflictWarnings` and `TestSetup`.

## Design
- `World.warn_conflicts` (from `generate_early`, after the goal's changes and A1/A2): A3, A4 and a table of C cases (condition, reason, options); an option warns when `value != default`.
- A1 and A2 warn where they change the option; A5 warns in `clamp_key_locks` (Practice mode, Extra on, a final lock left).
- Without `spell_card_keys`, the key pool and locks are 0 without the "lowered" warnings they used to print on defaults; C names any lock set on purpose.
- Client: `tracker.setup(slot_data)` → e.g. `Seed: practice, stages: [Reimu] Next Stage / [Marisa] Next Stage, Extra: [Reimu] Extra Stage / [Marisa] Extra Stage`, logged on every Connected. Slot data holds the settled values, so it shows what the seed really uses.

## Test plan
- Default options (keys on): no warning at all.
- One case per A and C item → its warning text; the same options left at their defaults → no "does nothing"; `stage_unlock` in normal mode with an apart Extra → no warning.
- `setup`: defaults, `by_character` + apart, linear (progressive / not / normal mode), `by_shot_type`.

## Steps
1. Warnings, the client line, tests.

## Deferred
- None.
