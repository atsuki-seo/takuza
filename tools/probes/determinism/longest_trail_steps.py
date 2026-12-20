"""Probe: does the text fix the step charge of longest_trail?

SPEC.md section 12.8 and SEMANTICS.md section 4.2 make the step count the same
in every engine. SEMANTICS.md section 4.4 gives the search of `longest_trail`
and its charge. This probe reads the two sentences that decide when `P` runs
and when the adjacency list of a cell is charged, builds every reading of them
that the text allows, runs each reading on a row of three cells, and reports
whether the readings charge different steps. Exit 1 when they differ, 0 when
the text leaves one reading or the readings agree, 2 when the text cannot be read.
"""
import itertools
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SEM = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')


def section(text, heading):
    m = re.search(r'^(#+) ' + re.escape(heading) + r'\s*$', text, re.M)
    if not m:
        sys.exit(f'cannot find heading {heading!r}')
    level = len(m.group(1))
    rest = text[m.end():]
    end = re.search(r'^#{1,%d} ' % level, rest, re.M)
    return rest[:end.start()] if end else rest


builtins = section(SEM, '4.4 Built-in functions')
row = re.search(r'^\| `longest_trail\(S, P\)` \|.*\| (.+?) \|$', builtins, re.M)
para = re.search(r'^`longest_trail\(S, P\)` drops duplicate cells.*$', builtins, re.M)
if not row or not para:
    print('cannot find the longest_trail rule. Update the probe.')
    sys.exit(2)
visits, para = row.group(1), para.group(0)
print(f'visits: {visits}')
when_p = re.search(r'(Before it extends a trail of two or more cells|when the trail has two or more cells), it evaluates `P`[^.]*\.', para)
print(f'P rule: {when_p.group(0) if when_p else None}')
per_added = 'One per cell that the search adds to a trail' in visits
per_from = ('plus the adjacency list size of each cell it extends from' in visits
            or 'plus the size of each adjacency list that it reads' in visits)
if not (when_p and per_added and per_from):
    print('the sentences this probe reads changed. Update the probe.')
    sys.exit(2)

# A sentence that settles each question would contain one of these phrases.
p_settled = bool(re.search(r'(even|also) when (it|the trail) (has|finds|can add) no|whether or not|'
                           r'only when (it|the trail) (has|can)|before it looks at|also when no cell can extend', para))
adj_settled = bool(re.search(r'(even|also) when it (adds|extends by) no|each cell whose adjacency list it (reads|scans)|'
                             r'only when it adds|Each read is charged, also when no cell', para + ' ' + visits))
print(f'the text settles when P runs: {p_settled}; when the adjacency list is charged: {adj_settled}')

# A row of three grid cells, indices 0, 1, 2. Adjacency as SEMANTICS 1.4: sorted, inside the zone.
ADJ = {0: [1], 1: [0, 2], 2: [1]}
S = [0, 1, 2]
P_COST = 2            # `.empty`: the Member node and the Local node, as in SEMANTICS 3.3


def run(p_before_scan, adj_when_scanned):
    """p_before_scan: P runs at every trail end of two or more cells, or only when a cell can be added.
    adj_when_scanned: the adjacency list is charged whenever it is read, or only when a cell is added from it."""
    steps = 0
    best = 0

    def dfs(trail):
        nonlocal steps, best
        best = max(best, len(trail))
        last = trail[-1]
        nxt = [c for c in ADJ[last] if c in S and c not in trail]
        if len(trail) >= 2:
            if p_before_scan or nxt:
                steps += P_COST
                # P is `.empty`, true on every empty cell
        if adj_when_scanned or nxt:
            steps += len(ADJ[last])
        for c in nxt:
            steps += 1
            dfs(trail + [c])

    for c in S:
        steps += 1
        dfs([c])
    return best, steps


results = {}
for a, b in itertools.product([True, False], repeat=2):
    if p_settled and not a:
        continue
    if adj_settled and not b:
        continue
    best, steps = run(a, b)
    results[(a, b)] = steps
    print(f'P {"at every trail end" if a else "only before an extension"}, adjacency '
          f'{"whenever read" if b else "only when a cell is added"}: result {best}, steps {steps} (visits and the node charges of P)')

counts = set(results.values())
print('intent: one charge for longest_trail(row of 3 cells, .empty) in every engine.')
if len(counts) > 1:
    print(f'DEFECT: readings that the text allows charge {sorted(counts)} steps.')
    sys.exit(1)
sys.exit(0)
