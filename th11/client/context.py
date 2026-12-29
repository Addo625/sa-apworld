import asyncio
from dataclasses import dataclass
import random
import time
from typing import Optional

from CommonClient import (
	CommonContext,
	get_base_parser,
	logger,
	server_loop,
	gui_enabled,
)
from NetUtils import ClientStatus

from ..game import addresses, scoredat
from . import captures, deathlink, detect, guard, receive, ringlink, tracker, traps, window
from .commands import TouhouClientProcessor, log_build
from ..Items import item_table
from ..Locations import location_table
from ..Options import DeathLinkAmnesty, DeathLinkTrigger, LimitLives
from ..data import DISPLAY_NAME, SHORT_NAME, SHOT_TYPE_LIST
from ..game.addresses import GAME_NAME
from ..game.patching import PatchMismatch, patch_value, safe_patch
from ..game.entries import read_entry, read_int, resolve, write_entry, write_int
from ..game.state import GameState, read_state

ITEM_NAMES = {data.code: name for name, data in item_table.items()}
LOCATION_NAMES = {code: name for name, code in location_table.items()}
POLL_SECONDS = 0.5
KILL_RETRY_SECONDS = 2  # a kill that took no life (deathbomb, player respawning or dying) is retried after this


@dataclass
class Tick:
	"""What one poll read, handed from step to step."""
	controller: object
	prev: Optional[GameState]  # the last poll's state; None right after (re)attaching
	state: GameState
	lower: int  # Lower Difficulty items received
	shots: Optional[set]  # unlocked shots; None until the items are in (nothing is filtered then)
	received: Optional[list]  # received item names, None while shots is
	stage_continues: Optional[int] = None  # continues at the stage's start, once the items are in (track_stage)


