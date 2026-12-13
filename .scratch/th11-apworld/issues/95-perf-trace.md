# 95: measure game stutters against what the client does

Status: done
Blocked by: None

## Problem
The human feels slight stutters while playing. Nobody knows yet when they happen, or whether they happen without the client too. TH11 on modern Windows stutters by itself at times (the reason vpatch exists), so the first question is whether the client causes them at all.

The client is an external process: it polls every 0.5 s with ReadProcessMemory/WriteProcessMemory and has no DLL, file or lock traffic toward the game. Reads don't stop the game. What does stop it is `gameController.suspended()` (NtSuspendProcess), used for code patches: the sound cave install (once per game process, at the first sound) and, in normal modes, the continue-lives patch whenever a +1 Life arrives.

## DoD
- `pytest worlds/th11/test -q` passes with the tests below.
- `/perf on` … `/perf off` writes `th11_perf_<time>.csv` to AP's logs folder.
- `tools/frametimes.py <PresentMon csv> [<perf csv>]` prints the stutter rate and the worst frames, each with the client work that overlapped it.

## Design
- `th11/perf.py`: `span(name)`/`mark(name)` record `(start, end, name)` on the QueryPerformanceCounter clock while `/perf` is on, and do nothing otherwise. PresentMon's `--qpc_time` writes `CPUStartQPC` on the same clock, so the two line up exactly.
- Traced: each `poll` (the awaits on the server included), `read_state`, the tracker redraw, each write (a point), and each game freeze (`suspended`: the whole time the game stands still).
- `tools/frametimes.py` (stdlib): a stutter is a frame over 1.5× the median (25 ms at 60 fps). It also reads captures without `--qpc_time` (`CPUStartTime`, 1.x `TimeInSeconds`) for the baseline, but only a QPC capture can be matched to a trace.
- Per-step spans inside `poll` come with its split (98), which makes them one line each.

## Test plan
- `test_perf.TestTrace`: spans and marks record only while on; `stop` writes a CSV the tool reads; a freeze is one `suspend` span.
- `test_perf.TestFrametimes`: one 50 ms frame with a freeze inside → reported with `suspend`; a smooth capture → none; a baseline capture without a trace → listed; a trace with a non-QPC capture → told so; unknown columns → error.

## Steps
1. `perf.py`, the spans and marks. 2. `/perf`. 3. `tools/frametimes.py`. 4. Tests, install. 5. Probe batch 96, follow-up 97.

## Deferred
- The fix itself: 97, after batch 96 says what to fix.
