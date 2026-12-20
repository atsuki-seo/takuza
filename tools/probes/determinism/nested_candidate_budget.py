"""Probe: does a candidate check keep a budget of its own when it calls can_act?

SEMANTICS.md section 8.2 says that each candidate check has a step budget of
its own, equal to the step limit, and that a check that runs past it is not
legal. Its `candidate` function sets the budget of a nested check, such as one
inside `can_act`, from the steps at that moment. This probe reads that function
and the step rules, evaluates the same `when` with its two operands in either
order on a move tree page (outside every resolution), and reports whether the
legal set depends on the operand order or lets a check run past its budget.
Exit 1 on a defect, 0 without one, 2 when the text cannot be read.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = (ROOT / 'specs/komaji/SPEC.md').read_text(encoding='utf-8')
SEM = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')


def section(text, heading):
    m = re.search(r'^(#+) ' + re.escape(heading) + r'\s*$', text, re.M)
    if not m:
        sys.exit(f'cannot find heading {heading!r}')
    level = len(m.group(1))
    rest = text[m.end():]
    end = re.search(r'^#{1,%d} ' % level, rest, re.M)
    return rest[:end.start()] if end else rest


def need(cond, what):
    if not cond:
        print(f'cannot read the rule: {what}. Update the probe.')
        sys.exit(2)


m = re.search(r'\| Steps per resolution \| ([\d,]+) \|', section(SPEC, '18. Limits'))
need(m, 'the default step limit')
MAX = int(m.group(1).replace(',', ''))

search_sec = section(SEM, '8.2 Domains and the canonical search')
m = re.search(r'cx\.candidate_limit\.replace\((.+?)\);', search_sec)
need(m, 'the candidate budget')
budget_expr = m.group(1).replace('cx.', '')
need('fn search(' in search_sec and 'candidate(cx, a, |cx| complete(' in search_sec, 'the search wraps a tuple in candidate')
own_budget = 'Each candidate check has a step budget of its own, equal to the step limit' in search_sec
past_budget = 'A check that runs past its own budget makes that candidate not legal' in search_sec
same_set = 'every engine finds the same legal set' in search_sec
can_act_row = re.search(r'\| `can_act\(A, p\)` \| Runs `search` of \[section 8\.2\]', section(SEM, '4.4 Built-in functions'))
need(can_act_row, 'can_act runs search')
steps_sec = section(SEM, '4.2 Steps')
need('1 step each time the evaluator starts an expression node' in steps_sec, 'the node charge')
need(re.search(r'\| `Range` \| The number of integers in the result\. \|', steps_sec), 'the Range charge')
and_row = re.search(r'\| `Bin` `and` \| Evaluate `l`\. If it is false, the result is false and `r` is not evaluated\. Otherwise the result is `r`\. \|',
                    section(SEM, '4.3 Expression nodes'))
need(and_row, 'the evaluation of `and`')

absolute = 'After every charge, if the counter exceeds the limit' in steps_sec
propagates = bool(re.search(r'Err\(StepLimit\) if cx\.resolution_spent\(\) => Err\(StepLimit\)', search_sec))
# The rule of a nested check: its budget, and whether a StepLimit past the outer budget passes out.
narrows = 'fn narrow(outer: Option<u32>, own: u32) -> u32 { outer.map_or(own, |l| l.min(own)) }' in search_sec
outer_spent = 'Err(StepLimit) if outer.is_some_and(|l| cx.steps > l) => Err(StepLimit)' in search_sec
validation_in = 'It runs inside `apply` and charges its steps to the resolution' in section(SEM, '8.4 Validating a move')

print(f'step limit {MAX}; candidate budget at the start of a check: {budget_expr}; narrow keeps the outer budget: {narrows}; '
      f'a StepLimit past the outer budget passes out: {outer_spent}')
print(f'prose: own budget equal to the limit: {own_budget}; past it is not legal: {past_budget}; '
      f'same legal set in every engine: {same_set}')


class StepLimit(Exception):
    pass


class Cx:
    def __init__(self, in_resolution=False):
        self.steps = 0
        self.limit = None
        self.in_resolution = in_resolution

    def charge(self, n):
        self.steps += n
        if self.limit is not None and self.steps > self.limit:
            raise StepLimit
        if self.in_resolution and absolute and self.steps > MAX:
            raise StepLimit

    def candidate(self, check):
        outer = self.limit
        narrow = (lambda l, n: n if l is None else min(l, n)) if narrows else None
        self.limit = eval(budget_expr, {'min': min, 'max': max, 'narrow': narrow},
                          {'steps': self.steps, 'max_steps': MAX, 'outer': outer, 'candidate_limit': outer})
        try:
            return check(self)
        except StepLimit:
            if self.in_resolution and propagates and self.steps > MAX:
                raise             # the resolution is spent: a rule fault of the match
            if outer_spent and outer is not None and self.steps > outer:
                raise             # the check around it is spent too
            return False          # the candidate is not legal
        finally:
            self.limit = outer


def heavy(cx):
    # `count(0..59990) >= 0`: Bin, BCall, Range, two IntLit bounds, 59991 integers, IntLit 0.
    cx.charge(1)
    cx.charge(1)
    cx.charge(1 + 2)
    cx.charge(59991)
    cx.charge(1)
    return True


def can_act_b(cx):
    # can_act(B, current): BCall, ActionRef, Name current, then search B.
    # B(y in 0..0) when count(0..59990) >= 0. The Range source is lazy: node, bounds, one integer.
    cx.charge(3)

    def domain(cx):
        cx.charge(1 + 2)
        return [0]

    vs = cx.candidate(domain)
    for _ in vs or []:
        cx.charge(1)
        if cx.candidate(heavy):
            return True
    return False


def check_a(order, in_resolution=False):
    """The check of A(0) with `when L and R`, on a move tree page or in apply."""
    cx = Cx(in_resolution)
    start = cx.steps

    def tuple_check(cx):
        cx.charge(1)                       # the Bin `and`
        first, second = (heavy, can_act_b) if order == 'heavy first' else (can_act_b, heavy)
        if not first(cx):
            return False
        return second(cx)

    legal = cx.candidate(tuple_check)
    return legal, cx.steps - start


results = {}
for order in ('heavy first', 'can_act first'):
    legal, used = check_a(order)
    results[order] = (legal, used)
    print(f'A(x in 0..0) when {"count(0..59990) >= 0 and can_act(B, current)" if order == "heavy first" else "can_act(B, current) and count(0..59990) >= 0"}: '
          f'legal = {legal}, steps of the check = {used}')

defect = False
if results['heavy first'][0] != results['can_act first'][0]:
    defect = True
    print('DEFECT: two `when` clauses with the same value and the same total cost give different legal sets.')
for order, (legal, used) in results.items():
    if legal and used > MAX and own_budget and past_budget:
        defect = True
        print(f'DEFECT: the check ({order}) ran {used} steps, past its own budget of {MAX}, and is still legal.')
if validation_in and results['heavy first'][0]:
    try:
        check_a('heavy first', in_resolution=True)
        print('apply(act A(0)), the move the page lists: accepted')
    except StepLimit:
        defect = True
        print('apply(act A(0)), the move the page lists: FAULT (SEMANTICS 8.4 validates inside the resolution)')
print('intent: A(0) has one legality in both orders; a check past its budget of the step limit is not legal.')
sys.exit(1 if defect else 0)
