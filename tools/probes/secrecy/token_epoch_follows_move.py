#!/usr/bin/env python3
"""Probe: the epoch of a moved piece changes the token of a public variable (SEMANTICS 5.4, 11.4, 11.5; SPEC 14.3).

Scenario. `var marked: Card, public` holds one card of a deck. Cards move one at a
time from the deck (a `hidden` zone, or a `count_only` zone) to a player's hand.
Another viewer, Carol, receives the projected events and the projected variable.

The probe runs `relocate` as SEMANTICS 5.4 gives it, projects the events as
SEMANTICS 11.5 gives it, and projects the variable as SEMANTICS 11.4 gives it.
It compares two worlds that differ only in which card `marked` holds.

Exit 1 when Carol's projections of the two worlds differ only in the token of
the variable, and that difference tells her which move took the marked card.
"""
import hashlib
import hmac
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = (ROOT / "specs/komaji/SPEC.md").read_text()
SEM = (ROOT / "specs/komaji/SEMANTICS.md").read_text()


def has(text, pattern):
    return re.search(pattern, text, re.S) is not None


rules = {
    "relocate raises the epoch when the container changes": has(
        SEM, r"if container\(to\) != container\(from\) \{.*?piece\(id\)\.epoch \+= 1;"),
    "the token message holds the epoch": has(
        SEM, r'token   = "t:".*?u32 epoch\s+big-endian, the epoch of the piece'),
    "the token changes exactly when a handle would change": has(
        SEM, r"The epoch changes exactly when a handle of the piece would change"),
    "the token links the variable to no zone position": has(
        SEM, r"The token links the variable to no zone position"),
    "Leave and Enter of a count_only zone give only count": has(
        SEM, r"\| `Leave` \| All \| The piece view, or only `count` when the zone is `count_only`"),
    "a hidden-zone move shows two unrelated handles": has(
        SEM, r"another viewer sees two unrelated handles"),
    "SPEC: count_only shows the count only": has(SPEC, r"\| `count_only` \| The count only\. \| The count only\. \|"),
    "SPEC: a viewer cannot follow a card through a shuffle": has(
        SPEC, r"A viewer cannot follow a card through a shuffle"),
}
for k, v in rules.items():
    print(f"  rule {'found  ' if v else 'MISSING'}: {k}")
if not all(rules.values()):
    print("a rule this probe depends on changed; the finding no longer applies as written")
    sys.exit(0)

KEY = bytes([0x42]) * 32
CAROL = 2


def mac(msg):
    return hmac.new(KEY, msg, hashlib.sha256).hexdigest()[:32]


def token(piece, slot, seat, epoch):
    m = (b"komaji-token-v1" + b"\x00" + slot.to_bytes(4, "big") + piece.to_bytes(4, "big")
         + bytes([0]) + seat.to_bytes(4, "big") + epoch.to_bytes(4, "big"))
    return "t:" + mac(m)


def handle(piece, seat, epoch):
    m = b"komaji-handle-v1" + piece.to_bytes(4, "big") + bytes([0]) + seat.to_bytes(4, "big") + epoch.to_bytes(4, "big")
    return "h:" + mac(m)


def run(zone_vis, marked):
    """Draw the top card three times into Bob's hand. Return Carol's view after each draw."""
    deck = [20, 21, 22, 23]            # bottom first; draw takes the top
    epoch = {p: 0 for p in deck}
    hand_of_bob = []
    views = []
    for _ in range(3):
        pid = deck.pop()
        # relocate: container differs, so epoch += 1 (SEMANTICS 5.4)
        old = epoch[pid]
        epoch[pid] += 1
        hand_of_bob.append(pid)
        # events for Carol (SEMANTICS 11.5): Leave and Enter, then the deck count and the hand count
        if zone_vis == "hidden":
            leave = ("Leave", handle(pid, CAROL, old), len(deck))
        else:                          # count_only: only the count
            leave = ("Leave", None, len(deck))
        enter = ("Enter", handle(pid, CAROL, epoch[pid]), len(hand_of_bob))
        var = token(marked, 0, CAROL, epoch[marked])
        views.append({"events": [leave, enter], "var": var})
    return views


def shape(views):
    """Carol's view with opaque strings replaced by their equality class, in order of first sight."""
    seen, out = {}, []
    for v in views:
        row = []
        for e in v["events"]:
            row.append((e[0], None if e[1] is None else seen.setdefault(e[1], len(seen)), e[2]))
        out.append(row)
    return out


defect = False
for vis in ("hidden", "count_only"):
    wa, wb = run(vis, marked=23), run(vis, marked=22)   # marked is the first card drawn, or the second
    same_events = shape(wa) == shape(wb)
    print(f"zone {vis}:")
    print(f"  Carol's event streams in the two worlds have the same shape: {same_events}")
    # the token before any draw has epoch 0; a change at draw k means the variable held the card drawn at k
    pre = token(23, 0, CAROL, 0), token(22, 0, CAROL, 0)
    ch_a = [k for k in range(3) if wa[k]["var"] != (pre[0] if k == 0 else wa[k - 1]["var"])]
    ch_b = [k for k in range(3) if wb[k]["var"] != (pre[1] if k == 0 else wb[k - 1]["var"])]
    print(f"  Carol sees the token change at draw {ch_a} (world A) and {ch_b} (world B)")
    if same_events and ch_a != ch_b:
        defect = True
        print("  the two worlds look alike in every event, and the token tells them apart")

if defect:
    print("DEFECT: the token of a public variable changes with the move of the card it holds, and links it to a move.")
    print("Intent (SEMANTICS 11.4, SPEC 14.3): the token links the variable to no zone position.")
    sys.exit(1)
print("no defect found")
sys.exit(0)
