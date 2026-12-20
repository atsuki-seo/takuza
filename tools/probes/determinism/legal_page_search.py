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
lazy_outside = bool(re.search(r'for v in vs \{\s*// lazy for Range', SEM))   # the range is produced outside candidate()
print(f'candidate budget of its own: {own_budget}; page charges no resolution: {free_page}; '
      f'children need a leaf below: {pruned}; section 8.3 names a step bound: {page_bound}')


class StepLimit(Exception):
    pass


class Cx:
    def __init__(self, in_resolution):
        self.steps, self.in_resolution, self.candidate_limit = 0, in_resolution, None

    def charge(self, n):
        self.steps += n
        if self.candidate_limit is not None and self.steps > self.candidate_limit:
            raise StepLimit
        if self.in_resolution and self.steps > LIMIT:
            raise StepLimit


def candidate(cx, check):                                 # section 8.2
    outer, cx.candidate_limit = cx.candidate_limit, cx.steps + (LIMIT if own_budget else 0)
    try:
        return check(cx)
    except StepLimit:
        if cx.in_resolution and cx.steps > LIMIT:
            raise
        return None
    finally:
        cx.candidate_limit = outer


WHERE_COST = LIMIT - 10


def heavy(cx, x):
    cx.charge(WHERE_COST)
    return x == 0


def children(cx, domain, start, limit):
    """The legal values of x from position `start` on, at most `limit` of them."""
    found = []
    cx.charge(1)                                          # the Filter node
    candidate(cx, lambda c: c.charge(1 + 2))              # the Range node and its bounds
    for x in range(domain + 1):                           # lazy, 1 step each
        cx.charge(1)
        cx.charge(1)                                      # the element charge of Filter
        if candidate(cx, lambda c: heavy(c, x)):
            found.append(x)
            if len(found) == start + limit:
                break
    return found[start:]


D = BUDGET - 10
choose = Cx(in_resolution=True)
children(choose, D, 0, 1)
print(f'stage Choose finds probe(0) in {choose.steps} steps, within the limit of {LIMIT}')
page = Cx(in_resolution=False)
got = children(page, D, 1, 1)
print(f'legal(..., start = 1, limit = 1) returns {got} after {page.steps} steps, {page.steps // LIMIT} times the step limit, with no fault')
if free_page and pruned and not page_bound and page.steps > LIMIT:
    print('DEFECT: a page of the move tree runs past every limit of SPEC.md section 18')
    sys.exit(1)
print('ok: the page is bounded')
