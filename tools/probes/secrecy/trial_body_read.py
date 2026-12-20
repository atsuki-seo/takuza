#!/usr/bin/env python3
"""Probe: the body of a trial reads a face that the trial itself made public.

Witness game: cases/trial_body_read.kmj

    action flip():
      after lucky
      do:
        draw 1 from deck to discard          # deck is hidden, discard is public
        if discard.top?.color == red:
          set lucky = true

The probe reads CHECKER.md sections 9.3, 9.4 and 9.7 and SPEC.md section 9.4,
and labels every trial read of `flip`. It then runs the trial of SPEC.md
section 9.4 on two states that differ only in the hidden top card.

Exit 1: every trial read is Public, so the checker gives no E0802, and whether
`flip` is legal shows the color of the top card of the hidden deck.
Exit 0: some trial read is not Public for `current`.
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


def rows(text):
    return [[c.strip() for c in l.strip().strip('|').split(' | ')]
            for l in text.splitlines() if l.startswith('|') and not re.match(r'\|\s*-', l)]


def cell(table, start):
    for cells in table:
        if len(cells) >= 2 and cells[0].startswith(start):
            return cells[1]
    sys.exit('probe cannot find the row "%s"' % start)


checker = read('specs/komaji/CHECKER.md')
spec = read('specs/komaji/SPEC.md')
s93, s94, s97 = (section(checker, n) for n in ('9.3', '9.4', '9.7'))
t93, t94 = rows(s93), rows(s94)

public_var = cell(t94, 'A `public` variable')
elements = cell(t94, 'The elements of a `public`, `hidden`')
top = cell(t94, '`.top` of a stack')
face_public = cell(t94, '`public`')
face_hidden = cell(t94, '`hidden`, `count_only`')
origin_top = cell(t93, '`Elements(Z)`, `Z.pieces`, `Z.top`')
body_is_trial_read = re.search(r'The trial reads of an action with `after` are every read of `after`, of the body', s97) is not None
plain_labels = re.search(r'these reads take the labels of \[section 9\.4\]', s97) is not None
scope = re.search(r'(In [^.]*?), the origin of a piece in a zone `Z` also holds every origin zone', s97)
scope = scope.group(1) if scope else None
spec_scope = re.search(r'- (In [^,]*), a piece that the trial can move counts as hidden as it was', section(spec, '9.4'))
spec_scope = spec_scope.group(1) if spec_scope else None

print('CHECKER 9.7, the body is a trial read:', body_is_trial_read, '| labels come from 9.4 alone:', plain_labels)
print('CHECKER 9.3, origin of Z.top:', origin_top)
print('CHECKER 9.4, face label of a public zone:', face_public, '| of a hidden zone:', face_hidden)
print('CHECKER 9.7, where the origin of a moved piece keeps its old zone: %r' % scope)
print('SPEC 9.4, where a moved piece counts as hidden: %r' % spec_scope)

# The wider origin covers the read `discard.top?.color` in the body only when its rule is not tied to `after` / `P`.
after_only = scope == 'In `after`' and spec_scope == 'In `P`'
color_origin = ['discard'] if (scope is None or after_only) else ['discard', 'deck']
color_label = face_public if color_origin == ['discard'] else face_hidden
labels = [
    ('after: lucky (public variable)', public_var),
    ('body: draw 1 from deck, the elements of deck', elements),
    ('body: discard.top, ' + top.lower(), elements),
    ('body: .color of discard.top, origin {%s}' % ', '.join(color_origin), color_label),
]
for name, label in labels:
    print('  trial read: %-52s label %s' % (name, label))
no_e0802 = body_is_trial_read and plain_labels and all(l.startswith('`Public`') for _, l in labels)
print('every trial read is Public, so no E0802:', no_e0802)


def legal_flip(deck):
    state = {'deck': list(deck), 'discard': [], 'lucky': False}       # the copy of SPEC 9.4
    if state['deck']:
        state['discard'].append(state['deck'].pop())                   # draw 1 from deck to discard
    if state['discard'] and state['discard'][-1] == 'red':
        state['lucky'] = True
    return state['lucky']                                              # after lucky


worlds = {'top of deck is red': ['blue', 'red', 'blue', 'red'], 'top of deck is blue': ['blue', 'red', 'red', 'blue']}
result = {name: legal_flip(deck) for name, deck in worlds.items()}
for name, legal in result.items():
    print('  %-20s seat 0 sees deck as 4 handles, discard empty, lucky false. flip is live: %s' % (name, legal))
leak = len(set(result.values())) > 1
print('two states with one projection give two move trees:', leak)
if no_e0802 and leak:
    print('DEFECT: the highlight of `flip` shows the color of the top card of the hidden deck')
    sys.exit(1)
print('no defect')
