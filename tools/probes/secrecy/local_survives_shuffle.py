"""Probe: a local that names a hidden card keeps a public value label across a shuffle.

In an effect body, CHECKER.md section 9.6 gives `let c = deck.top` the value label of
`deck.top`, which section 9.4 makes `Public` for a hidden stack, because every player
sees the top handle. No row of the 9.6 table changes `val` when the zone is shuffled.
SEMANTICS.md section 11.3 gives every piece a new handle after a shuffle, so after
`shuffle deck` no player knows where `c` is. An ask whose options compare with `c`
still passes the option rule and gets `public_options`, and its live options show
the asked player where `c` went.

    action peek():
      do:
        let c = deck.top
        reveal c to current
        shuffle deck
        let burn = ask current: pick 1 from deck where it != c

`current` saw the face of `c`. The one dimmed card of the ask shows its new position.

Exit 1 when the spec accepts a leak, 0 otherwise.
"""
import itertools
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
CHECKER = (ROOT / 'specs/komaji/CHECKER.md').read_text(encoding='utf-8')
SEMANTICS = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')
SPEC = (ROOT / 'specs/komaji/SPEC.md').read_text(encoding='utf-8')


def section(text, number):
    m = re.search(r'^(#+) ' + re.escape(number) + r'\.? .*$', text, re.M)
    if not m:
        print(f'probe broken: no section {number}')
        sys.exit(2)
    level = len(m.group(1))
    rest = text[m.end():]
    end = re.search(r'^#{1,%d} ' % level, rest, re.M)
    return rest[:end.start()] if end else rest


def rows(text):
    out = []
    for line in text.splitlines():
        if line.startswith('|') and not re.fullmatch(r'[|\-: ]+', line.strip()):
            out.append([c.strip() for c in line.strip().strip('|').split('|')])
    return out


def first_label(cell):
    m = re.match(r'`(Public|Secret|Owner\([^`]*\)|Group\([^`]*\))`', cell)
    return m.group(1) if m else cell


def place_label(table, vis):
    """face_label of a zone with visibility `vis`, from the zone table of CHECKER 9.4."""
    for r in table:
        if r[0].startswith('`%s`' % vis):
            return first_label(r[1])
    print(f'probe broken: no 9.4 zone row for {vis!r}')
    sys.exit(2)


def identity_label(table, needle, vis):
    """Label of an identity read of a piece in a `vis` zone. No row means the read adds nothing."""
    for r in table:
        if needle in r[0]:
            return place_label(table, vis) if 'place(' in r[1] else first_label(r[1])
    return 'Public'


def join(*labels):
    labels = [l for l in labels if l != 'Public']
    if not labels:
        return 'Public'
    return labels[0] if all(l == labels[0] for l in labels) else 'Secret'


t94 = rows(section(CHECKER, '9.4'))
top_row = next(r for r in t94 if r[0].startswith('`.top` of a stack'))
elems_row = next(r for r in t94 if r[0].startswith('The elements of a `public`'))
L_top_hidden = (first_label(elems_row[1]) if '`hidden`' in elems_row[0] else 'Secret') \
    if 'As the elements of its zone' in top_row[1] else first_label(top_row[1])

t96 = rows(section(CHECKER, '9.6'))
let_row = next(r for r in t96 if r[0].startswith('`let x = e`'))
let_takes_value_label = 'is the label of `e`' in let_row[1]
shuffle_rows = [r for r in t96 if 'shuffle' in r[0].lower() or 'shuffle' in r[1].lower()]

handle_new_on_shuffle = 'each time its zone is shuffled' in section(SEMANTICS, '11.3')
promise = 'A viewer cannot follow a card through a shuffle' in section(SPEC, '14.3')

print('CHECKER 9.4: deck.top of a hidden stack ->', L_top_hidden)
print('CHECKER 9.6: let takes the value label =', let_takes_value_label,
      '| rows that update a label on shuffle =', len(shuffle_rows))
print('SEMANTICS 11.3: new handles on shuffle =', handle_new_on_shuffle,
      '| SPEC 14.3 promise =', promise)

val_c = L_top_hidden if let_takes_value_label else 'Secret'
if shuffle_rows:
    val_c = 'Secret'          # a shuffle row exists: assume it forgets which handle c is
L_compare = identity_label(t94, '`a != b`', 'hidden')   # it != c, both in the hidden deck
print('CHECKER 9.4: it != c for pieces of a hidden zone ->', L_compare)
label = join(val_c, L_compare)   # elements of deck are Public
accepted = label == 'Public'
print(f'label of `deck where it != c` at the ask = {label}, E0802 = {not accepted}, '
      f'public_options = {accepted}')

# Worlds after the shuffle: c (id 0) at any of 4 positions. current's projection of
# the deck is 4 fresh handles, so every world looks the same to current.
views = {}
for order in itertools.permutations(range(4)):
    proj = ('fresh',) * 4 if handle_new_on_shuffle else order
    dimmed = tuple(i for i, piece in enumerate(order) if piece == 0)
    views.setdefault(proj, set()).add(dimmed)
split = any(len(v) > 1 for v in views.values())
print('distinct dimmed positions among worlds current cannot tell apart =',
      max(len(v) for v in views.values()))

if accepted and split:
    print('LEAK the options of `peek.burn` show current where the peeked card went')
    print('defect')
    sys.exit(1)
print('no defect')
sys.exit(0)
