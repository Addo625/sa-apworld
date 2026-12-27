# 111: The client reopens where you last closed it

Status: done
Blocked by: None

## Problem
With two monitors, the human plays th11 full screen on one and wants the client on the other. The client (Kivy) opens on the main monitor every time, the same one as the game, so the full-screen game covers it and the tracker and messages can't be seen while playing (reported 2026-12-26: "Client opens on game's monitor").

## DoD
`cd .ap; ..\.venv\Scripts\python -m pytest worlds/th11/test -q` → 0 failures (`test_window.py`); in game (112 R1): move the client to the second monitor, close it, reopen it: it opens there, at the same size, and stays visible when the game goes full screen.

## Design
- On close (`on_stop`), the client saves its position and size (`Window.left`, `Window.top`, `Window.system_size`) through AP's `Utils.persistent_store` (`_persistent_storage.yaml`, category `Touhou SA`, key `window`). On start (`build`), it restores them.
- **Monitor unplugged:** only restored if a point 50 px inside the saved window lies on a connected monitor (`MonitorFromPoint`, `MONITOR_DEFAULTTONULL`), else Kivy's default place. Using a point inside rather than the corner keeps a maximized window (corner at -8) restorable.
- `system_size`, not `size`, for both the read and the write: it ignores the display density, so the window doesn't grow on each start with Windows scaling.
- Considered: always on top (covers the game when on one monitor), and a README tip only (the client would still open on the main monitor every time).

## Test plan
- `saved(place(...))` → the same values; `None`, non-dicts, missing or non-int values, sizes ≤ 50 → `None`.
- A saved place whose inner point is on no monitor → `None`; the point checked is the corner + 50.
- `on_a_monitor` (Windows): (50, 50) yes, (-10^6, -10^6) no.
- The Kivy hooks themselves: 112 R1.

## Steps
1. `client/window.py`, the hooks in `make_gui`, tests, README line.
2. 112 R1 checks it in game.

## Deferred
- Maximized state isn't saved: a maximized client reopens at its maximized size, not maximized (ponytail: save `Window` maximize state if this ever annoys).
