#!/usr/bin/env python3
"""Probe: a public piece variable lets an option set follow a card through a shuffle (SPEC 14.3, 14.6, 15.2; CHECKER 9.4; SEMANTICS 11.3, 11.4).

Scenario. `var marked: Card, public` holds a card of the hidden zone `deck`. The
deck is shuffled. An action has the domain `c in deck where c == marked`.

The probe builds the checker label of that domain from CHECKER 9.4, builds what
a viewer receives from SEMANTICS 11.3 and 11.4, and compares the two.

Exit 1 when the domain passes the option rule while the legal set separates two
states that the viewer's projection cannot tell apart.
"""
import hashlib
import hmac
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = (ROOT / "specs/komaji/SPEC.md").read_text()
CHECKER = (ROOT / "specs/komaji/CHECKER.md").read_text()
SEM = (ROOT / "specs/komaji/SEMANTICS.md").read_text()


def has(text, pattern):
    return re.search(pattern, text, re.S) is not None


rules = {
    "elements of a hidden zone are Public": has(
        CHECKER, r"The elements of a `public`, `hidden`, `owner_only`, or `shown to` zone or cell: which pieces, in which order, as handles \| `Public`"),
    "a public variable is Public": has(CHECKER, r"\| A `public` variable \| `Public` \|"),
    "label of an expression is the join of its reads": has(
        CHECKER, r"The label of an expression is the join of the labels of its reads"),
    "a variable holding a hidden piece projects as a token": has(
        SPEC, r"Otherwise the value is an opaque token made for this value and this viewer, which never equals a zone handle"),
    "SPEC promises no following through a shuffle": has(
        SPEC, r"So a public variable that points at a card cannot be used to follow the card through a shuffle"),
    "view == is true only for the same visible piece, handle or token": has(
        SPEC, r"`==` on two pieces is true only when both are the same visible piece, or the same handle, or the same token"),
    "the option rule demands that decisive values are visible": has(
        SPEC, r"Every value that decides a player's options must be visible to that player"),
    "token prefix t: and handle prefix h:": has(SEM, r'handle = "h:"') and has(SEM, r'token   = "t:"'),
    "token links the variable to no zone position": has(
        SEM, r"The token links the variable to no zone position, because a token never equals a handle"),
}
for k, v in rules.items():
    print(f"  rule {'found  ' if v else 'MISSING'}: {k}")
if not all(rules.values()):
    print("a rule this probe depends on changed; the finding no longer applies as written")
    sys.exit(0)

KEY = bytes([0x42]) * 32


def mac(msg):
    return hmac.new(KEY, msg, hashlib.sha256).hexdigest()[:32]


def handle(piece, seat, epoch):
    m = b"komaji-handle-v1" + piece.to_bytes(4, "big") + bytes([0]) + seat.to_bytes(4, "big") + epoch.to_bytes(4, "big")
    return "h:" + mac(m)


def token(piece, slot, seat, epoch):
    m = (b"komaji-token-v1" + b"\x00" + slot.to_bytes(4, "big") + piece.to_bytes(4, "big")
         + bytes([0]) + seat.to_bytes(4, "big") + epoch.to_bytes(4, "big"))
    return "t:" + mac(m)


# Reproduce the vectors of SEMANTICS 11.3 and 11.4 to show the model is the spec's.
assert handle(57, 1, 3) in SEM, "handle vector of SEMANTICS 11.3 not reproduced"
assert token(57, 2, 1, 3) in SEM, "token vector of SEMANTICS 11.4 not reproduced"

BOB = 1
EPOCH_AFTER_SHUFFLE = 1
deck_order = [10, 11, 12, 13]  # piece ids bottom first, after the shuffle


def world(marked_piece):
    """The state after the shuffle, and what Bob receives."""
    handles = [handle(p, BOB, EPOCH_AFTER_SHUFFLE) for p in deck_order]
    tok = token(marked_piece, 0, BOB, EPOCH_AFTER_SHUFFLE)
    bob_equal = [i for i, h in enumerate(handles) if h == tok]       # SPEC 15.2 rule
    rules_equal = [i for i, p in enumerate(deck_order) if p == marked_piece]  # rule engine `==`
    return {"bob_equal": bob_equal, "legal": rules_equal, "shape": (len(handles), tok[:2], {h[:2] for h in handles})}


# CHECKER label of the domain `c in deck where c == marked`: the join of the elements of
# deck, the variable, and the comparison of two pieces, read from the table of CHECKER 9.4.
sec94 = CHECKER.split("### 9.4 Read labels")[1].split("### 9.5")[0]
table94 = [[c.strip() for c in line.strip().strip("|").split("|")] for line in sec94.splitlines()
           if line.startswith("|") and not set(line) <= set("|-: ")]
def first_label(cell):
    m = re.match(r"`(Public|Secret|Owner\([^`]*\)|Group\([^`]*\))`", cell)
    return m.group(1) if m else cell
def compare_label():
    for r in table94:
        if "`a == b`" in r[0]:
            if "place(" not in r[1]:
                return first_label(r[1])
            return next(first_label(z[1]) for z in table94 if z[0].startswith("`hidden`"))
    return "Public"   # no rule for comparing pieces: the comparison reads nothing
labels = [l for l in ("Public", "Public", compare_label()) if l != "Public"]
domain_label = "Public" if not labels else "Secret"
print(f"label of `c == marked` for pieces of the hidden deck: {compare_label()}")
e0802 = domain_label != "Public"

w1, w2 = world(11), world(12)
print(f"E0802 on the domain: {e0802}")
for name, w in (("marked = piece 11", w1), ("marked = piece 12", w2)):
    print(f"  {name}: Bob's `c == marked` true for {w['bob_equal']}, legal deck positions {w['legal']}")
same_view = w1["bob_equal"] == w2["bob_equal"] and w1["shape"] == w2["shape"]
legal_differs = w1["legal"] != w2["legal"]
print(f"Bob's view of the two states is the same (shape, equality relation): {same_view}")
print(f"the legal move set separates them: {legal_differs}")
if not e0802 and same_view and legal_differs:
    print("DEFECT: the highlight shows where `marked` sits in the shuffled deck.")
    print("Intent (SPEC 14.3, 14.6): E0802, or no way to follow the card through a shuffle.")
    sys.exit(1)
print("no defect found")
sys.exit(0)
