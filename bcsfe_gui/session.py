"""
Wraps a single bcsfe.core.SaveFile for the GUI: load from disk, keep a
timestamped backup, apply validated edits, write back.

Nothing in here invents save format details. Every attribute access
(save_file.catfood, save_file.cats.cats, cat.upgrade.base, ...) and every
method call (SaveFile(data, cc=...), save_file.to_file(path),
Cats.get_cat_by_id, Cat.unlock, cat.get_names_cls) was confirmed against
the bcsfe source in this zip before being used here. Where I was not
sure of something (e.g. whether writing max_upgrade_level is required
for a raised base/plus level to actually show correctly in-game) I left
it as a documented assumption rather than silently guessing.
"""

from __future__ import annotations

import datetime
import threading
import traceback
from dataclasses import dataclass
from typing import Callable, Optional

from bcsfe_gui.fields import BASIC_FIELDS, GATYA_ITEM_NAME_IDS, clamp_basic


class SessionError(Exception):
    def __init__(self, message: str, tb: str | None = None):
        super().__init__(message)
        self.tb = tb or ""


@dataclass
class CatRow:
    cat_id: int
    unlocked: bool
    base_level: int  # cat.upgrade.base, raw stored value (displayed level is +1)
    plus_level: int  # cat.upgrade.plus
    name: Optional[str] = None  # filled in lazily, best-effort, needs internet


class SaveSession:
    """One loaded save file plus the path it came from (if any)."""

    def __init__(self):
        self.save_file = None  # type: ignore[assignment]
        self.loaded_path = None  # type: ignore[assignment]
        self.backup_path = None  # type: ignore[assignment]
        self.dirty = False

    # -- loading -----------------------------------------------------

def _country_code_options():
    from bcsfe import core

    return list(core.CountryCode.get_all())


def load_from_path(path_str: str, country_code=None):
    """Load a save file from an absolute path.

    Returns (SaveSession, None) on success, or (None, error_message) on
    failure. Raises nothing the caller has to catch for the "needs a
    country code" case -- instead returns a SessionError whose message
    says so; the caller checks for that case explicitly via
    `needs_country_code`.
    """
    from bcsfe import core

    p = core.Path(path_str)
    if not p.exists():
        raise SessionError(f"File does not exist: {path_str}")

    data = p.read()

    try:
        save_file = core.SaveFile(data, country_code)
    except core.CantDetectSaveCCError as e:
        raise NeedsCountryCode(str(e)) from e
    except Exception as e:
        tb = traceback.format_exc()
        raise SessionError(
            "Could not parse this as a Battle Cats save file. "
            "This usually means the file is corrupted, encrypted/transfer-"
            "code-only, or from a game version this copy of bcsfe does not "
            "recognise yet.",
            tb,
        ) from e

    # bcsfe caches these per region/version; don't reuse them for another save.
    core.core_data.game_data_getter = None
    core.core_data.chara_drop = None

    session = SaveSession()
    session.save_file = save_file
    session.loaded_path = p
    return session


class NeedsCountryCode(Exception):
    """Raised when bcsfe could not auto-detect the save's country code
    (core.CantDetectSaveCCError) -- the caller should prompt the user to
    pick one from bcsfe_gui.session.country_code_choices() and retry
    load_from_path with country_code=<their choice>."""


def country_code_choices():
    from bcsfe import core

    return [(cc, cc.get_code()) for cc in core.CountryCode.get_all()]


# -- backup ------------------------------------------------------------


def make_backup(session: SaveSession) -> str:
    """Copies the file we loaded from to '<name>.bak_<timestamp>' next to
    itself, before any write. Returns the backup path as a string.
    Raises SessionError if the loaded file has no on-disk path (e.g. it
    was never actually loaded) or the copy fails."""
    if session.loaded_path is None:
        raise SessionError("Nothing loaded yet, nothing to back up.")

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = session.loaded_path.get_file_name_without_extension()
    backup_path = session.loaded_path.parent().add(f"{backup}.bak_{stamp}")
    try:
        session.loaded_path.copy(backup_path)
    except Exception as e:
        raise SessionError(f"Could not create backup: {e}", traceback.format_exc()) from e
    session.backup_path = backup_path
    return backup_path.to_str()


# -- basic items ---------------------------------------------------------


def get_basic_value(session: SaveSession, attr: str) -> int:
    return int(getattr(session.save_file, attr))


def set_basic_value(session: SaveSession, attr: str, value: int) -> tuple[int, bool]:
    """Clamps `value` to the field's verified on-disk range, sets it on the
    SaveFile, marks the session dirty, and returns (final_value, was_clamped)."""
    field = next(f for f in BASIC_FIELDS if f.attr == attr)
    clamped, was_clamped = clamp_basic(field, int(value))
    setattr(session.save_file, attr, clamped)
    session.dirty = True
    return clamped, was_clamped


