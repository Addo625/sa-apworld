import sys
import unittest

from ..client.window import INSET, on_a_monitor, place, saved

EVERYWHERE = lambda x, y: True


class TestSaved(unittest.TestCase):
	def test_restores_what_place_saved(self):
		self.assertEqual(saved(place(-1500, 120, 900, 700), EVERYWHERE), (-1500, 120, 900, 700))

	def test_first_run_or_garbage_restores_nothing(self):
		for stored in (None, "x", {}, {"left": 1, "top": 2}, place(1, 2, "900", 700), place(1, 2, 0, 700)):
			self.assertIsNone(saved(stored, EVERYWHERE), stored)

	def test_monitor_gone_restores_nothing(self):
		seen = []
		self.assertIsNone(saved(place(3000, 100, 900, 700), lambda x, y: seen.append((x, y))))
		self.assertEqual(seen, [(3000 + INSET, 100 + INSET)])  # a point inside the window, not its corner


@unittest.skipUnless(sys.platform == "win32", "the monitor check is Windows only")
class TestOnAMonitor(unittest.TestCase):
	def test_main_monitor_origin(self):
		self.assertTrue(on_a_monitor(INSET, INSET))

	def test_far_off_screen(self):
		self.assertFalse(on_a_monitor(-10 ** 6, -10 ** 6))
