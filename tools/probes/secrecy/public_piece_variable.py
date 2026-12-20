"""Probe: a public variable that holds a piece leaks that piece through the option set.

CHECKER.md section 9.4 labels a read of a `public` variable `Public`, and the members
`.location`, `.position`, and `is` of any piece `Public`. SEMANTICS.md section 11.4
projects a piece held in a variable as a token when the viewer cannot see the piece,
and a token carries no component, no field, and no link to a zone position. After a
shuffle the token and the zone handles are new. So the viewer cannot tell which piece
the variable holds, but an action whose domain compares with the variable is accepted
by the option rule, and its legal moves tell the viewer which piece it is.

Scenario A follows a marked card through a shuffle:

    var marked: Card? = none
    action mark():
      do:
        set marked = deck.top
        shuffle deck
    action cut(x in deck where it == marked):
      do:
        move x to discard

Scenario B finds the hand that holds a secretly chosen card:

    var target: Card? = none
    setup:
      let c = random 1 from deck
      set target = c
      for each p in players:
        draw 2 from deck to p.hand
    action accuse(p in others(current) where target?.location == p.hand):
      ...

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


def read_label(table, needle, piece_value=True):
    for r in table:
        if needle in r[0]:
            if piece_value and ('piece' in r[1] or 'token' in r[1]):
                return 'Secret'   # a rule that treats piece values apart
            return first_label(r[1])
    print(f'probe broken: no 9.4 row with {needle!r}')
    sys.exit(2)


def join(*labels):
    labels = [l for l in labels if l != 'Public']
    if not labels:
        return 'Public'
    return labels[0] if all(l == labels[0] for l in labels) else 'Secret'


t94 = rows(section(CHECKER, '9.4'))
L_public_var = read_label(t94, 'A `public` variable')
L_location = identity_label(t94, '`x.location`', 'hidden')
L_compare = identity_label(t94, '`a == b`', 'hidden')
elems_row = next(r for r in t94 if r[0].startswith('The elements of a `public`'))
L_hidden_elems = first_label(elems_row[1]) if '`hidden`' in elems_row[0] else 'Secret'
L_owner_elems = first_label(elems_row[1]) if '`owner_only`' in elems_row[0] else 'Secret'
member_join = 'A field or member read on `x` joins the value label of `x`' in section(CHECKER, '9.5')

s114 = section(SEMANTICS, '11.4')
token_opaque = 'A token carries no component and no field' in s114
token_no_zone = 'links the variable to no zone position' in s114
token_new_after_shuffle = 'after a shuffle its token is new' in s114
handle_new_on_shuffle = 'each time its zone is shuffled' in section(SEMANTICS, '11.3')
guarantee = 'cannot be used to follow the card through a shuffle' in section(SPEC, '14.3')

print('CHECKER 9.4: public variable ->', L_public_var, '| x.location ->', L_location,
      '| it == marked in a hidden zone ->', L_compare, '| elements of hidden zone ->', L_hidden_elems, '| of owner_only zone ->', L_owner_elems)
print('SEMANTICS 11.4: token opaque =', token_opaque, '| no zone link =', token_no_zone,
      '| new token after shuffle =', token_new_after_shuffle,
      '| SEMANTICS 11.3 new handles on shuffle =', handle_new_on_shuffle)
print('SPEC 14.3 promises a variable cannot follow a card through a shuffle =', guarantee)

leaks = []

# Scenario A. Viewer B, after `mark` ran: deck of 4 cards, marked = the old top (id 0).
label_A = join(L_hidden_elems, L_public_var, L_compare)   # where it == marked
accepted_A = label_A == 'Public'


def projection_A(order):
    # What B receives for the deck and for `marked`. Handles and the token are new
    # after the shuffle, so B sees fresh opaque symbols in each position.
    if handle_new_on_shuffle and token_new_after_shuffle:
        return (('fresh-handle',) * len(order), 'fresh-token')
    return (tuple(order), 0)


worlds = list(itertools.permutations(range(4)))
views = {}
for w in worlds:
    legal = tuple(i for i, piece in enumerate(w) if piece == 0)   # cut(x) legal at these positions
    views.setdefault(projection_A(w), set()).add(legal)
split_A = any(len(v) > 1 for v in views.values())
print(f'A: label of `deck where it == marked` = {label_A}, E0802 = {not accepted_A}; '
      f'worlds B cannot tell apart give {max(len(v) for v in views.values())} different live cards')
if accepted_A and split_A:
    leaks.append('A: the highlight of `cut` shows B where the marked card went in the shuffle')

# Scenario B. Viewer B among A, B, C. target is in A's hand or in C's hand.
label_B = join('Public', L_public_var, L_location if member_join else 'Public', L_owner_elems)
accepted_B = label_B == 'Public'


def projection_B(holder):
    # B sees A's and C's hands as handles of equal count, and target as a token.
    if token_opaque and token_no_zone:
        return ('A:2 handles', 'C:2 handles', 'token')
    return ('A:2 handles', 'C:2 handles', 'target in ' + holder)


views = {}
for holder in ('A', 'C'):
    legal = tuple(p for p in ('A', 'C') if p == holder)            # accuse(p) legal
    views.setdefault(projection_B(holder), set()).add(legal)
split_B = any(len(v) > 1 for v in views.values())
print(f'B: label of `target?.location == p.hand` = {label_B}, E0802 = {not accepted_B}; '
      f'B\'s projection is the same in both worlds = {len(views) == 1}')
if accepted_B and split_B:
    leaks.append('B: the highlight of `accuse` shows B which hand holds target')

for l in leaks:
    print('LEAK', l)
print('defect' if leaks else 'no defect')
sys.exit(1 if leaks else 0)
