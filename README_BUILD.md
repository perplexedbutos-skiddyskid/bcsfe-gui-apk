# Battle Cats Save Editor - Android GUI (Kivy wrapper around bcsfe core)

## What this is

A Kivy GUI front-end that drives the `bcsfe` save-editing engine from your
uploaded `BCSFE-Python-main.zip` directly (its `src/bcsfe/` tree is vendored
unmodified into `bcsfe/` here). It does not go through `bcsfe.cli` at all
(no `input()`/TUI dialogs) -- the GUI reads and writes the same `SaveFile`
object the CLI does, using the same attributes and methods.

## Build status

**Not built or run anywhere in this session.** I have no network access and
no Android SDK/NDK/Kivy installed in this sandbox, so I could not run
`buildozer android debug` here, and there's no emulator or device to test
against. Every file does pass `python3 -m compileall` (syntax-clean,
including the entire vendored `bcsfe` tree), and every bcsfe API call in
`bcsfe_gui/` was checked against the actual source in your zip (attribute
names, field widths, method signatures) rather than written from memory --
but "compiles" is not "runs", and "runs" is not "produces a correct save".
Build it and test it against a real (ideally throwaway/backed-up) save
before trusting it with one you care about.

## How to actually build the APK

You need a Linux machine (WSL2 works) with internet access -- buildozer
downloads the Android SDK/NDK and python-for-android on first run, which
is a multi-GB, 30-60+ minute download the first time.

```bash
# 1. On a fresh Ubuntu 22.04/24.04 (or WSL2 Ubuntu):
sudo apt update
sudo apt install -y python3-pip python3-venv build-essential git zip unzip \
    openjdk-17-jdk autoconf libtool pkg-config zlib1g-dev libncurses-dev \
    libffi-dev libssl-dev cmake

python3 -m venv ~/bz-venv
source ~/bz-venv/bin/activate
pip install --upgrade pip
pip install buildozer cython

# 2. Copy this whole project folder onto that machine, cd into it:
cd bcsfe-gui-android

# 3. Build a debug APK:
buildozer android debug

# Output: bin/bcsfecats-0.1.0-arm64-v8a_armeabi-v7a-debug.apk
# Install on a connected device/emulator with:
buildozer android deploy run logcat
```

If a recipe fails to build for a dependency (`requests`'s transitive
dependencies are the most likely culprit -- `chardet`/`idna`/`urllib3`
versions sometimes need pinning for python-for-android), check the error,
pin that package's version in `buildozer.spec`'s `requirements =` line, and
rerun. I can't predict which pin you'll need without actually running the
build.

## What's implemented (for real, against verified SaveFile fields)

- Load a save file from an arbitrary path (file chooser + manual path
  entry), including the "couldn't auto-detect country code" case
  (`core.CantDetectSaveCCError`), with a picker for all `CountryCode`
  values.
- **Basic Items**: catfood, xp, normal_tickets, rare_tickets,
  platinum_tickets, platinum_shards, legend_tickets, np,
  hundred_million_ticket. Each is read/written as the exact `SaveFile`
  attribute bcsfe itself uses, clamped to the verified on-disk range (see
  "Ground truth" below) before being written back, with a visible warning
  if a typed value had to be clamped.
- **Cats**: list all cats from `save_file.cats.cats` (paged, 50/page),
  toggle unlocked (`Cat.unlock()` / `Cat.remove()`, same calls the CLI
  makes, so the same chara-drop/equip-menu side effects happen), and set
  base/plus upgrade level directly on `cat.upgrade`. Optional "Load names"
  button resolves cat names via bcsfe's own `get_names_cls()`, which needs
  network access to fetch the game's data pack -- falls back to showing
  the numeric cat ID with no crash if that's unavailable.
- **Save/Export**: writes a timestamped backup of the original file next
  to it before any overwrite, then calls `SaveFile.to_file()` (the same
  method the CLI uses, which re-serializes the whole save and recomputes
  the trailing MD5 hash) to either overwrite the original or write to a
  new path you type in.

## What's NOT implemented yet (said plainly, not hidden)

The original TUI has ~30 edit modules (talents, dojo, gamatoto/ototo,
missions, gatya, enigma, event stages, treasure, equip slots, and more).
This pass wires up the two highest-value, most-requested screens (basic
currencies, cat unlock/levels) end-to-end, properly validated, rather than
stubbing all ~30 at once. `bcsfe_gui/session.py` is written so each
additional feature is the same shape: a thin function that gets/sets real
`SaveFile`/`Cats`/`Cat` attributes with verified bounds, called from a new
screen in `bcsfe_gui/ui.py`. Talents (`core.TalentOrbs`/`Cat.talents`) and
Dojo/Gamatoto are the natural next additions if you want me to keep going.

