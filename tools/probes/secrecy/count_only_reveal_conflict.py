#!/usr/bin/env python3
"""Probe: SPEC 14.1 and SEMANTICS 11.2 disagree on who sees a revealed piece in a count_only zone.

SPEC 14.1 ends its reveal paragraph with: only the players in the set see the
piece. SEMANTICS 11.2 `sees` returns false for a count_only zone before it
looks at the reveal set, and 11.2 says reveals are included.

The probe extracts both statements, evaluates a reveal of one piece to Alice in a
count_only zone under each, and compares what Alice sees.

Exit 1 when the two documents give different answers. SPEC.md decides conflicts,
so the engine that follows SEMANTICS sends less than SPEC allows, and a checker or
client that follows SPEC expects a face that never arrives.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = (ROOT / "specs/komaji/SPEC.md").read_text()
SEM = (ROOT / "specs/komaji/SEMANTICS.md").read_text()

spec_sentence = re.search(
    r"A reveal does not show a piece in a `count_only` zone\. Every viewer learns that a reveal happened, and (.+?)\.", SPEC)
sem_code = re.search(r"if vis == CountOnly \{ return false \}\s*\n\s*if piece\.reveal\.contains\(&v\) \{ return true \}", SEM)
sem_text = re.search(r"A `count_only` zone shows only its count, reveals included", SEM)
print(f"SPEC 14.1 second clause: {spec_sentence.group(1) if spec_sentence else None!r}")
print(f"SEMANTICS 11.2 returns false for count_only before the reveal test: {bool(sem_code)}")
print(f"SEMANTICS 11.2 text 'reveals included': {bool(sem_text)}")
if not (spec_sentence and sem_code and sem_text):
    print("a sentence this probe depends on changed; the finding no longer applies as written")
    sys.exit(0)

spec_alice_sees = "only the players in the set see the piece" in spec_sentence.group(0)
sem_alice_sees = False   # `sees` returns false for CountOnly whatever the reveal set holds
print(f"Alice, in the reveal set, sees the piece: SPEC {spec_alice_sees}, SEMANTICS {sem_alice_sees}")
if spec_alice_sees != sem_alice_sees:
    print("DEFECT: the two documents give different projections for one piece.")
    print("Intent: one projection. The CHECKER 9.4 label (Secret, reveals absent) matches SEMANTICS only.")
    sys.exit(1)
print("no defect found")
sys.exit(0)