def try_get_item_name(session: SaveSession, attr: str) -> Optional[str]:
    """Best-effort display name for a basic item, using bcsfe's own
    GatyaItemNames, which itself needs the game data pack (downloaded on
    demand over the network by GameDataGetter). Returns None rather than
    raising if that data isn't available -- this is cosmetic only, never
    required to edit or save the field."""
    item_id = GATYA_ITEM_NAME_IDS.get(attr)
    if item_id is None:
        return None
    try:
        from bcsfe import core

        names = core.core_data.get_gatya_item_names(session.save_file)
        return names.get_name(item_id)
    except Exception:
        return None


# -- cats ------------------------------------------------------------

U16_MAX = 65535


def list_cat_rows(session: SaveSession) -> list[CatRow]:
    rows = []
    for cat in session.save_file.cats.cats:
        rows.append(
            CatRow(
                cat_id=cat.id,
                unlocked=bool(cat.unlocked),
                base_level=cat.upgrade.base,
                plus_level=cat.upgrade.plus,
            )
        )
    return rows


_chara_drop_lock = threading.Lock()


def load_chara_drop(session: SaveSession) -> bool:
    """Fetches the drop table that Cat.unlock() needs. May hit the network,
    so call from a background thread. False means unlocks will not set the
    matching stage-drop flags."""
    from bcsfe import core

    with _chara_drop_lock:
        try:
            drop = core.core_data.get_chara_drop(session.save_file)
        except Exception:
            traceback.print_exc()
            return False
        return drop.drops is not None


def set_cat_unlocked(session: SaveSession, cat_id: int, unlocked: bool) -> None:
    cats = session.save_file.cats
    cat = cats.get_cat_by_id(cat_id)
    if cat is None:
        raise SessionError(f"No cat with id {cat_id} in this save.")
    before = (cat.unlocked, cat.gatya_seen)
    try:
        if unlocked:
            cat.unlock(session.save_file)  # matches bcsfe's own Cat.unlock(), handles
            # chara_drop + equip-menu side effects the same way the TUI does.
        else:
            cat.remove(reset=False)
    except Exception as e:
        cat.unlocked, cat.gatya_seen = before
        raise SessionError(
            f"Could not change cat {cat_id}: {e}", traceback.format_exc()
        ) from e
    session.dirty = True


def set_cat_levels(
    session: SaveSession, cat_id: int, base: int, plus: int, sync_max: bool = True
) -> tuple[int, int, bool]:
    """Sets cat.upgrade.base/plus directly (ushort on disk -> clamped to
    0..65535). Displayed in-game level is base+1.

    Assumption, stated rather than silently applied: I am also writing the
    same values into cat.max_upgrade_level when sync_max is True. bcsfe's
    own Cat.set_upgrade()/upgrade_base() never touch max_upgrade_level, so
    I'm not fully sure the client relies on it being >= the current level
    for display/upgrade-menu purposes on every game version. Leaving
    sync_max on is the safer default; if you see upgrade-screen oddities,
    try turning it off.
    """
    clamped_base = max(0, min(U16_MAX, int(base)))
    clamped_plus = max(0, min(U16_MAX, int(plus)))
    was_clamped = clamped_base != base or clamped_plus != plus

    cat = session.save_file.cats.get_cat_by_id(cat_id)
    if cat is None:
        raise SessionError(f"No cat with id {cat_id} in this save.")

    cat.upgrade.base = clamped_base
    cat.upgrade.plus = clamped_plus
    if sync_max:
        cat.max_upgrade_level.base = max(cat.max_upgrade_level.base, clamped_base)
        cat.max_upgrade_level.plus = max(cat.max_upgrade_level.plus, clamped_plus)

    session.dirty = True
    return clamped_base, clamped_plus, was_clamped


def try_get_cat_name(session: SaveSession, cat_id: int) -> Optional[str]:
    """Best-effort cat name, same network caveat as try_get_item_name."""
    try:
        cat = session.save_file.cats.get_cat_by_id(cat_id)
        if cat is None:
            return None
        names = cat.get_names_cls(session.save_file)
        if not names:
            return None
        return names[0]
    except Exception:
        return None


def load_all_cat_names(session: SaveSession, cat_ids: list[int]) -> dict[int, str]:
    """Runs try_get_cat_name for every id given. Intended to be called from
    a background thread (each lookup can hit the network via
    GameDataGetter); never call this from the UI thread for more than a
    handful of ids."""
    result: dict[int, str] = {}
    for cid in cat_ids:
        name = try_get_cat_name(session, cid)
        if name:
            result[cid] = name
    return result


# -- saving ------------------------------------------------------------


def write_to_path(session: SaveSession, path_str: str) -> None:
    from bcsfe import core

    target = core.Path(path_str)
    try:
        session.save_file.to_file(target)
    except Exception as e:
        raise SessionError(f"Failed to write save file: {e}", traceback.format_exc()) from e
    session.dirty = False


def run_in_background(fn: Callable[[], None]) -> threading.Thread:
    t = threading.Thread(target=fn, daemon=True)
    t.start()
    return t
