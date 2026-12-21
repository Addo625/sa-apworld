# Touhou 11 ~ Subterranean Animism for Archipelago

An [Archipelago](https://github.com/ArchipelagoMW/Archipelago) world and client for Touhou 11 (v1.00a `th11.exe`). Logic and main ideas are ported from Nepley's randomizers for Touhou 6, 7 and 8.

You start with one shot type, no resources and only Lunatic. You play stage by stage in Practice mode; items unlock stages and make them easier to clear. The goal is to beat Utsuho (Stage 6), and optionally Koishi (Extra).

## Getting started

Needs Archipelago 0.6.7 or later.

**Back up your `score.dat` first** if you care about your scores and Practice stage access.

1. Put `th11.apworld` in Archipelago's `custom_worlds` folder.
2. Generate with a YAML: start from [`examples/template.yaml`](examples/template.yaml), or pick one of the other [examples](examples/) (Normal mode, shot types, the Extra stage, traps, key locks).
3. Open the **Touhou SA Client** from the Archipelago launcher and connect to the server.
4. Start the game, or type `/launch` (if it can't find `th11.exe`, it asks where it is).

**Set the volume (Option screen) before connecting.** While connected, the client keeps the menu cursor off locked difficulties, and the Option screen looks like the difficulty select to it, so the cursor jumps off the BGM row.

The client finds the game by its process name, so it also works under the thcrap English patch. When it attaches it names your `th11.exe` build. If something doesn't work (a Steam copy, or vpatch/thprac loaded), run `/selftest`: it checks every place in the game's code the client patches.

## How it works

- **Practice mode:** each stage opens with a Next Stage item. Runs started from **Start** also count, for every stage open to your shot type, but a continue voids the rest of that stage's checks until you clear it without one.
- **Normal mode:** full runs from Stage 1, with no Next Stage items. Continues are unlimited, and a continue gives back the lives you got from items.
- **Gates:** logic expects some lives, power and an easier difficulty before the later stages. A gate is a promise about where items are placed, not a lock: you can play a stage before you meet it.
- **Spell Card Keys** (on by default): capturing spells sends checks, and the keys you receive open the key locks on the last stages.

### Locations

For each character (or each shot type, with Shot Type Check), in stages 1 to 6:
- Midboss Defeated (Stage 4: Orin's first and second appearance, each survived until she leaves)
- Boss Defeated
- Stage Cleared

Also, depending on options:
- **Difficulty Check:** midboss and boss checks once per difficulty, e.g. `[Hard][Reimu] Yamame Defeated`.
- **Extra Stage:** `Sanae - Midboss`, `Koishi Defeated` and `Stage Extra Clear`.
- **Spell Card Keys:** `Stage N - Capture k`, sent when you capture your k-th different spell in stage N. The same spell on another difficulty counts once, and captures from before the seed don't count.

### Items

| Item | Effect |
|---|---|
| Reimu A/B/C, Marisa A/B/C | Unlock a shot type |
| Next Stage (or `Stage 2` .. `Stage 6`) | Opens the next stage in Practice |
| Extra Stage | Opens the Extra stage |
| +0.50 Power | Every Practice run starts with 0.50 more power (at most 4.00) |
| +1 Life | Every Practice run starts with one more spare life |
| Lower Difficulty | Unlocks the next easier difficulty |
| Spell Card Key | Counts toward the key locks |
| +0.05 Power | Filler |

**Traps** (off by default) replace some filler: -50% Power, -1 Life (never a game over), No Focus, Reverse Movement, Aya Speed, Freeze and Power Drain.

## Options

Every option is explained in [`examples/template.yaml`](examples/template.yaml). The main ones:

| Option | What it does |
|---|---|
| `mode` | `practice` (default), `normal_dynamic` (runs at the lowest difficulty you have, never Easy) or `normal_static` (you pick the difficulty) |
| `stage_unlock` | Stage items are global, per character or per shot type |
| `progressive_stage` | On: Next Stage items open stages in order. Off: each stage has its own item |
| `shot_type` | Each shot type has its own checks |
| `difficulty_check` | Midboss and boss checks per difficulty; `check_multiple_difficulty` also sends the easier ones you have |
| `exclude_lunatic` | Start on Hard instead of Lunatic |
| lives / power / difficulty for stages 3-4, 5-6 and Extra | What logic expects before those stages; earlier stages ramp up to it. `a_little_bit_of_luck` rounds the difficulty in your favor |
| `extra_stage` | `exclude`, `linear` (a 7th stage) or `apart` (its own item, logic expects it after Stage 6) |
| `utsuho_endings` | Goal: Stage 6 cleared once, with both characters, or with `utsuho_shots` shot types |
| `koishi_endings` | Also need Extra cleared: none, once or with both characters |
| `spell_card_keys`, `captures_per_stage`, `capture_slots` | Capture checks: how many per stage, per character or shared |
| `key_lock_final`, `key_lock_toll`, `key_lock_slack` | Keys needed for Stage 6 (or the goal, or Extra) and optionally an earlier stage; `key_lock_slack` spare keys are placed before each lock |
| `traps`, trap weights, `trap_duration` | Percentage of filler that is traps, how often each one shows up, and how long they last |
| `death_link`, `death_link_trigger`, `death_link_amnesty` | Share deaths: on every life lost or only on a game over, forgiving some first |
| `ring_link` | Share power gained and lost with other RingLink players (0.05 power is one ring) |
| `min_lives`, `limit_lives` | Spare lives every Practice run starts with, and the most lives items can give you |

## Client

### Commands

| Command | What it does |
|---|---|
| `/launch` | Start the game |
| `/tracker` | Show the tracker (also in the Tracker tab) |
| `/messages mine\|all` | Show only your items (default) or everyone's |
| `/itemsound on\|off` | Play a sound when an item arrives (on by default) |
| `/deathlink on\|off` | Turn DeathLink on or off |
| `/deathlink_trigger life\|game_over` | When your death is sent |
| `/deathlink_amnesty 0-10` | Deaths forgiven before one is sent |
| `/ringlink on\|off` | Turn RingLink on or off |
| `/limits 0-9` | The most lives items can give you |
| `/selftest` | Check your `th11.exe` build and the code the client patches |

### Tracker

The **Tracker** tab (or `/tracker`) lists every stage for each character you have (each shot type with Shot Type Check or per-shot stage unlocks):
- **OPEN**: unlocked, and you have everything logic expects;
- **PLAYABLE**: you can play it, but logic expects more first (e.g. `+0.50 Power 0/2, Hard: Lower Difficulty 0/1`);
- **LOCKED**: it still needs its stage item (`Next Stage 1/2`, `Stage 3`, `Extra Stage`).

Each line also shows the boss checks left and the capture checks sent. The top shows the goal's progress, your keys, and your +1 Life, power and Lower Difficulty counts.

## Development

`main` is the client players get. The `dev` branch is `main` plus one commit that adds the tools used to build it: memory probes (`/probe`, `/memsearch`, `/peek`, `/poke`, `/ptrscan`, `/playerfloats`), `/writelog`, the `/perf` stutter trace, `/receivedeath`, and `tools/frametimes.py` and `tools/scoredat.py`. They live in files `main` doesn't have (`th11/dev/`), so keeping `dev` current is `git switch dev` then `git merge main`. A dev build is the usual build run on `dev`.

## Building

Scripts for each platform live in `tools/mac/` (`.sh`) and `tools/windows/` (`.bat`); each waits for a key before closing, so a double-clicked window stays readable. `tools/mac/build_apworld.sh` (Windows: `tools\windows\build_apworld.bat`) writes `dist/th11.apworld`. On Windows, `tools\windows\install_apworld.bat [Archipelago folder]` also copies it into Archipelago's `custom_worlds` (default `C:\ProgramData\Archipelago`). `tools/mac/check_apworld.sh` (or `check_apworld.bat`) builds it, generates a seed from the zip with the dev Archipelago checkout (`tools/mac/setup_dev.sh` or `setup_dev.bat`), and checks that AP loaded the zip, not the dev symlink.
