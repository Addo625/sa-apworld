# Touhou 11 ~ Subterranean Animism Apworld

This is an implementation of Touhou 11 (v1.00a `th11.exe`) for [Archipelago](https://github.com/ArchipelagoMW/Archipelago).<br />

Logic and main ideas ported from Nepley's Randomizers for Touhou 6,7 and 8

## How does this randomizer work ?
At the start, you have only one shot type, zero resources and only the Lunatic difficulty.<br />
You play stage by stage in Practice Mode and unlock the stages progressively. Each item makes the stages easier to clear.<br />
In Practice mode, runs started from **Start** (the normal game) also count, for every stage open to your shot type, but a continue voids the rest of that stage's checks until you clear it without one.<br />
**Goal:** clear Stage 6 (Utsuho) once, with both characters, or with N shot types, plus optionally the Extra stage (Koishi) once or with both characters (see **Utsuho Endings** and **Koishi Endings**).

## Locations
For each character (Reimu, Marisa), or each shot type with **Shot Type Check**, in stages 1 to 6:
* Midboss Defeated (Stage 4 instead: Cat Orin's First and Second Appearance, each survived until she leaves)
* Boss Defeated
* Stage Cleared

With **Difficulty Check**, midboss and boss checks exist once per difficulty (`[Hard][Reimu] Yamame Defeated`).

With **Extra Stage**: `Sanae - Midboss`, `Koishi Defeated` and `Stage Extra Clear` per character or shot type (no difficulty checks).

With **Spell Card Keys** (on by default): `Stage N - Capture k` for the k-th different spell you capture in stage N, per character (or shot type, or shared). The same spell on another difficulty counts once. The check is sent as soon as the card ends captured. A spell counts once per character in a seed: with **Capture Slots** per_character, a character's three shots share one set of capture checks (use **Shot Type Check** for a set per shot). Captures made before the seed don't matter.

**Key locks** (Practice mode): Spell Card Keys open stages. `key_lock_final` (default 6) closes Stage 6 and Extra until you hold that many keys (or, with `key_lock_final_target`, only the goal or only Extra); `key_lock_toll` optionally closes an earlier stage too (`key_lock_toll_stage`, 3-5). A locked stage needs its Next Stage *and* the keys, and stays out of the Practice menu until then. Keys are held, never spent. Logic places `key_lock_slack` (default 2) extra keys before each lock, so a few missed captures never leave you stuck. `spell_card_keys_in_pool` (default 12) is how many keys exist; `spell_card_keys_local` keeps them in your own game. The tracker shows one key row under the goal: keys held, and what each lock opens at.

## Items
* Shot Types (Reimu A/B/C, Marisa A/B/C)
* Next Stage (Practice Mode): global, per character or per shot type; `Stage 2` .. `Stage 6` without Progressive Stage Unlock
* Extra Stage (with **Extra Stage** apart, or linear without Progressive Stage Unlock), grouped like Next Stage: with global unlocks the item is `Extra Stage`, per character `[Reimu] Extra Stage`, per shot type `[Reimu A] Extra Stage`.
* +0.50 Power: every Practice run starts with 0.50 power per pack received (at most 4.00), on every stage
* +1 Life: every Practice run starts with one spare life per item received (plus **Min Lives**)
* Spell Card Key (with **Spell Card Keys**): opens the key locks
* Lower Difficulty

**Filler**: +0.05 Power

## Options
**Mode:** practice (stage by stage in Practice Mode), normal_dynamic or normal_static. Normal mode is a full run from Stage 1: there are no Next Stage items (an apart Extra keeps its Extra Stage item), and the gates are lives, power, difficulty and shot type. With difficulty_check, normal_dynamic acts as normal_static. normal_dynamic keeps each run at the lowest difficulty your Lower Difficulty items open (never Easy). In Normal mode a continue is meant to restore one life per `+1 Life` received (up to 8); that needs the continue-lives code site (ticket 34) and does nothing until then.

**Stage Unlock:** Stage unlocks are global, per character, or per shot type. Per shot type needs Shot Type Check or Difficulty Check; otherwise it acts as per character.

**Progressive Stage Unlock:** On, `Next Stage` items unlock stages in order. Off, each stage has its own item; logic still expects the earlier stages' items, and gates are lowered more to keep seeds fillable.

**Shot Type Check:** Each shot type has its own checks instead of each character.

**Difficulty Check:** Midboss and boss checks are separate per difficulty; a difficulty's checks need its Lower Difficulty items.

**Multiple Difficulty Check:** With Difficulty Check, beating a boss also sends its checks on the lower difficulties you have unlocked.

**Exclude Lunatic:** You can exclude the Lunatic difficulty and therefore start on Hard.

**Resources:** You can set the lives, power packs and difficulty expected for stages 3/4 (Yuugi, Satori) and stages 5/6 (Orin, Utsuho). The requirement ramps up stage by stage: stages 1-6 expect 0, 0, mid/2, mid, (mid+end)/2, end, each rounded down, and a difficulty counts as the Lower Difficulty items it needs. **A Little Bit of Luck** rounds the difficulty's halves up instead, so Stages 3 and 5 expect the easier difficulty when they fall between two (lives, power and keys are unchanged). A gate is a promise about item placement, not a lock: logic expects you to have it before playing the stage, so it may sit anywhere earlier. If a gate can't fit in the locations open before its stage, it is lowered and generation logs a warning naming the stage.

**Extra Stage:** exclude, linear (a 7th stage: one more Next Stage, or an Extra Stage item after Stage 6 without Progressive Stage Unlock) or apart (its own Extra Stage item; logic still expects Stage 6 first). Lives and power packs expected for Koishi are set separately.

**Utsuho Endings:** once (either character), both characters, or shot types: Stage 6 cleared with **Utsuho Shots** (1–6) different shot types (turns Shot Type Check on).

**Koishi Endings:** none, once, or both characters; the goal then needs these Extra clears as well as Utsuho's (turns the Extra stage on, linear, if it's excluded).

**Death Link:** Not implemented yet; the option does nothing.

## How to use

**Back up your score.dat if you care about your scores and practice stage access.**

1. Put `th11.apworld` in Archipelago's `custom_worlds` folder and generate with a YAML like [`examples/th11.yaml`](examples/th11.yaml).
2. Launch the game.
3. Launch the Touhou SA client found in the Archipelago launcher.
4. Connect the client to the server.

On attach the client names your `th11.exe` build. The addresses come from v1.00a (original), which every copy from the usual zip and thcrap's "v1.00a (original)" match. `/selftest` checks each code site the client patches, for example on a Steam copy or with vpatch/thprac loaded.

The client shows only items you send or receive; `/messages all` adds every other player's finds (Archipelago sends the whole multiworld's), `/messages mine` hides them again.

