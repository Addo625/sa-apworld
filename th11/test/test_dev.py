"""The dev branch's tools: probe helpers, /writelog, the /perf trace and its hooks, tools/frametimes.py, /receivedeath."""
import importlib.util
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ..dev import hooks, perf, probe
from ..dev.probe import float_candidates, format_probe, memsearch, parse_address, parse_pattern, ptrscan
from ..game import addresses
from .test_client import BASE, FakeMemory, game_memory
from .test_controller import controller_with
from . import test_deathlink
from .test_deathlink import HIT, PLAYER_STATE, ClientCase

TOOLS = Path(__file__).resolve().parents[2] / "tools"
FREQUENCY = 1_000_000  # 1 tick = 1 us in the fake captures


def tool(name):
	path = TOOLS / f"{name}.py"
	if not path.exists():
		raise unittest.SkipTest("tools/ not next to the world (installed apworld)")
	spec = importlib.util.spec_from_file_location(f"{name}_tool", path)
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module


class TestProbe(unittest.TestCase):
	def test_probe_formats_all_entries(self):
		memory = FakeMemory()
		memory.set(BASE + 0x10, (3).to_bytes(4, "little"))
		memory.set(BASE + 0x20, (0x500000).to_bytes(4, "little"))
		memory.set(0x500008, (-1).to_bytes(4, "little", signed=True))
		table = {"ADDR_LIVES": 0x10, "ADDR_MENU": [0x20, 0x8], "ADDR_TODO": None}
		self.assertEqual(format_probe(memory, table).splitlines(), [
			"ADDR_LIVES = 3 (addr 0x00400010)",
			"ADDR_MENU = -1 (addr 0x00500008)",
			"ADDR_TODO = <unsourced>",
		])

	def test_probe_survives_read_error(self):
		memory = FakeMemory()
		memory.set(BASE + 0x10, (7).to_bytes(4, "little"))
		table = {"ADDR_BAD_PTR": [0x30, 0x4], "ADDR_BAD": 0x40, "ADDR_LIVES": 0x10}
		self.assertEqual(format_probe(memory, table).splitlines(), [
			"ADDR_BAD_PTR = <unreadable>",
			"ADDR_BAD = <unreadable>",
			"ADDR_LIVES = 7 (addr 0x00400010)",
		])

	def test_probe_lists_capture_entries(self):
		memory = FakeMemory()
		memory.set(BASE + 0xA8EBC, (0x14AF998).to_bytes(4, "little"))
		memory.set(0x14AF998 + 0x66C, (5).to_bytes(4, "little"))
		lines = format_probe(memory, addresses.ADDRESS_TABLE).splitlines()
		self.assertIn("ADDR_SPELL_CARDS = 5 (addr 0x014B0004)", lines)


class TestMemsearch(unittest.TestCase):
	def test_memsearch_finds_pattern(self):
		memory = FakeMemory()
		memory.set(0x0F00, bytes(0x2100))
		memory.set(0x0FFE, b"CRxy")  # spans the 0x1000 page boundary
		memory.set(0x1FFE, b"CRzw")  # spans the boundary between the two regions
		memory.set(0x2800, b"CRCR")
		regions = [(0x2000, 0x1000), (0x1000, 0x1000), (0x0F00, 0x100)]
		self.assertEqual(memsearch(memory, regions, b"CR", block=0x1000), [0x0FFE, 0x1FFE, 0x2800, 0x2802])
		self.assertEqual(memsearch(memory, regions, b"Rxy", block=0x10), [0x0FFF])

	def test_memsearch_skips_unreadable(self):
		memory = FakeMemory()
		memory.set(0x3000, b"..CR..")
		self.assertEqual(memsearch(memory, [(0x1000, 0x100), (0x3000, 6)], b"CR"), [0x3002])

	def test_memsearch_caps_results(self):
		memory = FakeMemory()
		memory.set(0x1000, b"\xAA" * 200)
		self.assertEqual(memsearch(memory, [(0x1000, 200)], b"\xAA\xAA", cap=50), list(range(0x1000, 0x1000 + 50)))

	def test_ptrscan_finds_static_pointer(self):
		memory = FakeMemory()
		memory.set(0x4A2000, bytes(0x40))
		memory.set(0x4A2010, (0x03821BB8).to_bytes(4, "little"))  # save struct, table at + 0x5A4
		memory.set(0x4A2020, (0x0382215C).to_bytes(4, "little"))  # the target itself
		memory.set(0x4A2030, (0x0382315C).to_bytes(4, "little"))  # past the target
		memory.set(0x4A2008, (0x03820000).to_bytes(4, "little"))  # before the window
		self.assertEqual(ptrscan(memory, 0x4A2000, 0x4A2040, 0x0382215C),
			[(0x4A2010, 0x03821BB8), (0x4A2020, 0x0382215C)])
		with self.assertRaises(KeyError):  # unreadable tail: an error, not "no pointers"
			ptrscan(memory, 0x4A2000, 0x4A2080, 0x0382215C)


