"""Probe: SPEC.md gives two rules for when a move ends a reveal.

The `reveal` row of the effects table in SPEC.md section 7 ends a reveal when "one of
the two containers is neither hidden nor owner_only". SPEC.md section 14.1 and
SEMANTICS.md section 5.4 keep the reveal set when both containers are hidden,
owner_only, or shown to. The rules differ for every move that touches a `shown to`
container. Take a card on top of a hidden deck revealed to seat 1, then drawn into
seat 1's hand `shown to others(owner)`, as in `hanabi.kmj`. By section 7, the reveal
ends, and seat 1 sees the card as a new handle. By section 14.1, seat 1 keeps seeing
the card by its id. Two engines that follow different sections send seat 1 different
projections.

Exit 1 when the three texts disagree on any pair of visibilities, 0 otherwise.
"""
import itertools
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
SPEC = (ROOT / 'specs/komaji/SPEC.md').read_text(encoding='utf-8')
SEMANTICS = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')

VIS = ['public', 'hidden', 'owner_only', 'count_only', 'shown to']


def section(text, number):
    m = re.search(r'^(#+) ' + re.escape(number) + r'\.? .*$', text, re.M)
    if not m:
        print(f'probe broken: no section {number}')
        sys.exit(2)
    level = len(m.group(1))
    rest = text[m.end():]
    end = re.search(r'^#{1,%d} ' % level, rest, re.M)
    return rest[:end.start()] if end else rest


def names(fragment):
    found = set(re.findall(r'`(public|hidden|owner_only|count_only|shown to|Hidden|OwnerOnly|ShownTo)`',
                           fragment))
    canon = {'Hidden': 'hidden', 'OwnerOnly': 'owner_only', 'ShownTo': 'shown to'}
    return {canon.get(n, n) for n in found}


row7 = next(l for l in section(SPEC, '7').splitlines() if l.startswith('| `reveal X to P`'))
m7 = re.search(r'one of the two containers is neither (.*?)\(', row7)
keep7 = names(m7.group(1)) if m7 else set()

s141 = section(SPEC, '14.1')
m14 = re.search(r'unless both containers are (.*?)\. ', s141)
keep14 = names(m14.group(1)) if m14 else set()

s54 = section(SEMANTICS, '5.4')
msem = re.search(r'`keeps_reveal\(z\)` holds when the visibility of `z` is (.*?)\. ', s54)
keepsem = names(msem.group(1)) if msem else set()

print('SPEC 7 keeps the reveal between:', sorted(keep7))
print('SPEC 14.1 keeps the reveal between:', sorted(keep14))
print('SEMANTICS 5.4 keeps the reveal between:', sorted(keepsem))

diff = []
for a, b in itertools.product(VIS, VIS):
    verdicts = tuple(a in k and b in k for k in (keep7, keep14, keepsem))
    if len(set(verdicts)) > 1:
        diff.append((a, b, verdicts))
for a, b, v in diff:
    print(f'move {a} -> {b}: kept by SPEC 7 = {v[0]}, by SPEC 14.1 = {v[1]}, by SEMANTICS 5.4 = {v[2]}')

if diff:
    print('defect')
    sys.exit(1)
print('no defect')
sys.exit(0)
