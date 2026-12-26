"""
The client's /commands, by kind. AP's CommandMeta merges the commands of processor base classes, so the client's
processor just inherits the groups. The dev commands stay hidden until /devmode.
"""
from .links import LinkCommands
from .play import PlayCommands
from .selftest import SelftestCommands, log_build
from ...dev.commands import DevCommands


class TouhouClientProcessor(PlayCommands, LinkCommands, SelftestCommands, DevCommands):
	pass
