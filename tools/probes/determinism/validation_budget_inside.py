"""Probe: does the cost of checking a legal move fault the match?

SEMANTICS.md section 8.2 promises that "a player therefore cannot stop a match
with a move whose check is expensive", and SPEC.md section 13.2 that "a player
cannot stop a match by sending a move whose check would fault". SPEC.md
section 12.8 starts a resolution at an accepted move. This probe reads the step
rules that SEMANTICS.md sections 4.2, 8.2, 8.4, and 9.2 give for validation,
runs them on two small moves, and reports whether a legal move faults the
match. Exit 1 when one does, 0 when none does, 2 when the text cannot be read.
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


# The rules, as the documents state them.
limits = section(SPEC, '18. Limits')
m = re.search(r'\| Steps per resolution \| ([\d,]+) \|', limits)
need(m, 'the default step limit in SPEC.md section 18')
MAX = int(m.group(1).replace(',', ''))

spec_res = section(SPEC, '12.8 Step limit')
starts_at_acceptance = 'A resolution is the work from one accepted move to the next decision point' in spec_res

steps_sec = section(SEM, '4.2 Steps')
absolute = 'After every charge, if the counter exceeds the limit' in steps_sec
need(re.search(r'\| `Range` \| The number of integers in the result\. \|', steps_sec), 'the Range charge')

search_sec = section(SEM, '8.2 Domains and the canonical search')
m = re.search(r'cx\.candidate_limit\.replace\((.+?)\);', search_sec)
need(m, 'the candidate budget in SEMANTICS.md section 8.2')
budget_expr = m.group(1).replace('cx.', '')
narrows = 'fn narrow(outer: Option<u32>, own: u32) -> u32 { outer.map_or(own, |l| l.min(own)) }' in search_sec
propagates = bool(re.search(r'Err\(StepLimit\) if cx\.resolution_spent\(\) => Err\(StepLimit\)', search_sec))
promise_sem = 'A player therefore cannot stop a match with a move whose check is expensive' in search_sec
promise_spec = 'So a player cannot stop a match by sending a move whose check would fault' in section(SPEC, '13.2 How each construct becomes finite')

apply_sec = section(SEM, '9.2 The procedure')
code = apply_sec.split('```rust', 1)[1].split('```', 1)[0]
one_cx = code.count('Cx::new(') == 1
act_faults = bool(re.search(r'valid_args\(&s, &mut cx, \*action, player, args\)\.map_err\(Fault\)\?', code))
sheet_faults = bool(re.search(r'for o in orders \{.*?valid_args\(&s, &mut cx, o\.action[^\n]*?\.map_err\(Fault\)\?', code, re.S))
body_shares = bool(re.search(r'advance\(&mut s, &mut cx\)', code))
covers_validation = 'The step counter covers validation' in apply_sec
comment_outside = 'Validation runs outside the resolution, so every candidate fault, StepLimit included, makes the move illegal' in code
sem_outside = 'Validation and move tree pages run outside every resolution' in search_sec
check_sec = section(SEM, '8.4 Validating a move')
sim_sec = section(SEM, '7.6 Simultaneous')
void_on_fault = 'If it is not legal, also because its check faults' in sim_sec
promise_trial = 'A rule fault or a step overrun in the trial makes the move not legal, and the match goes on' in section(SPEC, '9.4 Legality after the move')
range_validation = 'A `Range` source costs its node and its bounds, with no element charge' in check_sec
own_counter = 'Cx::check(' in check_sec      # each check on a counter of its own, not the counter of apply

print(f'step limit {MAX}; SPEC 12.8 starts the resolution at acceptance: {starts_at_acceptance}')
print(f'SEMANTICS 9.2: one step counter per apply: {one_cx}, it covers validation: {covers_validation}, '
      f'the body shares it: {body_shares}')
print(f'SEMANTICS 4.2 absolute limit after every charge: {absolute}; 8.2 candidate budget: {budget_expr}; '
      f'StepLimit passes out of a candidate once the resolution is spent: {propagates}')
print(f'SEMANTICS 9.2 maps a validation fault to a match fault: act {act_faults}, sheet {sheet_faults}')
print(f'yet the text also says validation runs outside every resolution: 8.2 {sem_outside}, comment in 9.2 {comment_outside}')
print(f'SEMANTICS 8.4 runs each check on a counter of its own: {own_counter}')


class StepLimit(Exception):
    pass


class Cx:
    """The step counter of one call, with the budgets the documents give."""

    def __init__(self, in_resolution):
        self.steps = 0
        self.candidate_limit = None
        self.in_resolution = in_resolution

    def charge(self, n):
        self.steps += n
        if self.candidate_limit is not None and self.steps > self.candidate_limit:
            raise StepLimit
        if self.in_resolution and absolute and self.steps > MAX:
            raise StepLimit

    def resolution_spent(self):
        return self.in_resolution and self.steps > MAX

    def candidate(self, check):
        outer = self.candidate_limit
        narrow = (lambda l, n: n if l is None else min(l, n)) if narrows else None
        self.candidate_limit = eval(budget_expr, {'min': min, 'max': max, 'narrow': narrow},
                                    {'steps': self.steps, 'max_steps': MAX, 'outer': outer, 'candidate_limit': outer})
        try:
            return check(self)
        except StepLimit:
            if propagates and self.resolution_spent():
                raise
            return False
        finally:
            self.candidate_limit = outer


def check_cost(k):
    # `x in 0..1` checked directly (section 8.4: Range node and two bounds), then
    # `when count(0..k) >= 0`: Bin, BCall, Range, two IntLit bounds, k + 1 integers, IntLit 0.
    domain = 3 if range_validation else 3 + 2
    return domain, 6 + (k + 1)


def run_check(cx, k):
    if own_counter:
        cx = Cx(in_resolution=False)
    def check(cx):
        domain, when = check_cost(k)
        cx.charge(domain)
        cx.charge(when)
        return True
    return cx.candidate(check)


def apply_act(k, body):
    """Apply act(a, [1]) whose check is `when count(0..k) >= 0`, then run a body of `body` steps."""
    cx = Cx(in_resolution=VALIDATION_IN)
    try:
        legal = run_check(cx, k)
        if not legal:
            return 'rejected', cx.steps
        if not body_shares:
            cx.steps = 0
        cx.in_resolution = True
        cx.charge(body)
        return 'accepted', cx.steps
    except StepLimit:
        return 'FAULT' if act_faults else 'rejected', cx.steps


def apply_sheet(ks):
    cx = Cx(in_resolution=VALIDATION_IN)
    try:
        for k in ks:
            if not run_check(cx, k):
                return 'rejected', cx.steps
        return 'accepted', cx.steps
    except StepLimit:
        return 'FAULT' if sheet_faults else 'rejected', cx.steps


def apply_last_submit(trials):
    """The last submission of a node with one `after` order per participant. Its own
    order is validated, then stage Resolve validates every order again (section 7.6),
    all in the resolution of this apply."""
    cx = Cx(in_resolution=VALIDATION_IN)
    log = []
    try:
        if not run_check(cx, trials[-1]):
            return 'rejected', cx.steps, log
        cx.in_resolution = True
        for i, k in enumerate(trials):
            ok = run_check(cx, k)
            log.append(f'order of participant {i}: {"resolved" if ok else "void"} at {cx.steps}')
        return 'resolved', cx.steps, log
    except StepLimit:
        return 'FAULT', cx.steps, log


def tree_legal(k):
    # A move tree page runs outside every resolution (section 8.3): only the candidate budget.
    return run_check(Cx(in_resolution=False), k)


# The pseudo-code and SEMANTICS 8.4 put validation inside the resolution. The comment
# in 9.2 and the prose of 8.2 put it outside. Scenarios run first as the pseudo-code says.
VALIDATION_IN = covers_validation or not starts_at_acceptance
defect = False

print()
print('Scenario 0: action a(n in 0..1) when count(0..(n * 100000)) >= 0. A player sends a(1).')
k = 100000
print(f'  move tree page: a(1) legal = {tree_legal(k)} (check {sum(check_cost(k))} steps > {MAX})')
result, steps = apply_act(k, 0)
print(f'  apply(act a(1)) -> {result} at {steps} steps')
if result == 'FAULT':
    defect = True
    print('  DEFECT: a move whose check runs past the step limit faults the match instead of being rejected.')

print()
print('Scenario 1: action a(n in 0..1) when count(0..(n * 90000)) >= 0, body `let k = count(0..19999)` (20005 steps).')
print('  (the check of a(1) is charged as `when count(0..90000) >= 0`, a lower bound of its cost)')
k, body = 90000, 20005
print(f'  move tree page: a(1) legal = {tree_legal(k)} (check {sum(check_cost(k))} steps <= {MAX})')
print(f'  the body alone: {body} steps <= {MAX}')
result, steps = apply_act(k, body)
print(f'  apply(act a(1)) -> {result} at {steps} steps')
if result == 'FAULT':
    defect = True
    print('  DEFECT: a legal move with a cheap body faults the match because its check was expensive.')

print()
print('Scenario 2: simultaneous hold, move per units(it), two units, each order check `when count(0..59990) >= 0`.')
ks = [59990, 59990]
print(f'  move tree page: each order legal = {[tree_legal(k) for k in ks]} '
      f'(each {sum(check_cost(ks[0]))} steps <= {MAX})')
result, steps = apply_sheet(ks)
print(f'  apply(submit [order 1, order 2]) -> {result} at {steps} steps')
print(f'  the timeout sheet of SEMANTICS 12 is the same two first orders -> {apply_sheet(ks)[0]}')
if result == 'FAULT':
    defect = True
    print('  DEFECT: a sheet with one legal order under every element node faults the match, '
          'also when the host sends it as the timeout move.')

print()
print('Scenario 3: simultaneous step for players, `action step(d in 0..0)` with `after true` and the body')
print('  `let k = count(0..59990)`, so each trial costs about 60000 steps. Both players submit d = 0.')
trials = [59990, 59990]
print(f'  submission of participant 0 -> {apply_sheet(trials[:1])[0]}')
result, steps, log = apply_last_submit(trials)
for line in log:
    print('  ' + line)
print(f'  submission of participant 1, which reveals and resolves the node -> {result} at {steps} steps')
print(f'  (SEMANTICS 7.6 voids an order whose check faults: {void_on_fault})')
if result == 'FAULT':
    defect = True
    print('  DEFECT: two accepted submissions, each with a trial far below the limit, fault the match at the reveal.')

print()
print('The same moves with validation outside the resolution, as the comment in SEMANTICS 9.2 says:')
pseudo = (apply_act(100000, 0)[0], apply_act(90000, 20005)[0], apply_sheet([59990, 59990])[0],
          apply_last_submit([59990, 59990])[0])
VALIDATION_IN = False
comment = (apply_act(100000, 0)[0], apply_act(90000, 20005)[0], apply_sheet([59990, 59990])[0],
           apply_last_submit([59990, 59990])[0])
for n, (a, b) in enumerate(zip(pseudo, comment)):
    print(f'  scenario {n}: pseudo-code {a}, comment {b}')
    if 'FAULT' in (a, b):
        defect = True
if pseudo != comment:
    defect = True
    print('  DEFECT: two engines that each follow one sentence of SEMANTICS 9.2 give different results.')

print()
print(f'promise in SPEC 9.4 for a trial: {promise_trial}')
print(f'promises in the text: SEMANTICS 8.2 {promise_sem}, SPEC 13.2 {promise_spec}')
print('intent: each move above is accepted, or at worst rejected; the match never faults.')
sys.exit(1 if defect and (promise_sem or promise_spec) else 0)
