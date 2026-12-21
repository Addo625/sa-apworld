"""
Which th11.exe this is: the build line on attach, and /selftest's check of every code site the client patches.
"""
from CommonClient import ClientCommandProcessor, logger

from ...game.addresses import GAME_NAME
from ...game.patching import build_name, selftest


def log_build(controller):
	"""Name the running th11.exe's build, so players can tell at a glance whether their copy is the one the addresses
	were sourced on (all copies from one zip match; Steam's wrapper is a different file)."""
	import hashlib
	path = controller.exe_path()
	try:
		with open(path, "rb") as f:
			digest = hashlib.sha256(f.read()).hexdigest()
	except (OSError, TypeError) as e:
		logger.info(f"{GAME_NAME}: build not checked ({e})")
		return
	name = build_name(digest)
	if name:
		logger.info(f"{GAME_NAME}: {name}")
	else:
		logger.warning(f"{GAME_NAME}: unknown build (SHA-256 {digest}). The client's addresses come from v1.00a (original): "
			f"run /selftest, and report the result with this line")


class SelftestCommands(ClientCommandProcessor):
	def _cmd_selftest(self):
		"""Check th11.exe: its build, and every code site the client patches (original, patched by the client, or changed)"""
		from ...game.memory import gameController
		try:
			controller = gameController()
		except Exception as e:
			logger.error(f"Cannot attach to {GAME_NAME}: {e}")
			return False
		log_build(controller)
		for line in selftest(controller):
			logger.info(line)
		return True
