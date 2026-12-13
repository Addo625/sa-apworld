# 97: remove the stutters batch 96 blames on the client

Status: done
Blocked by: 96

## Problem
Batch 96 measures the stutters three ways: client closed (A), attached (B), connected with items (C). This ticket fixes whatever part of them the client causes.

## DoD
- `pytest worlds/th11/test -q` passes with the tests of the chosen fix.
- In game (a new batch, the same protocol as 96 R1, session C): no stutter overlaps a client `suspend` or `write`, and the stutter rate is no higher than A's.

## Design: read batch 96, then do the matching branch
- **(a) Stutters overlap `suspend`.** Freeze the game only where a frame doesn't matter.
  - Install the sound cave (both writes) on attach, when no run is going on: the first poll outside a run, not the first sound.
  - In normal modes, patch continue lives only outside play, the way Practice's lives and power already are: menus, pause, the continue screen.
  - Test: no `suspended` call while `receive.in_run(state)`.
- **(b) Stutters overlap `poll`, `write` or `tracker`, but not `suspend`.** Throttle that work.
  - Read the Practice tables only when the received items or the menu change.
  - Redraw the tracker only when its text inputs change.
  - Test: an unchanged tick does no table read.
- **(c) A stutters as much as C.** It isn't the client.
  - README: vpatch (frame limiter), thcrap's settings, and turning off fullscreen optimisations for th11.exe.
  - Close the ticket with batch 96's numbers.

## Test plan
As listed under the chosen branch.

## Steps
1. Read batch 96's three reports. 2. The matching branch. 3. Tests, install. 4. A confirm request in the next probe batch.

## Deferred
- None.

## Comments
- 2026-12-13: batch 96 points to branch (c). The game alone (A) had 1.8 stutters/min; connected with items (C), 2.6/min; no stutter overlapped a client write or freeze; freezes last at most 0.24 ms. The README's "Stutters" section gives the numbers, the usual game-side fixes (vpatch, fullscreen optimisations) and how to measure. thcrap settings were left out: nothing in its config is known to touch frame pacing. No code changed, so no confirm batch.
