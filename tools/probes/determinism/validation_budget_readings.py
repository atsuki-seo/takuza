"""Probe: SEMANTICS.md gives two readings of whether move validation is part of the resolution.

Intent: SPEC.md section 1, "Determinism and replay": every engine reaches the
same state from the same history. SPEC.md section 13.2: a player cannot stop a
match by sending a move whose check would fault.

The probe collects the sentences of SEMANTICS.md that place validation inside
the resolution and the ones that place it outside, and looks for a definition
of `resolution_spent`, which `candidate` uses to tell the two apart. It then
runs three engines, each faithful to one reading, on two moves and compares
the results. Exit 1 when both readings are in the text and the engines differ.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
SEM = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')
SPEC = (ROOT / 'specs/komaji/SPEC.md').read_text(encoding='utf-8')
LIMIT = int(re.search(r'\| Steps per resolution \| ([0-9,]+) \|', SPEC).group(1).replace(',', ''))

INSIDE = [
    r'It runs inside `apply` and charges its steps to the resolution\.',
    r'The step counter covers validation, the effects, the triggers, and the flow',
    r'`apply` validates the move and charges the validation as usual\.',
]
OUTSIDE = [
    r'// Validation runs outside the resolution, so every candidate fault, StepLimit included, makes the move illegal\.',
    r'Validation and move tree pages run outside every resolution',
]
inside = [p for p in INSIDE if re.search(p, SEM)]
outside = [p for p in OUTSIDE if re.search(p, SEM)]
spent_uses = len(re.findall(r'resolution_spent', SEM))
print(f'sentences that put validation inside the resolution: {len(inside)}')
for p in inside:
    print('   ', p.replace('\\', ''))
print(f'sentences that put validation outside the resolution: {len(outside)}')
for p in outside:
    print('   ', p.replace('\\', ''))
print(f'occurrences of resolution_spent in SEMANTICS.md: {spent_uses} (1 means it is used and never defined)')


def engine(reading, check, body):
    """apply() for an act move whose validation costs `check` steps and whose effects cost `body` steps."""
    steps = 0
    candidate_limit = steps + LIMIT                      # candidate(): a budget of its own
    steps += check
    if steps > candidate_limit:
        if reading == 'inside':                          # resolution_spent() is true: the counter passed max_steps
            return 'match faulted (StepLimit)'
        return 'move rejected (Illegal), match goes on'
    if reading == 'outside':                             # the resolution starts after validation
        steps = 0
    steps += body
    return 'match faulted (StepLimit)' if steps > LIMIT else 'move accepted'


cases = [('a check of max_steps + 1 steps', LIMIT + 1, 0),
         ('a check of 60% and effects of 60% of max_steps', LIMIT * 6 // 10, LIMIT * 6 // 10)]
differ = False
for name, check, body in cases:
    a = engine('inside', check, body)
    b = engine('outside', check, body)
    print(f'{name}: engine "inside" -> {a}; engine "outside" -> {b}')
    differ |= a != b
if inside and outside and differ:
    print('DEFECT: two engines that each follow a sentence of SEMANTICS.md end the same match differently')
    sys.exit(1)
print('ok: one reading only')
