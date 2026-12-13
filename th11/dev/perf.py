"""
/perf: a trace of what the client does, on the QueryPerformanceCounter clock PresentMon's --qpc_time uses, so
tools/frametimes.py can line game stutters up with client work. Off by default; costs nothing then.
hooks.install puts the spans around the client's work.
"""
import csv
import ctypes
import functools
import inspect
import os
import time
from contextlib import contextmanager

trace = None  # [(start, end, name)] while /perf is on, else None


def qpc() -> int:
	"""QueryPerformanceCounter's ticks; elsewhere (Wine runs the client natively on macOS/Linux) nanoseconds."""
	if not hasattr(ctypes, "windll"):
		return time.perf_counter_ns()
	counter = ctypes.c_int64()
	ctypes.windll.kernel32.QueryPerformanceCounter(ctypes.byref(counter))
	return counter.value


def frequency() -> int:
	if not hasattr(ctypes, "windll"):
		return 1_000_000_000
	value = ctypes.c_int64()
	ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(value))
	return value.value


@contextmanager
def span(name):
	"""Record how long the block takes, while tracing."""
	if trace is None:
		yield
		return
	start = qpc()
	try:
		yield
	finally:
		trace.append((start, qpc(), name))


def traced(function, name=None):
	"""A span (named after the function by default) around each call; a coroutine function's span covers its awaits."""
	name = name or function.__name__
	if inspect.iscoroutinefunction(function):
		@functools.wraps(function)
		async def wrapper(*args, **kwargs):
			with span(name):
				return await function(*args, **kwargs)
	else:
		@functools.wraps(function)
		def wrapper(*args, **kwargs):
			with span(name):
				return function(*args, **kwargs)
	return wrapper


def mark(name):
	"""Record an instant event (a write), while tracing."""
	if trace is not None:
		now = qpc()
		trace.append((now, now, name))


def start():
	global trace
	trace = []


def stop(folder) -> str:
	"""End tracing and write it to <folder>/th11_perf_<time>.csv; -> the file's path."""
	global trace
	events, trace = trace or [], None
	path = os.path.join(folder, f"th11_perf_{time.strftime('%Y%m%d_%H%M%S')}.csv")
	with open(path, "w", newline="") as f:
		f.write(f"# qpc_frequency={frequency()}\n")
		writer = csv.writer(f)
		writer.writerow(["start_qpc", "end_qpc", "name"])
		writer.writerows(events)
	return path
