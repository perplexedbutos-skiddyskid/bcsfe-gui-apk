"""
Field metadata for the "Basic Items" screen.

Every (attribute, bits) pair below was read directly out of
bcsfe/core/io/save.py (where the attribute is assigned from
self.data.read_int()/read_byte() during SaveFile.load()) and
bcsfe/core/io/data.py (which defines read_int/write_int as a signed
32-bit struct.pack("i", ...) and read_byte/write_byte as signed 8-bit).
Nothing here is guessed: if a field isn't listed, it's because I did not
verify its on-disk type, not because I assumed one.

I32_MAX is used as the upper clamp for the i32 fields because write_int
uses struct.pack with a signed 32-bit format: a value above this raises
OverflowError at save time, which -- happening deep inside to_file() --
would otherwise look like a mysterious crash on write rather than an
input problem. Clamping here, with a visible warning, is the "improve
some things" change for this screen: the original TUI (dialog_creator's
MaxValue.i32) also clamps on the way in, so this keeps that same
behaviour but surfaces it in the GUI instead of silently min()-ing.
"""

from __future__ import annotations

from dataclasses import dataclass

I32_MAX = 2**31 - 1
I8_MAX = 127

GATYA_ITEM_NAME_IDS = {
    # Verified by reading bcsfe/cli/edits/basic_items.py, which passes these
    # exact literal ids to get_gatya_item_names(save_file).get_name(id) for
    # the matching field. Only ids I actually found a call site for are
    # listed; fields without a verified id just show their label, with no
    # item name lookup attempted.
    "catfood": 22,
    "xp": 6,
    "normal_tickets": 20,
    "rare_tickets": 21,
    "platinum_tickets": 29,
    "legend_tickets": 145,
    "platinum_shards": 157,
    "np": 7,
    "hundred_million_ticket": 212,
}


@dataclass(frozen=True)
class BasicField:
    attr: str  # SaveFile attribute name, verified against save.py
    label: str
    min_value: int
    max_value: int
    note: str = ""


BASIC_FIELDS: list[BasicField] = [
    BasicField("catfood", "Cat Food", 0, I32_MAX),
    BasicField("xp", "XP", 0, I32_MAX),
    BasicField("normal_tickets", "Normal Tickets", 0, I32_MAX),
    BasicField("rare_tickets", "Rare Tickets", 0, I32_MAX),
    BasicField("platinum_tickets", "Platinum Tickets", 0, I32_MAX),
    BasicField("platinum_shards", "Platinum Shards", 0, I32_MAX,
               "10 shards = 1 Platinum Ticket in-game; this does not auto-convert them."),
    BasicField("legend_tickets", "Legend Tickets", 0, I32_MAX),
    BasicField("np", "NP", 0, I32_MAX),
    BasicField("hundred_million_ticket", "100 Million Ticket count", 0, I32_MAX,
               "Unusual values here are a known red flag for ban-detection; your call."),
]


def clamp_basic(field: BasicField, value: int) -> tuple[int, bool]:
    """Returns (clamped_value, was_clamped)."""
    clamped = max(field.min_value, min(field.max_value, value))
    return clamped, clamped != value
