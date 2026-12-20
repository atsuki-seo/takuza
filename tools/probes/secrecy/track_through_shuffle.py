#!/usr/bin/env python3
"""Probe: an option set that compares piece identity follows a card through a shuffle.

Witness game: cases/track_through_shuffle.kmj

    move c to deck
    shuffle deck
    let found = ask left_of(current): pick 1 from deck where it != c

The probe reads the label rules of CHECKER.md section 9 and labels every read
of the ask's option set. It then replays the effect with the handle formula of
SEMANTICS.md section 11.3 and looks at what the asked seat receives.

Exit 1: the checker rules give no E0802, and the options show the asked seat
where the buried card lies after the shuffle, against SPEC.md section 14.3.
Exit 0: the rules reject the option set, or the guarantee is gone.
"""
import hashlib
import hmac
import itertools
import os
import re
import struct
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
    out = []
    for line in text.splitlines():
        if line.startswith('|') and not re.match(r'\|\s*-', line):
            out.append([c.strip() for c in line.strip().strip('|').split(' | ')])
    return out


def handle(key, piece, seat, epoch):
    msg = b'komaji-handle-v1' + struct.pack('>IBII', piece, 0, seat, epoch)
    return 'h:' + hmac.new(key, msg, hashlib.sha256).digest()[:16].hex()


checker = read('specs/komaji/CHECKER.md')
spec = read('specs/komaji/SPEC.md')
sem = read('specs/komaji/SEMANTICS.md')

# 1. The handle formula in this probe is the one of SEMANTICS 11.3.
ex = re.search(r'piece (\d+), seat (\d+), epoch (\d+)\. The message is `[0-9a-f]+`, and the handle is `(h:[0-9a-f]+)`',
               section(sem, '11.3'))
if not ex or handle(b'\x42' * 32, int(ex.group(1)), int(ex.group(2)), int(ex.group(3))) != ex.group(4):
    sys.exit('probe cannot reproduce the handle example of SEMANTICS 11.3')

# 2. Labels of the reads in `deck where it != c`, with c bound over current.hand.
s94 = section(checker, '9.4')
s95 = section(checker, '9.5')
elements_label = None
identity_rule = None
for cells in rows(s94):
    if len(cells) < 2:
        continue
    readc, label = cells[0], cells[1]
    if readc.startswith('The elements of a') and '`hidden`' in readc and '`owner_only`' in readc:
        elements_label = label
    compares = re.search(r'`[^`]*(==|!=)[^`]*`', readc) or re.search(r'identity|same piece|compar', readc, re.I)
    if compares and '.owner' not in readc and not label.startswith('`Public`'):
        identity_rule = (readc, label)
binder_rule = 'A binder over a collection `S` has the value label of the elements of `S`' in s95
filter_rule = 'has the label `elems(S) ⊔ label(P)`' in s95
shuffle_rule = [l for n in ('9.4', '9.5', '9.6', '9.7') for l in section(checker, n).splitlines()
                if re.search(r'shuffl', l, re.I)]

print('CHECKER 9.4, elements of a hidden or owner_only zone:', elements_label)
print('CHECKER 9.5, binder takes elems(S):', binder_rule, '| filter is elems(S) ⊔ label(P):', filter_rule)
print('CHECKER 9.4, a rule for comparing two pieces:', identity_rule)
print('CHECKER 9.4 to 9.7, lines that name a shuffle:', len(shuffle_rule))

reads = {
    'elements of deck (hidden)': elements_label,
    'it, bound over deck': elements_label if binder_rule else None,
    'c, bound over current.hand (owner_only)': elements_label if binder_rule else None,
}
no_e0802 = (elements_label is not None and elements_label.startswith('`Public`') and binder_rule and filter_rule
            and identity_rule is None and not shuffle_rule)
for k, v in reads.items():
    print('  read: %-42s label %s' % (k, v))
print('option set label is Public, so no E0802 and "public_options" is set:', no_e0802)

# 3. Replay. Deck holds pieces 0 and 1 at epoch 2. Seat 0 buries piece 3 from its hand.
key = b'\x42' * 32
viewer = 1                                   # left_of(current), the asked seat
buried = 3
epoch = {0: 2, 1: 2, 3: 1}
epoch[buried] += 1                           # enters another container (SEMANTICS 5.4)
for p in (0, 1, 3):
    epoch[p] += 1                            # shuffle (SEMANTICS 11.3)
tracked = True
for order in itertools.permutations((0, 1, 3)):
    view = [handle(key, p, viewer, epoch[p]) for p in order]          # the deck as seat 1 sees it
    options = [handle(key, p, viewer, epoch[p]) for p in order if p != buried]
    dead = [i for i, h in enumerate(view) if h not in options]         # the one card that is not live
    print('  shuffle %s: seat 1 sees 3 new handles, options at positions %s, not live at %s, buried card at %d'
          % (order, [view.index(h) for h in options], dead, order.index(buried)))
    tracked = tracked and dead == [order.index(buried)]

guarantee = 'A viewer cannot follow a card through a shuffle' in section(spec, '14.3')
print('SPEC 14.3 says "A viewer cannot follow a card through a shuffle":', guarantee)
print('the asked seat finds the buried card after every shuffle:', tracked)
if no_e0802 and guarantee and tracked:
    print('DEFECT: the highlight follows a card through a shuffle and the checker accepts the game')
    sys.exit(1)
print('no defect')
