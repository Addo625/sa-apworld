# Code map

Where things live in `th11/`, and what each module owns. Three layers: the **world** (what a seed contains, run by Archipelago's generator), **game** (talking to th11.exe's memory) and **client** (playing a seed: reading the game, sending checks, applying items). The client uses the other two; game uses neither.

## World (Archipelago's names)
| Module | Owns |
|---|---|
| `__init__.py` | `TH11World`: builds the item pool, gates and key locks, slot_data; launches the client. |
| `Options.py` | Every YAML option, with its player-facing description. |
| `Items.py` | The item table (names, IDs, classifications, counts). |
| `Locations.py` | The location table (boss checks, captures, appearances) and their IDs. |
| `Regions.py` | Regions per owner and stage, and where each location sits. |
| `Rules.py` | Logic: what opens a stage, gate requirements, key locks, the goal. Also used by the client to agree with logic. |
| `data.py` | Game facts both sides share: characters, shot types, difficulties, stages and their checks, capture caps. |

## Game: th11.exe's memory (`game/`)
| Module | Owns |
|---|---|
| `addresses.py` | The memory map: every `ADDR_*` with its source, code patch sites and bytes, sound IDs, known builds. |
| `memory.py` | `gameController`: attaches to th11.exe, raw reads/writes, freezing the game for code patches. The only module touching pymem. |
| `entries.py` | Reading and writing table entries (static offsets and pointer chains); a write must target an `ADDRESS_TABLE` entry. |
| `state.py` | `GameState`: one snapshot of the game (in a run, stage, lives, power, boss up, …) decoded from the table. |
| `patching.py` | Guarded code patches (check the original bytes, write frozen) and `/selftest`. |
| `scoredat.py` | The save file's format (practice tables, spell card records); stdlib only, so `tools/scoredat.py` can use it. |

## Client: playing a seed (`client/`)
| Module | Owns |
|---|---|
| `context.py` | `TouhouContext` and the game loop. `poll` runs one tick as named steps: track the stage and spell card, find and send checks, guard the menu, apply items, unlock menus, run traps and links, patch code. |
| `detect.py` | Which checks a run sends: boss-field runs, stage clears, locked or voided stages. |
| `captures.py` | Spell capture checks: which card was captured, whose slot it fills, captures per stage. |
| `receive.py` | What received items do: lives, power, difficulty, Practice/Extra unlocks, the item sound, the goal. |
| `guard.py` | The menu guard: keeps the cursor off locked difficulties and shots. |
| `traps.py` | Trap items over time (speed traps, power drain, -1 Life). |
| `deathlink.py`, `ringlink.py` | DeathLink and RingLink. |
| `tracker.py` | The client's Tracker tab text. |
| `commands/` | Client slash commands: `play.py` (tracker, messages, launching the game), `links.py` (link settings), `selftest.py` (the build line and `/selftest`). |

## Dev tools (`dev/`, hidden until `/devmode`)
| Module | Owns |
|---|---|
| `commands.py` | `DevCommands`: `/probe`, `/memsearch`, `/peek`, `/poke`, `/ptrscan`, `/playerfloats`, `/writelog`, `/perf`, `/receivedeath`. |
| `probe.py` | The probe helpers: format the table, search memory, scan for pointers, parse addresses; the write log. |
| `perf.py` | The `/perf` trace on the QueryPerformanceCounter clock, for `tools/frametimes.py`. |
| `hooks.py` | Wraps the client and `gameController` from outside when `/perf` or `/writelog` turns on, so the client's own code carries no instrumentation. |

`DevCommands` hides its own commands from dispatch and `/help` until `/devmode`, which isn't a command itself: the unknown-command handler catches it. Tests: `th11/test/test_dev.py`.

## Elsewhere
- `th11/test/`: the tests, one file per module or feature.
- `tools/`: build/install scripts, `scoredat.py` (the save decoder) and `frametimes.py` (stutter analysis).
- `.scratch/th11-apworld/`: the tickets; `AGENTS.md`: how work is done here.
