"""Probe: the steps of a trial that faults in the middle of a statement are not fixed.

Intent: SPEC.md section 1, "Determinism and replay", and SEMANTICS.md section
8.2: "every engine finds the same legal set and charges the same steps".

A fault in the trial of `after` removes the candidate, and "the steps that the
check charged before the fault stay charged" (section 8.2). So the moment at
which a statement adds its element charge is visible. The probe reads section
5.3: `Draw` charges one step after each piece in its pseudo-code, section 4.2
charges a collection before it is built, and `Put` only names an amount. It
then runs stage `Choose` for

    action stock(k in 1..20):          # shelf: slots 3, empty
      after shelf.count > 0
      do:
        put 9000 token to shelf        # SlotsFull at the 4th piece, in every trial

on two engines, one that charges the 9000 before it creates pieces and one
that charges each piece as `Draw` does. Exit 1 when the text fixes neither and
the engines end the resolution differently.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
SEM = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')
SPEC = (ROOT / 'specs/komaji/SPEC.md').read_text(encoding='utf-8')
LIMIT = int(re.search(r'\| Steps per resolution \| ([0-9,]+) \|', SPEC).group(1).replace(',', ''))

put = re.search(r'\*\*`Put`\.\*\* (.*?)\n\n', SEM, re.S).group(1)
put_charge = re.search(r'Element charge: ([^.]*)\.', put).group(1)
TIMING = r'\b(before|after|as each|each time|when it|at once|up front|one at a time)\b'
put_timed = bool(re.search(TIMING, put_charge))
draw_per_piece = bool(re.search(r'relocate\(s, cx, stack_top\(z\), d\)\?;\s*cx\.charge\(1\)\?;', SEM))
up_front_rule = bool(re.search(r'adds an element charge before it builds the collection', SEM))
kept = bool(re.search(r'The steps that the check charged before the fault stay charged', SEM))
print(f'Put element charge: "{put_charge}" (names a moment: {put_timed})')
print(f'Draw charges after each piece: {draw_per_piece}; section 4.2 charges before building: {up_front_rule}; '
      f'steps before a candidate fault stay charged: {kept}')

SLOTS, N, CANDIDATES = 3, 9000, 20


def choose(up_front):
    steps = 0
    steps += 1 + 2                                  # the Range source and its bounds
    for _ in range(CANDIDATES):
        steps += 1                                  # the produced integer
        steps += 1 + 1 + 1                          # trial: Put, IntLit n, ZoneRef to
        if up_front:
            steps += N                              # then SlotsFull at piece SLOTS + 1
        else:
            steps += SLOTS                          # one per created piece, as Draw charges
        if steps > LIMIT:
            return steps, 'StepLimit: rule fault, the match stops'
    return steps, 'NoLegalMove: the turn ends, the match goes on'


a, b = choose(True), choose(False)
print(f'engine that charges the pieces first: {a[0]} steps -> {a[1]}')
print(f'engine that charges each piece:       {b[0]} steps -> {b[1]}')
if not put_timed and draw_per_piece and up_front_rule and kept and a[1] != b[1]:
    print('DEFECT: the text allows both engines, and they end the same resolution differently')
    sys.exit(1)
print('ok: the text names the moment of the charge, or the engines agree')
