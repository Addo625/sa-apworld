"""
Puts the dev instrumentation around the client from outside, so the player's client carries none of it:
/perf spans around the poll, its steps and game freezes, and a /writelog line for each write.
"""
import functools
from contextlib import contextmanager

from . import perf, probe

STEPS = ("track_cards", "guard_menu", "apply_items", "run_traps", "patch_code", "unlock_extra", "unlock_practice")  # the steps touching the game


def install():
	"""Wrap the client and the game controller, once per class (tests re-import them); the wrappers do nothing while
	/perf and /writelog are off. Called when either turns on, so a session that never uses them runs unwrapped."""
	from ..client import context
	from ..game import memory
	wrap_client(context)
	wrap_controller(memory.gameController)


def wrap_client(context):
	client = context.TouhouContext
	if getattr(client, "_dev_hooks", False):
		return
	client._dev_hooks = True
	client.poll = perf.traced(client.poll)  # its span includes the awaits on the server
	client.tracker_lines = perf.traced(client.tracker_lines, "tracker")
	for step in STEPS:
		setattr(client, step, perf.traced(getattr(client, step)))
	context.read_state = perf.traced(context.read_state)


def wrap_controller(controller):
	if getattr(controller, "_dev_hooks", False):
		return
	controller._dev_hooks = True
	original_write, original_freeze = controller.write_bytes, controller.suspended

	@functools.wraps(original_write)
	def write_bytes(self, address, data):  # named like the original, which test_state's write guard allows
		probe.log_write(address, len(data))
		perf.mark("write")
		original_write(self, address, data)

	@contextmanager
	def suspended(self):
		with perf.span("suspend"), original_freeze(self):  # the game stands still for this long
			yield

	controller.write_bytes, controller.suspended = write_bytes, suspended
