"""
The client window's place: saved when the client closes, restored when it opens, so it stays on the monitor you put it
on (beside a full-screen game) instead of opening on the main one, under the game.
"""
import ctypes
import sys

INSET = 50  # px into the window: a point on its client area even when maximized (its corner then sits off screen)


def saved(stored, on_screen):
	"""stored: what place() saved last time, or anything else -> (left, top, width, height) to restore, or None (first
	run, or the monitor it was on is gone: the window then opens where Kivy puts it)."""
	if not isinstance(stored, dict):
		return None
	values = tuple(stored.get(key) for key in ("left", "top", "width", "height"))
	if not all(isinstance(value, int) for value in values) or min(values[2:]) <= INSET:
		return None
	return values if on_screen(values[0] + INSET, values[1] + INSET) else None


def place(left, top, width, height):
	"""-> what to save: the window's position and size."""
	return {"left": left, "top": top, "width": width, "height": height}


def on_a_monitor(x, y):
	"""Whether the screen point is on a connected monitor. Windows only (the client is); elsewhere assumed so."""
	if sys.platform != "win32":
		return True
	from ctypes import wintypes
	MONITOR_DEFAULTTONULL = 0
	monitor_from_point = ctypes.windll.user32.MonitorFromPoint
	monitor_from_point.argtypes, monitor_from_point.restype = (wintypes.POINT, wintypes.DWORD), wintypes.HMONITOR
	return bool(monitor_from_point(wintypes.POINT(x, y), MONITOR_DEFAULTTONULL))
