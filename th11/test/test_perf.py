import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ..game import perf

FRAMETIMES = Path(__file__).resolve().parents[2] / "tools" / "frametimes.py"
FREQUENCY = 1_000_000  # 1 tick = 1 us in the fake captures


def frametimes():
	if not FRAMETIMES.exists():
		raise unittest.SkipTest("tools/ not next to the world (installed apworld)")
	spec = importlib.util.spec_from_file_location("frametimes_tool", FRAMETIMES)
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module


def capture(intervals, time_column="CPUStartQPC", start=10_000_000):
	"""A PresentMon CSV: th11.exe frames `intervals` ms apart (plus another app's frame), starting at `start`."""
	lines = [f"Application,ProcessID,{time_column},MsBetweenPresents", f"th11.exe,1,{start},NA", "explorer.exe,2,0,500"]
	at = start
	for ms in intervals:
		at += ms * 1000 if time_column == "CPUStartQPC" else ms
		lines.append(f"th11.exe,1,{at},{ms}")
	return lines


def trace(*events):
	return [f"# qpc_frequency={FREQUENCY}", "start_qpc,end_qpc,name"] + [f"{start},{end},{name}" for start, end, name in events]


class TestTrace(unittest.TestCase):
	def tearDown(self):
		perf.trace = None

	def test_records_only_while_on(self):
		with perf.span("poll"):
			perf.mark("write")
		self.assertIsNone(perf.trace)
		perf.start()
		with perf.span("poll"):
			perf.mark("write")
		self.assertEqual([name for _, _, name in perf.trace], ["write", "poll"])
		start, end, _ = perf.trace[1]
		self.assertLessEqual(start, end)

	def test_traced_names_the_step(self):
		@perf.traced
		def apply_items(value):
			return value + 1

		self.assertEqual(apply_items(1), 2)  # off: just the call
		perf.start()
		self.assertEqual(apply_items(1), 2)
		self.assertEqual([name for _, _, name in perf.trace], ["apply_items"])

	def test_stop_writes_a_csv_tools_frametimes_reads(self):
		perf.start()
		perf.mark("write")
		with tempfile.TemporaryDirectory() as folder:
			path = perf.stop(folder)
			lines = Path(path).read_text().splitlines()
		self.assertIsNone(perf.trace)
		self.assertTrue(lines[0].startswith("# qpc_frequency="))
		self.assertEqual(frametimes().read_trace(lines)[1][0][2], "write")

	def test_game_freeze_is_traced(self):
		"""The suspend span covers the whole freeze, so a stutter can be blamed on it."""
		import ctypes
		from ..game.memory import gameController
		controller = object.__new__(gameController)
		controller.pm = mock.Mock(process_handle=1)
		perf.start()
		with mock.patch.object(ctypes, "windll", mock.Mock(), create=True), mock.patch.object(perf, "qpc", side_effect=[5, 9]):
			with controller.suspended():
				pass
		self.assertEqual(perf.trace, [(5, 9, "suspend")])


class TestFrametimes(unittest.TestCase):
	def test_stutter_matched_to_a_freeze(self):
		tool = frametimes()
		frames = capture([16.7] * 100 + [50] + [16.7] * 100)
		spike_end = 10_000_000 + int(100 * 16.7 * 1000) + 50_000
		lines = tool.report(frames, trace((spike_end - 30_000, spike_end - 20_000, "suspend"), (2_000, 3_000, "poll")))
		self.assertIn("1 stutter(s)", lines[0])
		self.assertIn("1 game freezes", lines[1])
		self.assertIn("50.0 ms frame", lines[2])
		self.assertIn("suspend", lines[2])
		self.assertEqual(lines[-1], "1 of the 1 worst overlap a client write or freeze")

	def test_smooth_capture(self):
		lines = frametimes().report(capture([16.7] * 200), trace())
		self.assertIn("0 stutter(s)", lines[0])
		self.assertEqual(len(lines), 2)

	def test_baseline_without_a_trace(self):
		"""Session A (client closed): stutters counted and listed from a plain capture."""
		lines = frametimes().report(capture([16.7] * 100 + [40], time_column="CPUStartTime"))
		self.assertIn("1 stutter(s)", lines[0])
		self.assertIn("40.0 ms frame", lines[1])

	def test_trace_needs_a_qpc_capture(self):
		lines = frametimes().report(capture([16.7] * 10, time_column="CPUStartTime"), trace())
		self.assertEqual(lines, ["The trace needs a --qpc_time capture to line up with it."])

	def test_unknown_columns(self):
		with self.assertRaises(ValueError):
			frametimes().report(["Application,Foo", "th11.exe,1"])
