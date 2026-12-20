#!/usr/bin/env python3
"""Probe: an equality fact about a variable outlives a `set` of that variable inside a trial.

Witness game: cases/trial_stale_state_term.kmj

    var boss: Player = players[0]                 # public
    action coup():
      after lucky
      do:
        if boss == current:
          set boss = left_of(current)
          if any(boss.hand, .color == red):       # hand is owner_only
            set lucky = true

CHECKER.md section 9.2 gives a variable of type Player the term `State(e)` in an
option set, "where the state is fixed". Section 9.7 puts the body of an action
with `after` into the option set as trial reads, and a body changes the state.
The probe reads these rules, labels the read `.color` of `boss.hand`, and runs
the trial on two states that differ only in the hand of the other seat.

Exit 1: the fact `State(boss) = Current` makes the read visible to `current`, so
the checker gives no E0802, and the highlight of `coup` shows the other hand.
Exit 0: the rules give the read a label that `current` may not see.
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
    return None


checker = read('specs/komaji/CHECKER.md')
s91, s92, s93, s94, s97 = (section(checker, n) for n in ('9.1', '9.2', '9.3', '9.4', '9.7'))

state_term = cell(rows(s92), 'In an option set only: a `VarRef`')
if_fact = 'In `if c:`, the facts of `c` hold in the first branch' in s92
option_set = rows(s97)
turn_set = next((c[2] for c in option_set if len(c) >= 3 and c[0] == 'A turn action'), '')
trial_in_option_set = 'the trial reads of `after`' in turn_set
body_is_trial_read = 'The trial reads of an action with `after` are every read of `after`, of the body' in s97
zone_origin = cell(rows(s93), 'The same for `PlayerZone(p, Z)`')
face_owner = cell(rows(s94), '`owner_only`, per-player, with owner term `t`')
owner_visible = re.search(r'Label::Owner\(t\) => same_player\(t, d\)', s91) is not None
guard = [l for l in (s92 + s97).splitlines()
         if ('`State`' in l and re.search(r'\btrial', l))
         or (re.search(r'\bfacts?\b', l) and re.search(r'`set`|\bassign|\bstore', l))]

print('CHECKER 9.2, canon of a Player variable in an option set:', state_term)
print('CHECKER 9.2, the facts of an `if` condition hold in its first branch:', if_fact)
print('CHECKER 9.7, option set of a turn action:', turn_set)
print('CHECKER 9.7, the body is a trial read:', body_is_trial_read)
print('CHECKER 9.3, origin of p.hand:', zone_origin, '| 9.4, its face label:', face_owner)
print('CHECKER 9.2 and 9.7, lines that end a fact at a `set` or keep `State` terms out of a trial:', len(guard))

# The checker's view of the read `.color` in `any(boss.hand, .color == red)`.
facts = set()
if state_term and state_term.startswith('`State(e)`') and trial_in_option_set and body_is_trial_read and if_fact:
    facts.add(frozenset(['State(boss)', 'Current']))          # from `if boss == current:`
if guard:
    facts.clear()                                             # some rule drops the fact at `set boss = ...`
owner_term = 'State(boss)' if state_term else None
same_player = owner_term == 'Current' or frozenset([owner_term, 'Current']) in facts
label = 'Owner(%s)' % owner_term if owner_term else 'Secret'
visible = owner_visible and face_owner == '`Owner(t)`' and same_player
print('  trial read: .color of an element of boss.hand   label %s, visible to current: %s' % (label, visible))
print('no E0802 for `coup`:', visible)


def legal_coup(hands, current=0):
    state = {'boss': 0, 'lucky': False}                       # the copy of SPEC 9.4
    if state['boss'] == current:
        state['boss'] = (current + 1) % 2                     # set boss = left_of(current)
        if any(c == 'red' for c in hands[state['boss']]):     # reads the hand of seat 1
            state['lucky'] = True
    return state['lucky']                                     # after lucky


worlds = {'seat 1 holds a red card': [['blue', 'blue'], ['red', 'blue']],
          'seat 1 holds no red card': [['blue', 'blue'], ['blue', 'blue']]}
result = {name: legal_coup(h) for name, h in worlds.items()}
for name, legal in result.items():
    print('  %-25s seat 0 holds blue, blue and sees two handles in the other hand. coup is live: %s' % (name, legal))
leak = len(set(result.values())) > 1
print('two states with one projection for seat 0 give two move trees:', leak)
if visible and leak:
    print('DEFECT: the highlight of `coup` shows seat 0 whether the owner_only hand of seat 1 holds a red card')
    sys.exit(1)
print('no defect')