class TestParsePattern(unittest.TestCase):
	def test_parse_pattern_hex_spaces_and_repeats(self):
		self.assertEqual(parse_pattern("00*4 0101 00*6"), bytes(4) + b"\x01\x01" + bytes(6))
		self.assertEqual(parse_pattern("e9dc020000"), bytes.fromhex("e9dc020000"))
		self.assertEqual(parse_pattern("e9 dc 02 00 00"), bytes.fromhex("e9dc020000"))
		self.assertEqual(parse_pattern("20*8 00*2 11*16"), b" " * 8 + bytes(2) + b"\x11" * 16)
		for bad in ("0x00", "zz", "00*x", "000"):
			with self.assertRaises(ValueError):
				parse_pattern(bad)

	def test_scoredat_compact_round_trips(self):
		compact = tool("scoredat").compact
		for raw in (bytes(54) + b"\x01\x01", b" " * 8 + bytes(2) + b"\x11" * 16 + b"\x01" * 6, b"\xe9\xdc\x02\x00\x00"):
			self.assertEqual(parse_pattern(compact(raw)), raw)

	def test_parse_address_offsets(self):
		self.assertEqual(parse_address("029605CC"), 0x029605CC)
		self.assertEqual(parse_address("0x029605FC-30"), 0x029605CC)
		self.assertEqual(parse_address("029605CC+45"), 0x02960611)
		self.assertEqual(parse_address("029605CC-5A4+68D4"), 0x029605CC - 0x5A4 + 0x68D4)
		for bad in ("", "zz", "029605CC - 30", "+-5"):
			with self.assertRaises(ValueError):
				parse_address(bad)


class TestFloatCandidates(unittest.TestCase):
	def test_finds_speed_like_floats(self):
		data = struct.pack("<5f", 0.0, 4.5, 1e9, -2.0, 0.01) + b"\x01"
		self.assertEqual(float_candidates(data), [(4, 4.5), (12, -2.0)])


class TestWriteLog(unittest.TestCase):
	def write_life(self, controller):
		"""Stands in for a client feature writing through the controller."""
		controller.write_bytes(0x4CAF00, b"\x01\x00\x00\x00")

	def controller(self):
		controller = controller_with(0x400000)
		hooks.wrap_controller(type(controller))
		return controller

	def test_writelog_logs_each_write(self):
		controller = self.controller()
		probe.write_log = True
		try:
			with self.assertLogs("Client", "INFO") as logs:
				self.write_life(controller)
				self.write_life(controller)
		finally:
			probe.write_log = False
		self.assertEqual(len(logs.output), 2)
		self.assertIn("write 0x004CAF00 4 bytes (write_life < test_writelog_logs_each_write", logs.output[0])

	def test_writelog_off_logs_nothing(self):
		self.assertFalse(probe.write_log)  # off by default
		with self.assertNoLogs("Client"):
			self.write_life(self.controller())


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
		def apply_items(value):
			return value + 1

		apply_items = perf.traced(apply_items)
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
		self.assertEqual(tool("frametimes").read_trace(lines)[1][0][2], "write")

	def test_game_freeze_is_traced(self):
		"""The suspend span covers the whole freeze, so a stutter can be blamed on it."""
		import ctypes
		from ..game.memory import gameController
		hooks.wrap_controller(gameController)
		controller = object.__new__(gameController)
		controller.pm = mock.Mock(process_handle=1)
		perf.start()
		with mock.patch.object(ctypes, "windll", mock.Mock(), create=True), mock.patch.object(perf, "qpc", side_effect=[5, 9]):
			with controller.suspended():
				pass
		self.assertEqual(perf.trace, [(5, 9, "suspend")])

	def test_wrapping_twice_traces_once(self):
		from ..game.memory import gameController
		hooks.wrap_controller(gameController)
		hooks.wrap_controller(gameController)
		controller = object.__new__(gameController)
		controller.pm = mock.Mock()
		perf.start()
		controller.write_bytes(0x400000, b"\x01")
		self.assertEqual([name for _, _, name in perf.trace], ["write"])