class TouhouContext(CommonContext):
	"""Touhou SA context: polls the game, sends checks, applies received items."""
	game = DISPLAY_NAME
	items_handling = 0b111  # Item from starting inventory, own world and other world
	command_processor = TouhouClientProcessor

	def __init__(self, server_address=None, password=None):
		super().__init__(server_address, password)
		self.items_applied = 0  # kept across server reconnects, which replay the list from index 0, and on the server
		self.applied_for = None  # (seed, slot) items_applied counts for
		self.locations_found = set()
		self.spell_running = None  # detect_captures: (controller, card, its capture count at the start, run state)
		self.captures_seen = set()  # captured_cards entries found this session, before the server stores them
		self.captures_sent = set()  # capture location names sent this session, before the server echoes them
		self.runs_found = []  # (state, run index, cards) of runs ended before the first connect, mapped once slot_data is in
		self.run_cards = set()  # spell card IDs declared during the current boss-field run
		self.active_card = None  # the card running at the last poll, to see it end
		self.stage_continues = None  # continues used when the current stage began; None outside play
		self.void_logged = None  # the stage whose voided checks were last logged
		self.slot_data = {}  # options detect needs (shot_type, difficulty_check, ...); empty until connected
		self.continue_lives = None  # (controller, lives) last patched; a restarted game needs it again
		self.practice_lives = None  # the same for Practice's starting lives
		self.practice_power = None  # and its starting power
		self.item_sound = True  # /itemsound off: no cave or hook is written
		self.all_messages = False  # /messages all: also other players' item finds (the server sends the whole team's)
		self.sound_cave = None  # controller the sound cave is installed in
		self.practice_ours = (None, set())  # (controller, practice entries this client unlocked in that game process)
		self.traps = traps.TrapState()
		self.traps_seen = 0  # received items scanned for traps, kept across reconnects like items_applied
		self.start_pending = False  # a Practice run started while the server's counts were on their way
		self.link = deathlink.LinkState()
		self.link_prev = None  # last poll's state after the client's writes, for deathlink.on_state
		self.killed_at = -KILL_RETRY_SECONDS  # time.monotonic() of the last kill attempt
		self.ring_link_id = random.randint(0, 999999)  # RingLink "source": our own bounces come back and are skipped
		self.rings = 0  # received, applied at the next poll
		self.limit_lives = LimitLives.default

	async def update_ring_link(self, active: bool):
		"""CommonContext.update_death_link for the RingLink tag."""
		old_tags = self.tags.copy()
		if active:
			self.tags.add("RingLink")
		else:
			self.tags -= {"RingLink"}
		if old_tags != self.tags and self.server and not self.server.socket.closed:
			await self.send_msgs([{"cmd": "ConnectUpdate", "tags": self.tags}])

	async def server_auth(self, password_requested: bool = False):
		if password_requested and not self.password:
			await super().server_auth(password_requested)
		await self.get_username()
		await self.send_connect()

	def tracker_lines(self):
		if not self.slot_data:
			return ["Connect to see the tracker."]
		missing = [LOCATION_NAMES.get(location) for location in self.missing_locations - self.locations_found]
		return tracker.report(self.received_names(), filter(None, missing), self.slot_data, self.captured_cards())

	def make_gui(self):
		manager, ctx = super().make_gui(), self

		class TouhouManager(manager):
			def build(self):
				container = super().build()
				from kivy.clock import Clock
				from kivy.uix.label import Label
				from kivy.uix.scrollview import ScrollView
				label = Label(size_hint_y=None, halign="left", valign="top", padding=(10, 10))
				label.bind(width=lambda widget, width: setattr(widget, "text_size", (width, None)),
					texture_size=lambda widget, size: setattr(widget, "height", size[1]))
				view = ScrollView()
				view.add_widget(label)
				self.add_client_tab("Tracker", view)
				# ponytail: redraws every second; hook ReceivedItems/RoomUpdate if this ever costs anything.
				Clock.schedule_interval(lambda dt: setattr(label, "text", "\n".join(ctx.tracker_lines())), 1)
				from kivy.core.window import Window
				from Utils import persistent_load
				restored = window.saved(persistent_load().get(SHORT_NAME, {}).get("window"), window.on_a_monitor)
				if restored:
					Window.left, Window.top, Window.system_size = restored[0], restored[1], restored[2:]
				return container

			def on_stop(self):
				from kivy.core.window import Window
				from Utils import persistent_store
				persistent_store(SHORT_NAME, "window", window.place(Window.left, Window.top, *Window.system_size))
				super().on_stop()

		return TouhouManager

	def received_names(self):
		return [ITEM_NAMES.get(item.item) for item in self.items_received]

	async def check_goal(self):
		if not self.finished_game and receive.goal_reached(filter(None, self.received_names()), self.slot_data):
			self.finished_game = True
			await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

	def on_package(self, cmd: str, args: dict):
		if cmd == "Connected":
			self.slot_data = args.get("slot_data") or {}
			if self.applied_for != (self.seed_name, self.slot):
				self.applied_for, self.items_applied, self.traps_seen = (self.seed_name, self.slot), 0, 0
				for key in self.count_keys():  # another room's counts: wait for this one's
					self.stored_data.pop(key, None)
				self.traps = traps.TrapState(self.slot_data.get("trap_duration", traps.DEFAULT_DURATION))
				# A new seed starts from its options; a reconnect keeps what the commands changed.
				self.link = deathlink.LinkState(
					self.slot_data.get("death_link_trigger", DeathLinkTrigger.default),
					self.slot_data.get("death_link_amnesty", DeathLinkAmnesty.default))
				asyncio.create_task(self.update_death_link(bool(self.slot_data.get("death_link"))))
				asyncio.create_task(self.update_ring_link(bool(self.slot_data.get("ring_link"))))
				self.limit_lives = self.slot_data.get("limit_lives", LimitLives.default)
			logger.info(tracker.setup(self.slot_data))
			self.set_notify(*self.count_keys())
			if self.slot_data.get("spell_card_keys"):
				self.set_notify(self.capture_key())
		if cmd == "Bounced" and "RingLink" in args.get("tags", []) and "RingLink" in self.tags:
			data = args.get("data") or {}
			amount = data.get("amount")
			if data.get("source") != self.ring_link_id and isinstance(amount, int) and not isinstance(amount, bool):
				self.rings += amount
		if cmd == "ReceivedItems":
			asyncio.create_task(self.check_goal())

	def on_print_json(self, args: dict):
		# The server sends every player's item events to the whole team; AP's own helper names the ones not about us.
		if not self.all_messages and self.is_uninteresting_item_send(args):
			return
		super().on_print_json(args)

	def on_deathlink(self, data: dict):
		super().on_deathlink(data)
		self.link.incoming = True  # kills at the next poll in a run; waits outside one

	def kill(self, controller):
		"""Put a playing player in the hit state, as a bullet does (skipping its invincibility checks); the game takes the life."""
		if read_entry(controller, addresses.ADDR_PLAYER_STATE) == addresses.PLAYER_STATE_PLAY:
			write_int(controller, addresses.ADDR_PLAYER_STATE, addresses.PLAYER_STATE_HIT)

	async def poll(self, controller, prev, runs):
		"""One loop tick: send checks for prev -> now, write new items. -> (state, runs).
		The steps run in this order; each one's writes land before the next reads the game."""
		state = read_state(controller)
		names = self.received_names()
		# Every seed starts with a shot type, so no items yet means ReceivedItems hasn't come: don't filter.
		shots = guard.unlocked_shots(names) if self.slot is not None and self.items_received else None
		tick = Tick(controller, prev, state, names.count("Lower Difficulty"), shots, names if shots is not None else None)
		self.track_stage(tick)
		cards, card_ended = self.track_cards(tick)
		locations, runs = detect.step(prev, state, runs, self.slot_data, tick.lower, shots, tick.received,
			tick.stage_continues, cards, card_ended) if prev else ([], 0)
		self.announce_stage(tick)
		if self.slot is None or prev is None:
			self.link_prev = None  # lives seen before a (re)attach or connect aren't this run's
		if self.slot is None:
			if locations:  # mapping needs slot_data (shot_type, difficulty_check): keep the raw run until connected
				self.runs_found.append((state, runs - 1, cards))
			return state, runs
		await self.collect_checks(tick, locations)
		self.guard_menu(tick)
		self.guard_remembered(tick)
		if self.locations_found:
			await self.check_locations(self.locations_found)
			self.locations_found.clear()
		names = self.received_names()  # the awaits above may have brought new items
		counts = self.server_counts()
		applied, traps_seen = self.items_applied, self.traps_seen
		writes = self.apply_items(tick, names, counts)
		self.unlock_extra(controller, receive.extra_shots(names, self.slot_data, self.stage6_cleared()))
		if shots is not None:
			self.unlock_practice(controller, receive.practice_open(names, self.slot_data))
		self.queue_traps(names, counts)
		await self.store_counts(applied, traps_seen)
		written = self.run_traps(tick, writes)
		await self.run_links(tick, written)
		self.patch_code(tick, names)
		return state, runs

	def track_stage(self, tick):
		"""Note the continues used when a stage begins: a continue after it voids the stage's checks in a Practice seed."""
		state, prev = tick.state, tick.prev
		if not state.in_game:
			self.stage_continues = self.void_logged = None
		elif not (prev and prev.in_game) or prev.stage != state.stage:
			self.stage_continues, self.void_logged = state.continues, None
		# ponytail: before the first connect slot_data can't say the seed is Practice, so nothing is voided and a
		# continued stage's runs found then still count; keep a voided flag with runs_found if that matters.
		tick.stage_continues = self.stage_continues if tick.shots is not None else None

	def track_cards(self, tick):
		"""-> (spell cards declared in this boss-field run, whether the card running last tick ended)."""
		state, card = tick.state, None
		if state.boss_present and (read_entry(tick.controller, addresses.ADDR_SPELL_FLAGS) or 0) & addresses.SPELL_ACTIVE:
			card = read_entry(tick.controller, addresses.ADDR_SPELL_ID)
			card = card if card in range(addresses.SPELL_CARD_COUNT) else None
		if card is not None:
			self.run_cards.add(card)
		cards, card_ended = len(self.run_cards), self.active_card is not None and card != self.active_card
		self.active_card = card
		if not state.boss_present:  # the field run ended: a kill, a quit, a retry or a stage change
			self.run_cards.clear()
		return cards, card_ended

	def announce_stage(self, tick):
		"""Say so when this stage's checks are voided by a continue, or when a run enters a stage that isn't unlocked."""
		state, prev = tick.state, tick.prev
		if state.in_game and self.void_logged != state.stage and detect.voided(state, tick.stage_continues, self.slot_data):
			self.void_logged = state.stage
			logger.info(f"A continue in Stage {state.stage}: its checks wait for a clear without one")
		# A run start, or a Start run moving on to its next stage by itself.
		entered = prev and state.in_game and (not prev.in_game or prev.stage != state.stage)
		if tick.shots is not None and entered and state.character is not None:
			locked = detect.locked(state, tick.shots, tick.lower, self.slot_data, tick.received)
			if locked:  # the game itself doesn't say so: the buzzer does
				logger.info(f"{locked} isn't unlocked: this {'run' if not prev.in_game else 'stage'} sends no checks")
				self.play_sound(tick.controller, "trap")

	async def collect_checks(self, tick, locations):
		"""Add this tick's checks, the runs found before connecting, and spell captures to locations_found."""
		self.locations_found.update(locations)
		if tick.shots is None:
			return
		for found, run, found_cards in self.runs_found:  # with the items in, for the lock filter and check_multiple_difficulty
			if not detect.locked(found, tick.shots, tick.lower, self.slot_data, tick.received):
				self.locations_found.update(detect.run_locations(found, run, self.slot_data, tick.lower, found_cards))
		self.runs_found.clear()
		await self.detect_captures(tick.controller, tick.state, tick.lower, tick.shots, tick.received)

	def guard_menu(self, tick):
		"""Put the locked difficulties, characters and shots on the game's disabled list, so up/down skips them, and
		move a cursor already on one (the game clears the list on every screen change, before this poll refills it)."""
		controller, difficulties = tick.controller, guard.unlocked_difficulties(tick.lower, self.slot_data)
		if guard.choices(tick.state, difficulties, tick.shots) is None:
			return
		state = read_state(controller)  # fresh: the steps before this one await the server, and the screen may have changed
		listed = self.read_disabled(controller)
		cursor = guard.correct(state, difficulties, tick.shots, listed or ())
		wanted = None if listed is None else guard.disabled(state, difficulties, tick.shots, listed,
			read_entry(controller, addresses.ADDR_MENU_CHOICES), read_entry(controller, addresses.ADDR_MENU_WRAP))
		try:
			if cursor is not None:
				write_int(controller, addresses.ADDR_MENU_CURSOR, cursor)
			if wanted is not None:  # the entries first, then the count that makes the game read them
				write_entry(controller, addresses.ADDR_MENU_DISABLED, b"".join(i.to_bytes(4, "little") for i in wanted))
				write_int(controller, addresses.ADDR_MENU_DISABLED_COUNT, len(wanted))
		except Exception:
			pass  # the menu closed (a run started) since the read: nothing left to guard

	def guard_remembered(self, tick):
		"""Point the game's remembered difficulty, character and shot at unlocked ones, so each select opens on one."""
		if tick.state.in_game or tick.state.menu is None:
			return
		controller = tick.controller
		last = [read_entry(controller, getattr(addresses, name)) for name in ("ADDR_LAST_DIFFICULTY", "ADDR_LAST_CHARACTER", "ADDR_LAST_SHOT")]
		for name, value in guard.remembered(tick.state, guard.unlocked_difficulties(tick.lower, self.slot_data), tick.shots, *last):
			write_int(controller, getattr(addresses, name), value)

	def read_disabled(self, controller):
		"""-> the game's disabled-choice list, or None if unreadable."""
		count = read_entry(controller, addresses.ADDR_MENU_DISABLED_COUNT)
		if count not in range(addresses.MENU_DISABLED_MAX + 1):
			return None
		try:
			raw = controller.read_bytes(resolve(controller, addresses.ADDR_MENU_DISABLED), 4 * count)
		except Exception:
			return None
		return [int.from_bytes(raw[i:i + 4], "little", signed=True) for i in range(0, len(raw), 4)]

	def server_counts(self):
		"""-> the server's [items applied, traps queued], or None until they arrive. The server keeps them, so a
		restarted client doesn't apply them again; until they arrive, items and traps wait, as outside a run."""
		if not all(key in self.stored_data for key in self.count_keys()):
			return None
		counts = [self.stored_data[key] for key in self.count_keys()]
		self.items_applied, self.traps_seen = max(self.items_applied, counts[0] or 0), max(self.traps_seen, counts[1] or 0)
		return counts

	def apply_items(self, tick, names, counts):
		"""Write the lives, power and difficulty the new items give, and play their sound. -> the item writes."""
		state, applied = tick.state, self.items_applied
		# In a Practice seed the game's run init gives every run (Practice or Extra) the item lives and power, so
		# the items waiting since the menu are already in. A retry needs nothing: items received in play apply at once.
		# A run that starts before the counts arrive keeps its start until they do, or its init's items land twice.
		started = bool(tick.prev and not tick.prev.in_game and state.in_game and self.practice_seed()) or (self.start_pending and state.in_game)
		self.start_pending = started and counts is None
		writes, self.items_applied = receive.apply_new(names, applied, state, self.limit_lives, started) if counts is not None else ([], applied)
		if self.items_applied > applied and receive.in_run(state):
			logger.info(f"Applied: {', '.join(name for name in names[applied:self.items_applied] if name)}")
		for entry, value in writes + receive.difficulty_writes(state, tick.lower, self.slot_data):
			write_int(tick.controller, entry, value)
		self.play_sound(tick.controller, receive.sound(names[applied:self.items_applied]))  # after the lives write: the cave redraws them
		return writes

	def queue_traps(self, names, counts):
		if counts is None:
			return
		# ponytail: the server counts traps queued, not fired, so a client restarted before a queued trap fires
		# drops it; store the queue itself if that's abused.
		self.traps.queue += [name for name in names[self.traps_seen:] if name in traps.TRAPS]
		self.traps_seen = len(names)

	async def store_counts(self, applied, traps_seen):
		"""Send the server the counts that grew this tick (applied, traps_seen: their values before it)."""
		grown = [{"cmd": "Set", "key": key, "default": 0, "want_reply": False, "operations": [{"operation": "max", "value": now}]}
			for key, before, now in zip(self.count_keys(), (applied, traps_seen), (self.items_applied, self.traps_seen)) if now > before]
		if grown:  # after the writes: a crash in between replays one tick's items, never loses them
			await self.send_msgs(grown)

	def run_traps(self, tick, writes):
		"""Fire the next queued trap and run the active ones. -> the state as it reads after the item and trap writes."""
		controller = tick.controller
		speeds = [read_entry(controller, getattr(addresses, name)) for name in traps.SPEED_ENTRIES]
		written = receive.with_writes(tick.state, writes)
		trap_writes, new_speeds = traps.tick(self.traps, time.monotonic(), written, None if None in speeds else speeds)
		for entry, value in trap_writes:
			write_int(controller, entry, value)
		if self.traps.fired:
			# Every trap buzzes the moment it begins, not when it arrives (it may wait for a run or another trap).
			# After the trap's writes, so a -1 Life's stars are redrawn by the cave like +1 Life's.
			self.play_sound(controller, "trap")
		for name, value in zip(traps.SPEED_ENTRIES, new_speeds or []):
			write_int(controller, getattr(addresses, name), value)
		return receive.with_writes(written, trap_writes)

	async def run_links(self, tick, written):
		"""DeathLink: send our deaths, kill on theirs. RingLink: send our power changes, apply theirs."""
		state = tick.state
		if "DeathLink" in self.tags:
			if deathlink.on_state(self.link_prev, state, self.link):
				await self.send_death()
			if self.link.incoming and receive.in_run(state) and time.monotonic() - self.killed_at >= KILL_RETRY_SECONDS:
				self.killed_at = time.monotonic()
				self.kill(tick.controller)
		ring_writes = []
		if "RingLink" in self.tags:
			rings = ringlink.delta(self.link_prev, state)
			if rings:
				await self.send_msgs([{"cmd": "Bounce", "tags": ["RingLink"],
					"data": {"time": time.time(), "source": self.ring_link_id, "amount": rings}}])
			ring_writes = ringlink.receive(written, self.rings)
		self.rings = 0
		for entry, value in ring_writes:
			write_int(tick.controller, entry, value)
		self.link_prev = receive.with_writes(written, ring_writes)

	def patch_code(self, tick, names):
		"""Patch the lives and power the game's run init gives, from the items received."""
		controller = tick.controller
		if self.slot_data.get("mode"):
			self.patch_continue_lives(controller, receive.continue_lives(names, self.limit_lives))
		if self.slot is not None and not tick.state.in_game:  # the patched code runs at run start: patch it from a menu
			lives = receive.practice_lives(names, self.slot_data, self.limit_lives)
			self.patch_practice_lives(controller, lives)
			if self.practice_seed():
				# Extra and Start runs take the init's non-Practice lives branch: they get the same lives.
				self.patch_continue_lives(controller, lives)
				self.patch_practice_power(controller, receive.practice_power(names))

	def practice_seed(self):
		return self.slot is not None and self.slot_data.get("mode", 0) == 0

	def captured_cards(self):
		"""{"<owner>:<spell slot>"} captured in this seed, kept in server data storage: the save forgets a capture when the
		game crashes before writing it, and the server must not get a second check for that spell."""
		return set(self.stored_data.get(self.capture_key()) or {}) | self.captures_seen

	def capture_key(self):
		return f"th11_spells_{self.team}_{self.slot}"  # spell slots; th11_captures_ held card IDs

	def count_keys(self):
		"""Data storage keys of items_applied and traps_seen."""
		return f"th11_applied_{self.team}_{self.slot}", f"th11_traps_{self.team}_{self.slot}"

	async def detect_captures(self, controller, state, lower, shots, received):
		"""Capture checks the moment a card ends captured: the game keeps the running card's ID in its spell-card
		object and adds 1 to that card's capture count in the live save when it ends captured. So the client reads
		that one count when the card starts and when it ends: a few dwords, not the 25 KB that crashed dialogs."""
		if not self.slot_data.get("spell_card_keys"):
			return
		card = None
		if state.in_game and state.shot is not None and (read_entry(controller, addresses.ADDR_SPELL_FLAGS) or 0) & addresses.SPELL_ACTIVE:
			card = read_entry(controller, addresses.ADDR_SPELL_ID)
			card = card if card in range(addresses.SPELL_CARD_COUNT) else None
		running = self.spell_running  # (controller, card, its capture count at the start, run state) or None
		if running and (running[0] is not controller or running[1] != card):
			self.spell_running = None
			if running[0] is controller:
				await self.card_ended(controller, *running[1:], lower, shots, received)
		if card is not None and self.spell_running is None:
			count = self.card_count(controller, state.shot, card)
			if count is not None:
				self.spell_running = (controller, card, count, state)

	def card_count(self, controller, shot, card):
		"""`shot`'s capture count for `card` in the live save, or None if unreadable."""
		try:
			return read_int(controller, captures.count_address(resolve(controller, addresses.ADDR_SPELL_CARDS), shot, card), signed=True)
		except Exception:
			return None

	async def card_ended(self, controller, card, before, run, lower, shots, received):
		"""A card ended: captured if its count rose. Only a spell the owner hasn't captured in this seed (server data
		storage) sends its stage's next capture check; the save's older captures don't count."""
		now = self.card_count(controller, run.shot, card)
		if now is None or now <= before or detect.locked(run, shots, lower, self.slot_data, received):
			return
		slot = captures.spell_slot(card)
		entry = f"{captures.owner(run.shot, self.slot_data)}:{slot}"
		had = entry in self.captured_cards()
		self.captures_seen.add(entry)
		await self.send_msgs([{"cmd": "Set", "key": self.capture_key(), "default": {}, "want_reply": False,
			"operations": [{"operation": "update", "value": {entry: 1}}]}])
		sent = {LOCATION_NAMES.get(location) for location in self.checked_locations | self.locations_found} | self.captures_sent
		name = captures.capture_location(run.shot, run.stage, had, self.slot_data, sent)
		if name:
			logger.info(f"Spell card {card} captured: {name}")
			self.locations_found.add(location_table[name])
			self.captures_sent.add(name)
		else:
			logger.info(f"Spell card {card} captured ({'already captured in this seed' if had else 'no capture check left in this stage'})")

	def stage6_cleared(self):
		"""Owners (character, or shot with shot_type) whose Stage 6 Clear is checked, for a normal-mode linear Extra."""
		names = {LOCATION_NAMES.get(location) for location in self.checked_locations | self.locations_found}
		return {name[1:].split("] ")[0] for name in names if name and name.endswith("] Stage 6 Clear")}

	def unlock_extra(self, controller, shots):
		"""Set the Extra bit of `shots` in the live save; the menus read it, so no run is needed. Skipped until the save loads."""
		if not shots:
			return
		try:
			current = controller.read_bytes(resolve(controller, addresses.ADDR_EXTRA_UNLOCK), len(SHOT_TYPE_LIST))
		except Exception:  # null save pointer before the title loads it: retried next tick, so no log spam
			return
		new = receive.extra_unlock(current, shots)
		if new != current:
			write_entry(controller, addresses.ADDR_EXTRA_UNLOCK, new)

	def unlock_practice(self, controller, rows):
		"""Unlock `rows` in each shot's Practice table; the menu reads it live, so no run is needed. Only entries unlocked
		in this game process are ever locked again (receive.practice_unlock). Skipped until the save loads."""
		if self.practice_ours[0] is not controller:  # a restarted game reloaded the save from disk
			self.practice_ours = (controller, set())
		offsets = [shot * scoredat.CLEAR_SIZE for shot in range(len(SHOT_TYPE_LIST))]
		try:
			table = resolve(controller, addresses.ADDR_PRACTICE_UNLOCK)
			tables = [controller.read_bytes(table + offset, receive.PRACTICE_TABLE_SIZE) for offset in offsets]
		except Exception:  # null save pointer before the title loads it: retried next tick, so no log spam
			return
		for shot, (offset, current) in enumerate(zip(offsets, tables)):
			new, ours = receive.practice_unlock(current, shot, rows, self.practice_ours[1])
			self.practice_ours = (controller, ours)
			if new != current:
				write_entry(controller, addresses.ADDR_PRACTICE_UNLOCK, new, offset)

	def play_sound(self, controller, kind):
		"""MoF playSound: write the kind's sound ID for the sound cave to play on the game thread."""
		if kind is None:
			return
		if not self.item_sound:
			return
		sound_id = addresses.SOUND_IDS[kind]
		if addresses.ADDR_CUSTOM_SOUND_ID is None or sound_id is None:
			logger.info(f"Item sound ({kind}): pending the sound cave")
			return
		if self.sound_cave is not controller:  # once per game process; a failed install retries on the next sound
			base = controller.base_address
			try:
				# The cave before the call into it; a site already patched (an earlier client, same game) is kept.
				if controller.read_bytes(base + addresses.ADDR_SOUND_HACK_2, len(addresses.SOUND_CAVE)) != addresses.SOUND_CAVE:
					safe_patch(controller, base + addresses.ADDR_SOUND_HACK_2, addresses.EXPECTED_BYTES["ADDR_SOUND_HACK_2"], addresses.SOUND_CAVE)
				if controller.read_bytes(base + addresses.ADDR_SOUND_HACK_1, len(addresses.SOUND_HOOK)) != addresses.SOUND_HOOK:
					# The game runs this call every frame: safe_patch freezes it for the write (a torn hook write crashed the game).
					safe_patch(controller, base + addresses.ADDR_SOUND_HACK_1, addresses.EXPECTED_BYTES["ADDR_SOUND_HACK_1"], addresses.SOUND_HOOK)
			except PatchMismatch as e:
				logger.error(f"Item sound ({kind}) not played, unexpected game code: {e}")
				return
			self.sound_cave = controller
		write_int(controller, addresses.ADDR_CUSTOM_SOUND_ID, sound_id)

	def patch_continue_lives(self, controller, lives):
		"""Normal mode: a continue restores the lives from items (MoF setNormalContinueLives). Once per value and game process."""
		if self.continue_lives == (controller, lives):
			return
		self.continue_lives = (controller, lives)
		site = addresses.ADDR_NORMAL_CONTINUE_LIVES
		if site is None:
			logger.info(f"Continue lives ({lives}): pending the continue-lives code site")
			return
		try:
			patch_value(controller, controller.base_address + addresses.ADDR_NORMAL_CONTINUE_LIVES, addresses.EXPECTED_BYTES["ADDR_NORMAL_CONTINUE_LIVES"], addresses.NORMAL_CONTINUE_LIVES_CODE, lives)
		except PatchMismatch as e:
			logger.error(f"Continue lives not patched, unexpected game code: {e}")


	def patch_practice_lives(self, controller, lives):
		"""Practice runs start with the lives from items, not the game's 9 (as EoSD). Once per value and game process."""
		if self.practice_lives == (controller, lives):
			return
		self.practice_lives = (controller, lives)
		try:
			patch_value(controller, controller.base_address + addresses.ADDR_PRACTICE_STARTING_LIVES, addresses.EXPECTED_BYTES["ADDR_PRACTICE_STARTING_LIVES"], addresses.PRACTICE_STARTING_LIVES_CODE, lives)
		except PatchMismatch as e:
			logger.error(f"Practice lives not patched, unexpected game code: {e}")

	def patch_practice_power(self, controller, power):
		"""Every Practice run, retry and Extra starts with the packs' power, set in the game's run init so the shot
		level matches from the first frame. Once per value and game process."""
		if self.practice_power == (controller, power):
			return
		self.practice_power = (controller, power)
		try:
			patch_value(controller, controller.base_address + addresses.ADDR_PRACTICE_STARTING_POWER, addresses.EXPECTED_BYTES["ADDR_PRACTICE_STARTING_POWER"], addresses.PRACTICE_STARTING_POWER_CODE, power)
		except PatchMismatch as e:
			logger.error(f"Practice power not patched, unexpected game code: {e}")


