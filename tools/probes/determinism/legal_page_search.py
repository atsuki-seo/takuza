"""Probe: one page of the move tree has no step bound.

Intent: SPEC.md section 1, "Termination and isolation": step and move limits
bound every computation.

SEMANTICS.md section 8.2 gives each candidate check a budget of its own, equal
to the step limit, and section 8.3 says that `legal` charges nothing to any
resolution. The probe checks that these sentences are still there and that
section 8.3 names no step bound for a page. It then runs the `search` of
section 8.2 for

    action probe(x in 0..D where heavy(x))     # heavy(x) is true for x == 0 only

with D just under the move budget of SPEC.md section 18, so the checker gives
no W0304, and with a `where` that costs just under the step limit. It counts
the steps of the search at stage `Choose` (inside a resolution) and the steps
of the page `legal(state, p, [probe], start = 1, limit = 1)`.
Exit 1 when the page costs more than the step limit and nothing stops it.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
SEM = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')
SPEC = (ROOT / 'specs/komaji/SPEC.md').read_text(encoding='utf-8')


def num(pattern):
    return int(re.search(pattern, SPEC).group(1).replace(',', ''))


LIMIT = num(r'\| Steps per resolution \| ([0-9,]+) \|')
BUDGET = num(r'\| Move budget: move tree nodes per decision \| ([0-9,]+) \|')
sec83 = re.search(r'### 8\.3 The move tree\n(.*?)\n### 8\.4', SEM, re.S).group(1)
own_budget = bool(re.search(r'Each candidate check has a step budget of its own, equal to the step limit', SEM))
free_page = bool(re.search(r'changes nothing and charges nothing to any resolution', sec83))
pruned = bool(re.search(r'A child is listed only when the canonical search below it finds a leaf', sec83))
page_bound = bool(re.search(r'step (limit|budget)', sec83))
# The page budget: a counter of its own whose candidate limit is the step limit, narrowed by nested checks.
page_budget = '`Cx::page` makes it: it starts at 0, and its `cx.candidate_limit` is the step limit' in sec83
lazy_in_page = 'each element that a lazy source produces from `start` on' in sec83
narrows = 'fn narrow(outer: Option<u32>, own: u32) -> u32 { outer.map_or(own, |l| l.min(own)) }' in SEM
outer_spent = 'Err(StepLimit) if outer.is_some_and(|l| cx.steps > l) => Err(StepLimit)' in SEM
lazy_outside = bool(re.search(r'for v in vs \{\s*// lazy for Range', SEM))   # the range is produced outside candidate()
print(f'candidate budget of its own: {own_budget}; page charges no resolution: {free_page}; '
      f'children need a leaf below: {pruned}; section 8.3 names a step bound: {page_bound}')
print(f'section 8.3 gives a page one budget of the step limit: {page_budget}; lazy elements count toward it: {lazy_in_page}; '
      f'nested checks narrow it: {narrows}; an overrun of it passes out: {outer_spent}')


class StepLimit(Exception):
    pass


class Cx:
    def __init__(self, in_resolution, limit=None):
        self.steps, self.in_resolution, self.candidate_limit = 0, in_resolution, limit
        self.stopped = False

    def charge(self, n):
        self.steps += n
        if self.candidate_limit is not None and self.steps > self.candidate_limit:
            raise StepLimit
        if self.in_resolution and self.steps > LIMIT:
            raise StepLimit


def candidate(cx, check):                                 # section 8.2
    own = cx.steps + (LIMIT if own_budget else 0)
    outer = cx.candidate_limit
    cx.candidate_limit = min(outer, own) if narrows and outer is not None else own
    try:
        return check(cx)
    except StepLimit:
        if cx.in_resolution and cx.steps > LIMIT:
            raise
        if outer_spent and outer is not None and cx.steps > outer:
            raise                                         # the budget around it is spent: the page stops
        return None
    finally:
        cx.candidate_limit = outer


WHERE_COST = LIMIT - 10


def heavy(cx, x):
    cx.charge(WHERE_COST)
    return x == 0


def children(cx, domain, start, limit):
    """The legal values of x from `start` on, at most `limit` of them. Section 8.3 gives `start` as a
    position among the candidates when the page has a budget, and as a count of children before that."""
    found = []
    try:
        cx.charge(1)                                      # the Filter node
        candidate(cx, lambda c: c.charge(1 + 2))          # the Range node and its bounds
        first = start if page_budget else 0
        for x in range(first, domain + 1):                # lazy, 1 step each
            cx.charge(1)
            cx.charge(1)                                  # the element charge of Filter
            if candidate(cx, lambda c: heavy(c, x)):
                found.append(x)
                if len(found) == (limit if page_budget else start + limit):
                    break
    except StepLimit:
        if cx.in_resolution:
            raise
        cx.stopped = True                                 # the page budget ran out: more candidates follow
    return found if page_budget else found[start:]


D = BUDGET - 10
choose = Cx(in_resolution=True)
children(choose, D, 0, 1)
print(f'stage Choose finds probe(0) in {choose.steps} steps, within the limit of {LIMIT}')
page = Cx(in_resolution=False, limit=LIMIT if page_budget and lazy_in_page else None)
got = children(page, D, 1, 1)
print(f'legal(..., start = 1, limit = 1) returns {got} after {page.steps} steps, {page.steps // LIMIT} times the step limit, '
      f'{"stopped by its budget, more follow" if page.stopped else "with no fault"}')
if free_page and pruned and not page.stopped and page.steps > LIMIT:
    print('DEFECT: a page of the move tree runs past every limit of SPEC.md section 18')
    sys.exit(1)
print('ok: the page is bounded')
