"""Probe: a view can call `can_act` on another player, and nothing checks its reads.

CHECKER.md section 9.10 checks each `Call` of a rules function in a view (`E0803`).
`can_act` is a built-in, a `BCall`, and neither section 9.10, section 10.5, nor SPEC.md
section 15.2 restricts it in a view. Section 9.5 gives `can_act(A, p)` the labels of
the option set of `A` with `Current` read as `p`, so for `play` in `gem_market.kmj`
the value has the label `Owner(p)`. A view reads only the projection of `me`
(SPEC.md sections 2.1 and 15.2), and the projection of `me` holds `p`'s hand as
handles. So this view line has a value that `me`'s projection does not decide:

    view:
      layout:
        Column:
          for each p in others(me):
            if can_act(play, p):
              Text("can play")

A client cannot compute it from what it receives, and any host that computes it for
the client sends `me` a fact about `p`'s hand.

Exit 1 when the spec accepts such a view expression, 0 otherwise.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
CHECKER = (ROOT / 'specs/komaji/CHECKER.md').read_text(encoding='utf-8')
SPEC = (ROOT / 'specs/komaji/SPEC.md').read_text(encoding='utf-8')
GAME = (ROOT / 'examples/gem_market.kmj').read_text(encoding='utf-8')


def section(text, number):
    m = re.search(r'^(#+) ' + re.escape(number) + r'\.? .*$', text, re.M)
    if not m:
        print(f'probe broken: no section {number}')
        sys.exit(2)
    level = len(m.group(1))
    rest = text[m.end():]
    end = re.search(r'^#{1,%d} ' % level, rest, re.M)
    return rest[:end.start()] if end else rest


view_rules = section(CHECKER, '9.10') + section(CHECKER, '10.5') + section(SPEC, '15.2')
restricted = 'can_act' in view_rules or 'BCall' in view_rules
label_rule = re.search(r'`can_act\(A, p\)` has the label of `p` joined with the labels of every read '
                       r'in the option set of `A`', section(CHECKER, '9.5')) is not None
view_reads_projection = 'A view reads the projection of `me`' in section(SPEC, '15.2')

play = re.search(r'^  action play\((\w+) in current\.hand where (.*)\):$', GAME, re.M)
hand_owner_only = re.search(r'^    zone hand: set of Order, owner_only$', GAME, re.M) is not None
reads_face = bool(play) and f'{play.group(1)}.effect' in play.group(2)
print('view rules mention can_act or BCall =', restricted)
print('CHECKER 9.5 can_act label rule present =', label_rule,
      '| SPEC 15.2 view reads the projection of me =', view_reads_projection)
print('gem_market play reads a face field of current.hand =', reads_face,
      '| hand is owner_only =', hand_owner_only)

accepted = not restricted
label = 'Owner(p)' if (label_rule and reads_face and hand_owner_only) else 'Public'


# Model of can_act(play, p) in gem_market: market and coins are public.
def can_act_play(hand, market_costs, coins, others_vaults):
    can_trade = any(c <= coins for c in market_costs)
    can_rob = any(v > 0 for v in others_vaults)
    return any((e != 'trade' or can_trade) and (e != 'thief' or can_rob) for e in hand)


public = dict(market_costs=[4, 5, 5, 4], coins=2, others_vaults=[0, 0])
worlds = {'p holds a trade order': ['trade'], 'p holds a prospect order': ['prospect']}
values = {name: can_act_play(hand, **public) for name, hand in worlds.items()}
# me sees p's one-card hand as one handle in both worlds: Order has no public field.
order_public_fields = re.search(r'^  component Order:\n((?:    .*\n)+)', GAME, re.M)
no_public_field = order_public_fields and 'public' not in order_public_fields.group(1)
same_projection = bool(no_public_field)
print('values of can_act(play, p):', values, '| me sees the same projection =', same_projection,
      '| label =', label)

if accepted and label != 'Public' and same_projection and len(set(values.values())) > 1:
    print('LEAK a view expression depends on p\'s owner_only hand, which me does not receive')
    print('defect')
    sys.exit(1)
print('no defect')
sys.exit(0)