**Set the volume (Option screen) before connecting the client.** While connected, the client keeps the menu cursor off locked difficulties, and the Option screen looks like the difficulty select to it, so the cursor jumps off the BGM row.

### Tracker
The client's **Tracker** tab (or `/tracker`) shows, for each character you have (each shot type with **Shot Type Check** or per-shot stage unlocks), every stage as:
- **OPEN**: in logic, the stage is unlocked and you have everything its gate expects;
- **PLAYABLE**: the game lets you play it, but logic expects more first (e.g. `+0.50 Power 0/2, Hard: Lower Difficulty 0/1`);
- **LOCKED**: it still needs its stage item (`Next Stage 1/2`, `Stage 3`, `Extra Stage`).

Each line also counts the boss checks left on that stage and the capture checks sent (`captures 1/2`); each block says how many spells you've captured in this seed, since a capture check needs a spell not captured yet. The top shows the goal's progress and your `+1 Life`, power and Lower Difficulty counts.

### Stutters
TH11 drops a frame now and then by itself on modern Windows: about two 30 ms frames a minute were measured with the client closed, and the same with it connected and receiving items. The client reads the game from outside, so its polling costs the game nothing. Its few short freezes, which last a quarter of a millisecond while it patches code, never lined up with a dropped frame. If the drops bother you, try the usual fixes for the game itself: vpatch, or "Disable fullscreen optimizations" in `th11.exe`'s Properties → Compatibility.

To measure on your PC, the `dev` branch's client has `/perf` and `tools/frametimes.py` (see [Development](#development)).

## Linux / macOS (Wine) Notes

The Windows version of Archipelago must be installed in the same Wine prefix as Touhou.

* The client attaches to the game by process name (`th11.exe`), so it also finds the game when it runs under the thcrap English patch.
* If the client window doesn't render under Wine, start it with `--nogui`.

## Development

`main` is the client players get. The `dev` branch is `main` plus one commit that adds the tools used to build it: memory probes (`/probe`, `/memsearch`, `/peek`, `/poke`, `/ptrscan`, `/playerfloats`), `/writelog`, the `/perf` stutter trace, `/receivedeath`, and `tools/frametimes.py` and `tools/scoredat.py`. They live in files `main` doesn't have (`th11/dev/`), so keeping `dev` current is `git switch dev` then `git merge main`. A dev build is the usual build run on `dev`.

## Building

Scripts for each platform live in `tools/mac/` (`.sh`) and `tools/windows/` (`.bat`); each waits for a key before closing, so a double-clicked window stays readable. `tools/mac/build_apworld.sh` (Windows: `tools\windows\build_apworld.bat`) writes `dist/th11.apworld`. On Windows, `tools\windows\install_apworld.bat [Archipelago folder]` also copies it into Archipelago's `custom_worlds` (default `C:\ProgramData\Archipelago`). `tools/mac/check_apworld.sh` (or `check_apworld.bat`) builds it, generates a seed from the zip with the dev Archipelago checkout (`tools/mac/setup_dev.sh` or `setup_dev.bat`), and checks that AP loaded the zip, not the dev symlink.