## Ground truth / where every number in this code came from

- Field types and bit widths (`catfood` etc. are `read_int`/`write_int` =
  signed 32-bit; `cat.upgrade.base`/`.plus` are `read_ushort`/`write_ushort`
  = unsigned 16-bit) were read directly from
  `bcsfe/core/io/save.py` and `bcsfe/core/io/data.py` in your zip.
- The gatya item IDs used for optional display names (22=catfood,
  6=xp, 20=normal_tickets, 21=rare_tickets, 29=platinum_tickets,
  145=legend_tickets, 157=platinum_shards, 7=np, 212=hundred_million) were
  read from the literal `get_name(N)` calls in
  `bcsfe/cli/edits/basic_items.py` -- not guessed.
- `set_cat_levels()` also writes `cat.max_upgrade_level` to keep it >= the
  level you set, as a documented *assumption* (bcsfe's own
  `Cat.upgrade_base()`/`set_upgrade()` don't touch it) -- this is flagged
  in the docstring in `session.py`, not silently done. If you see anything
  odd in the in-game cat upgrade screen after using this, that's the first
  thing to check, and you can turn it off (`sync_max=False`) by editing
  `CatRowWidget.apply_levels()`.
- There is no save-file encryption layer in this codebase beyond the
  trailing salted-MD5 hash (`SaveFile.get_new_hash`/`set_hash`, both
  `hashlib`-based) -- confirmed by reading `save.py` end to end, not
  assumed. No crypto library beyond stdlib `hashlib`/`hmac` is needed.

## Known gaps to check before relying on this

1. **Android scoped storage.** On Android 11+, apps can't freely browse
   arbitrary paths like the game's own private save folder without extra
   permissions (`MANAGE_EXTERNAL_STORAGE`, which Google Play restricts for
   most apps) or the system Storage Access Framework (which this build
   does not implement -- it uses Kivy's plain `FileChooserListView` plus a
   manual-path text field). Realistic workflow until that's added: pull
   `SAVE_DATA` to a visible shared folder (or use the in-game "transfer"
   flow / `adb pull`) before opening it here.
2. The Cat list is a plain `ScrollView`/`GridLayout`, paged 50 rows at a
   time, not a `RecycleView` -- a deliberate simplicity-over-raw-perf
   choice explained in `bcsfe_gui/ui.py`'s module docstring. If scrolling
   a page of 50 is noticeably janky on a real device, that's the first
   thing worth optimizing.
3. `android.api`/`android.minapi`/`android.archs` in `buildozer.spec` are
   reasonable current defaults, not something tested against a specific
   device.

## Files

- `main.py` -- Kivy app entry point.
- `bcsfe_gui/startup.py` -- initializes the vendored bcsfe core with
  Android-appropriate paths (re-implements what `bcsfe.__main__.migrate()`
  + `main()` do, without pulling in the CLI event loop).
- `bcsfe_gui/session.py` -- load/backup/edit/save logic against real
  `SaveFile` objects.
- `bcsfe_gui/fields.py` -- basic-item field definitions with verified
  min/max bounds.
- `bcsfe_gui/ui.py` -- all screens (Kivy `kv` + Python).
- `bcsfe/` -- your uploaded bcsfe core+cli library, unmodified.
- `buildozer.spec` -- Android packaging config.

## Checks to run yourself, in order

1. `buildozer android debug` completes and produces an APK (catches any
   recipe/dependency issue I couldn't see without network access).
2. Install on a device/emulator, open the app, confirm the loading screen
   clears to the Home screen (confirms `bcsfe_gui.startup.initialize_bcsfe`
   actually works against a real Android filesystem).
3. Load a **copy** of a real `SAVE_DATA`, check the detected country code
   and game version shown on the Hub screen look right.
4. Change one Basic Items value, apply, save-as to a new file, and diff
   that new file against the original with the CLI (`bcsfe`, if you have
   it installed on a PC) or re-open it in this app to confirm the value
   stuck and nothing else changed unexpectedly.
5. Only then try it against a save you actually care about, and only after
   confirming the automatic backup step produced a real, restorable file.
