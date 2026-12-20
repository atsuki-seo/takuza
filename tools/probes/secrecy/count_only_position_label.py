#!/usr/bin/env python3
"""Probe: `.position`, `.location` and `is` of a count_only piece are labelled Public (SPEC 4.3, 14.1, 14.6; CHECKER 9.4).

Scenario. `zone board: grid 3 by 3 of Ship, count_only` and `var last_hit: Ship, public`.
An action has the domain `c in board where last_hit.position == c`. The viewer
holds a token for `last_hit` and sees the count of `board` only.

The probe reads the label table of CHECKER 9.4 and compares the labels of a
public field, `.position`, `.location`, and `is` for a piece whose origin holds a
count_only zone.

Exit 1 when a read that shows more than the count of a count_only zone is Public.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = (ROOT / "specs/komaji/SPEC.md").read_text()
CHECKER = (ROOT / "specs/komaji/CHECKER.md").read_text()
SEM = (ROOT / "specs/komaji/SEMANTICS.md").read_text()


def has(text, pattern):
    return re.search(pattern, text, re.S) is not None


# Parse the read-label table of CHECKER 9.4 into (read text, label text).
sec = CHECKER.split("### 9.4 Read labels")[1].split("### 9.5")[0]
table = {}
for line in sec.splitlines():
    m = re.match(r"\| (.+?) \| (.+?) \|$", line)
    if m and not set(m.group(1)) <= set("- "):
        table[m.group(1)] = m.group(2)


def label_for(read_pattern):
    for k, v in table.items():
        if re.search(read_pattern, k):
            return v
    return None


public_field = label_for(r"^A public field or public variable field of `x`")
loc = label_for(r"`x\.location`")
print(f"label of a public field of x:           {public_field}")
print(f"label of `x is C`, `x.location`, `x.position`: {loc}")

facts = {
    "a count_only zone shows only the count (SPEC 14.1)": has(SPEC, r"\| `count_only` \| The count only\. \| The count only\. \|"),
    "a count_only zone shows no fields (SPEC 4.3)": has(SPEC, r"A `count_only` zone shows no fields"),
    "a token carries no component and no field (SEMANTICS 11.4)": has(SEM, r"A token carries no component and no field"),
    "a piece in a count_only zone projects as a token (SPEC 14.3)": has(SPEC, r"A piece in a `count_only` zone and a removed piece project as such a token too"),
    "a variable has origin Unknown, which holds every zone for the component (CHECKER 9.3)": has(
        CHECKER, r"`Unknown` stands for every zone that can hold one of the piece's components"),
}
for k, v in facts.items():
    print(f"  fact {'found  ' if v else 'MISSING'}: {k}")
if not (all(facts.values()) and public_field and loc):
    print("a rule this probe depends on changed; the finding no longer applies as written")
    sys.exit(0)

field_is_secret_for_count_only = "Secret" in public_field and "count_only" in public_field
position_is_plain_public = loc.strip() == "`Public`"
print(f"public field is Secret for a count_only origin: {field_is_secret_for_count_only}")
print(f"`.position`/`.location`/`is` carry the same exception: {not position_is_plain_public}")

# Evaluate the domain `c in board where last_hit.position == c` with the table.
# Origin of `last_hit` is Unknown, which holds `board` (count_only) when Ship can be in it.
board_is_count_only = True
read_label = "Public" if position_is_plain_public else "Secret"
e0802 = read_label != "Public"
print(f"E0802 on `last_hit.position == c`: {e0802}")
if field_is_secret_for_count_only and position_is_plain_public and board_is_count_only and not e0802:
    print("DEFECT: the highlight of the cells shows the cell of a piece in a count_only grid.")
    print("Intent (SPEC 14.1, 14.6): a read of a count_only piece other than the count is E0802.")
    sys.exit(1)
print("no defect found")
sys.exit(0)
