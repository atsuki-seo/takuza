#!/usr/bin/env python3
"""Probe: SPEC.md gives two lifetimes for a reveal when a `shown to` container is involved.

SPEC.md section 7 (`reveal X to P`) and section 14.1 each list the visibilities
between which a move keeps the reveal set. The probe takes both lists from the
text, and the list of `keeps_reveal` in SEMANTICS.md section 5.4, and projects
one move under each: a card revealed to seat 0 leaves a `shown to others(owner)`
hand of seat 0 for a `hidden` deck.

Exit 1: the lists differ, so the sections disagree on who sees the card.
Exit 0: the lists agree.
"""
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
        return f.read()


def section(text, number):
    m = re.search(r'^(#+) %s .*$' % re.escape(number), text, re.M)
    if not m:
        sys.exit('probe cannot find section %s' % number)
    level = len(m.group(1))
    end = re.search(r'^#{1,%d} ' % level, text[m.end():], re.M)
    return text[m.end():m.end() + end.start()] if end else text[m.end():]


def names(phrase):
    return sorted(n.lower().replace('_', '').replace(' ', '') for n in re.findall(r'`([^`]+)`', phrase))


spec = read('specs/komaji/SPEC.md')
sem = read('specs/komaji/SEMANTICS.md')
m7 = re.search(r'\| `reveal X to P` \|.*?one of the two containers is neither ([^(.]*?)\s*\(', section(spec, '7.'))
m14 = re.search(r'clears the set too, unless both containers are ([^.]*)\.', section(spec, '14.1'))
m54 = re.search(r'`keeps_reveal\(z\)` holds when the visibility of `z` is ([^.]*)\.', section(sem, '5.4'))
if not (m7 and m14 and m54):
    sys.exit('probe cannot find the three rules')
keep = {'SPEC 7': names(m7.group(1)), 'SPEC 14.1': names(m14.group(1)), 'SEMANTICS 5.4': names(m54.group(1))}
for src, lst in keep.items():
    print('%-14s a move keeps the reveal set between containers that are: %s' % (src, ', '.join(lst)))


def seers_after(keeping):
    """Seats 0, 1, 2. The card is in the hand of seat 0, shown to others(owner) = {1, 2}, and revealed to seat 0."""
    reveal, old, new = {0}, 'shownto', 'hidden'
    if old in keeping and new in keeping:
        return sorted(reveal | {1, 2})          # SPEC 14.1: the set stays and gains the seat set of the old container
    return []                                   # the set is cleared, and a hidden zone shows no face


out = {src: seers_after(lst) for src, lst in keep.items()}
for src, seats in out.items():
    print('  %-14s after `move c to deck`, the seats that see the face of c: %s' % (src, seats))
if len({tuple(v) for v in out.values()}) > 1:
    print('DEFECT: the sections disagree on who sees the card after the move')
    sys.exit(1)
print('no defect')