class TestPollTraced(ClientCase):
	def tearDown(self):
		perf.trace = None

	async def test_poll_records_its_steps(self):
		from ..client import context
		hooks.wrap_client(context)
		ctx = self.context()
		perf.start()
		await ctx.poll(game_memory(lives=2), None, 0)
		names = [name for _, _, name in perf.trace]
		self.assertEqual(names[-1], "poll")  # the outer span ends last
		self.assertLessEqual({"read_state", "track_cards", "apply_items", "run_traps", "patch_code"}, set(names))


class TestReceiveDeath(ClientCase):
	memory = test_deathlink.TestClientKill.memory

	async def test_receivedeath_command_kills(self):
		from ..client.context import TouhouClientProcessor
		ctx = self.context()
		memory = self.memory()
		self.assertTrue(TouhouClientProcessor(ctx)._cmd_receivedeath())
		await self.poll(ctx, 2, memory)
		self.assertEqual(memory.writes, [(PLAYER_STATE, HIT)])

	async def test_receivedeath_needs_deathlink_on(self):
		from ..client.context import TouhouClientProcessor
		ctx = self.context()
		ctx.tags.discard("DeathLink")
		self.assertFalse(TouhouClientProcessor(ctx)._cmd_receivedeath())
		self.assertFalse(ctx.link.incoming)


class TestDevCommandsRegistered(unittest.TestCase):
	def test_every_dev_command_on_the_dev_branch(self):
		from ..client.commands import TouhouClientProcessor
		for name in ("probe", "memsearch", "peek", "poke", "ptrscan", "playerfloats", "writelog", "perf", "receivedeath"):
			self.assertTrue(hasattr(TouhouClientProcessor, f"_cmd_{name}"), name)


class TestFrametimes(unittest.TestCase):
	def test_stutter_matched_to_a_freeze(self):
		frametimes = tool("frametimes")
		frames = capture([16.7] * 100 + [50] + [16.7] * 100)
		spike_end = 10_000_000 + int(100 * 16.7 * 1000) + 50_000
		lines = frametimes.report(frames, trace((spike_end - 30_000, spike_end - 20_000, "suspend"), (2_000, 3_000, "poll")))
		self.assertIn("1 stutter(s)", lines[0])
		self.assertIn("1 game freezes", lines[1])
		self.assertIn("50.0 ms frame", lines[2])
		self.assertIn("suspend", lines[2])
		self.assertEqual(lines[-1], "1 of the 1 worst overlap a client write or freeze")

	def test_smooth_capture(self):
		lines = tool("frametimes").report(capture([16.7] * 200), trace())
		self.assertIn("0 stutter(s)", lines[0])
		self.assertEqual(len(lines), 2)

	def test_baseline_without_a_trace(self):
		"""Session A (client closed): stutters counted and listed from a plain capture."""
		lines = tool("frametimes").report(capture([16.7] * 100 + [40], time_column="CPUStartTime"))
		self.assertIn("1 stutter(s)", lines[0])
		self.assertIn("40.0 ms frame", lines[1])

	def test_trace_needs_a_qpc_capture(self):
		lines = tool("frametimes").report(capture([16.7] * 10, time_column="CPUStartTime"), trace())
		self.assertEqual(lines, ["The trace needs a --qpc_time capture to line up with it."])

	def test_unknown_columns(self):
		with self.assertRaises(ValueError):
			tool("frametimes").report(["Application,Foo", "th11.exe,1"])
