# 112: [human] Probe batch 16: the client window's place

Status: ready-for-human
Blocked by: None

Needs a client built from main after 111 (`tools\windows\install_apworld.bat`). Two monitors, the game set to full screen.

## R1 — the client reopens where you left it (111)
1. Open the client. Move it to the monitor the game doesn't use and resize it a bit. Close it.
2. Open the client again: which monitor, and is it the size you left it?
3. Launch the game (full screen): is the client still visible on its monitor?
4. Optional: maximize the client on the second monitor, close, reopen: where does it open?
- **Paste:** per step, where the client opened and whether it stayed visible; any error lines in the client log.
- **Expected:** 2 and 3 on the second monitor, same size, visible. 4 opens on the second monitor at full size (not maximized).
