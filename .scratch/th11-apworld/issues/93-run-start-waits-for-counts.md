# 93: a Practice run started before the server's counts arrive gets its init's items once

Status: done
Blocked by: None

## Problem
Review of PR #5 (91), merged before the fix: until the server's item counts arrive, `poll` skips `apply_new`, and with it the `started` flag. A Practice run that starts in that window (about one round trip after connecting) loses its start; when the counts arrive the next tick isn't a start any more, so every waiting `+1 Life` / `+0.50 Power` lands on top of what the run init already gave: batch 50 R4's "2 lives became 4" again.

## DoD
- `pytest worlds/th11/test -q` passes; `test_run_start_waits_for_the_counts` fails without the fix (checked: lives 2 → 3 → 4).

## Design
- `start_pending`: a run start seen while the counts are missing is kept until they arrive, while the run lasts. A return to a menu drops it.
- The two count Sets of one tick go out in one `send_msgs` (the review's second note).

## Test plan
- `test_client.test_run_start_waits_for_the_counts`: menu → run start without counts → counts arrive → no lives written, everything counted applied, nothing pending.

## Steps
1. `Client.poll`: `start_pending`; one send for the grown counts. 2. Test, install.

## Deferred
- While a start is pending, an item received mid-run in that window is also treated as given by the init (the same one-tick imprecision `started` always had, now up to a round trip long).