async def game_loop(ctx: TouhouContext):
	"""Attach to th11.exe, poll it every POLL_SECONDS, reattach when the process restarts."""
	from ..game.memory import gameController
	controller, prev, runs = None, None, 0
	while not ctx.exit_event.is_set():
		await asyncio.sleep(POLL_SECONDS)
		if controller is None:
			try:
				controller = gameController()
			except Exception:
				continue
			logger.info(f"Attached to {GAME_NAME} (base 0x{controller.base_address:08X})")
			log_build(controller)
			logger.info("Demo Play: replays send no checks")
		try:
			controller.read_bytes(controller.base_address, 1)  # read_state hides read errors; this one means the process is gone
		except Exception as e:
			logger.info(f"Lost {GAME_NAME} ({e}), waiting for it to restart")
			controller, prev, runs = None, None, 0
			continue
		try:
			prev, runs = await ctx.poll(controller, prev, runs)
		except Exception:
			logger.exception("Game loop tick failed")  # keep prev and runs: the stage's run count must survive


def launch(*args: str):
	async def main(args):
		ctx = TouhouContext(args.connect, args.password)
		ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
		if gui_enabled:
			ctx.run_gui()
		ctx.run_cli()
		watcher = asyncio.create_task(game_loop(ctx), name="game loop")
		await ctx.exit_event.wait()
		await watcher
		await ctx.shutdown()

	parser = get_base_parser(description=SHORT_NAME + " Client")
	args, _ = parser.parse_known_args(args)

	import colorama
	colorama.just_fix_windows_console()
	asyncio.run(main(args))
