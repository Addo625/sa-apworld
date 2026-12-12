# 96: [human] Probe batch 11: where the stutters come from

Status: done
Blocked by: None

## Problem
95 can measure stutters and line them up with the client's work. This batch takes the measurements 97 needs.

## Test plan
Setup:
- The client with 95 installed.
- PresentMon (Intel, free): the x64 console exe from https://github.com/GameTechDev/PresentMon/releases (`PresentMon-<version>-x64.exe`). Run it from a terminal; if it asks for admin, allow it.
- The same Practice stage every time (Stage 4 is busy enough), 3 minutes each, with the same game settings.

### R1, needed by 97: three sessions
Start PresentMon right after the stage starts, each time with its own file name:
`PresentMon-<version>-x64.exe --process_name th11.exe --output_file A.csv --timed 180 --terminate_after_timed --qpc_time`

- **A, client closed.** The baseline: what the game and your PC do alone.
- **B, client open, attached, not connected.** `/perf on` before the stage, `/perf off` after it (it logs where the trace went).
- **C, client connected, items arriving.** As B, and during the 3 minutes send yourself items from the server console a few times: `/send <you> +1 Life`, `/send <you> +0.50 Power` (the first item installs the sound cave: one game freeze).

Paste, from the repo folder (`.venv\Scripts\python` or any Python 3):
- `python tools\frametimes.py A.csv`
- `python tools\frametimes.py B.csv <B's th11_perf_....csv>`
- `python tools\frametimes.py C.csv <C's th11_perf_....csv>`

Also say whether you felt stutters in A.

How the answer is used:
- A stutters as much as B and C → it isn't the client; 97 documents vpatch/thcrap frame-limiter settings.
- Stutters line up with `suspend` → 97 moves the freezes out of play.
- They line up with polls, writes or the tracker → 97 throttles that work.

## Comments
- 2026-12-13 human (files in `.agent-loop/presentmon/`; the captures ran 5 minutes, not 3), via `tools/frametimes.py`:
  - A, client closed: 17996 frames, median 16.67 ms; 9 stutters over 25 ms (1.8/min).
  - B, attached: 7 stutters (1.4/min); 633 polls, 0 writes, 0 freezes; 0 of 7 overlap client work.
  - C, connected with items: 13 stutters (2.6/min); 588 polls, 31 writes, 5 freezes (longest 0.24 ms); none of the 10 worst overlaps a write or freeze. One 32 ms frame overlaps a poll, which is what chance gives: a poll's window is about 33 ms of every 500 ms. The 670 ms frame at 294 s, the capture's last seconds, overlaps nothing.
  - Client spans in C: poll median 0.60 ms (max 4.6), read_state 0.18 ms, tracker 0.31 ms. All of it runs in the client's process; only the freezes stop the game.
  - Verdict: branch (c). The game stutters about as much alone as with the client; 13 vs 9 is within Poisson noise.
