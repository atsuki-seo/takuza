"""Probe: `reveal X to players` marks a face as known after X moved into a count_only zone.

CHECKER.md section 9.6 sets `know(b) = Public` after `reveal X to players` "where the
origin of X holds no count_only zone". The origin of a parameter or a `let` binder is
fixed where it is bound (section 9.3), so a `move` of the binder in between does not
change it. SPEC.md section 14.1 and SEMANTICS.md section 11.2 show no piece in a
count_only zone, reveals included. So the reveal shows the face to nobody, while the
checker treats the face as public for the rest of the body.

    zone market: set of Gem, public
    zone vault: set of Gem, count_only
    per player:
      zone hand: set of Gem, owner_only
    action stash(c in current.hand):
      do:
        move c to vault
        reveal c to players
        let g = ask left_of(current): pick 1 from market where .color == c.color

The live gems of `stash.g` show the left player the color of the stashed gem.

Exit 1 when the spec accepts a leak, 0 otherwise.
"""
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


s93 = section(CHECKER, '9.3')
t93 = rows(s93)
param_row = next(r for r in t93 if 'a parameter' in r[0])
param_origin_static = r'The origin of `S`' in param_row[1]
# A rule that adds the destinations of a binder's moves to its origin, as 6.1 does
# for raise sets, would put `vault` into the origin of `c`.
origin_follows_moves = bool(re.search(r'destinations of every `move`', s93))

t96 = rows(section(CHECKER, '9.6'))
reveal_row = next(r for r in t96 if r[0].startswith('`reveal X to players`'))
guard_on_origin = 'origin of `X` holds no `count_only` zone' in reveal_row[0]
guard_on_place = bool(re.search(r'(current|now|at the reveal)', reveal_row[0] + reveal_row[1]))

sees = section(SEMANTICS, '11.2')
count_only_first = sees.find('if vis == CountOnly { return false }') != -1 and \
    sees.find('if vis == CountOnly { return false }') < sees.find('piece.reveal.contains')
spec_no_reveal = 'A reveal does not show a piece in a `count_only` zone' in section(SPEC, '14.1')

print('CHECKER 9.3: parameter origin is its domain =', param_origin_static,
      '| origin follows later moves =', origin_follows_moves)
print('CHECKER 9.6: reveal guard on origin =', guard_on_origin,
      '| guard on the place at the reveal =', guard_on_place)
print('SEMANTICS 11.2: count_only hides before reveal =', count_only_first,
      '| SPEC 14.1: reveal shows nothing in count_only =', spec_no_reveal)

# Checker side: origin of c and know(c) after the reveal.
origin_c = {'hand'} | ({'vault'} if origin_follows_moves else set())
zone_vis = {'hand': 'owner_only', 'vault': 'count_only', 'market': 'public'}
if guard_on_origin and not guard_on_place and param_origin_static:
    know_c = 'Public' if not any(zone_vis[z] == 'count_only' for z in origin_c) else 'Owner(Current)'
else:
    know_c = 'Owner(Current)'
label = know_c                      # market elements and .color are Public
accepted = label == 'Public'        # deciding player is left_of(current)
print(f'know(c) after the reveal = {know_c}; label of the options of `stash.g` = {label}; '
      f'E0802 = {not accepted}')


# Engine side: the left player's view of the move, the reveal, and the vault.
def left_view(color):
    seen_by_left = not (count_only_first or spec_no_reveal)
    return ('hand: one handle left', 'vault: count +1',
            'revealed: player only' if not seen_by_left else f'revealed: {color}')


market = {'m1': 'red', 'm2': 'blue'}
views = {}
for color in ('red', 'blue'):
    live = tuple(g for g, col in market.items() if col == color)
    views.setdefault(left_view(color), set()).add(live)
split = any(len(v) > 1 for v in views.values())
print('left player cannot tell the two colors apart =', len(views) == 1,
      '| live market gems differ =', split)

if accepted and split:
    print('LEAK the options of `stash.g` show the left player the color of a gem nobody saw')
    print('defect')
    sys.exit(1)
print('no defect')
sys.exit(0)
