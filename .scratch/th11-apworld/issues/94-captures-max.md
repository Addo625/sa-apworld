# 94: captures_per_stage takes "max", capped at each stage's spell cards

Status: done
Blocked by: None

## Problem
`captures_per_stage` was capped per stage at the fewest cards any difficulty has (2/4/4/4/5/6), and there was no way to ask for "all of them". The human gave the stages' card counts: 3/4/4/4/5/6, and 13 in Extra.

## Decisions
- The caps are now the stage's cards, 3/4/4/4/5/6, a hard cap on any number asked. `max` (a `NamedRange` name, = 6) puts every stage at its cap.
- Extra stays without capture checks (its 13 IDs stay reserved); human's call, 2026-12-12.
- Stage 1's third card is Kisume's, Hard/Lunatic only. Practice always keeps Lunatic open (`guard.unlocked_difficulties`), but `normal_dynamic` may force Normal, so it keeps stage 1 at 2.
- One function, `captures.captures_per_stage(slot_data)`, gives the counts to generation, the client and the tracker.

## DoD
- `pytest worlds/th11/test -q` passes with the tests below; a YAML with `captures_per_stage: max` generates.

## Test plan
- `test_captures.TestCapturesMax`: `max` → 2 × 26 capture locations, Stage 1 - Capture 3 among them, the pool fills.
- `TestCapturesCapped`: 5 → `[3, 4, 4, 4, 5, 5]`.
- `TestCapturesNormalDynamic`: `max` in normal_dynamic → `[2, 4, 4, 4, 5, 6]`.
- `TestCapturesSlotData`: `captures_per_stage` from slot_data (practice, normal_dynamic, keys off); the client's `capture_location` sends Stage 1 - Capture 3.

## Steps
1. `Variables.CAPTURE_CAPS`, `captures.capture_caps`/`captures_per_stage`. 2. `Options.CapturesPerStage` → `NamedRange` with `max`. 3. `__init__`, `tracker`, `capture_location` use it. 4. Docs (option docstring, example YAML, spec). 5. Tests, install.

## Deferred
- Extra capture checks (13), if ever wanted: new locations, logic, tracker and client.
