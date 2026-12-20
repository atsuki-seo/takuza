"""Probe: a local holds a nested value that no charge paid for.

Intent: SPEC.md section 1, "Termination and isolation": step and move limits
bound every computation. A resolution that stops at an ask keeps its locals in
`exec.frames`, which is part of the state (SEMANTICS.md section 2.2), so every
engine encodes and hashes them.

The probe reads the charges from SEMANTICS.md (the `Range` element charge, the
visits of `values` and `subsets`, and a nesting charge in section 4.2 when one
exists) and the step limit from SPEC.md section 18. It then prices two bodies
that bind only locals and stop at an ask, so no store charges them:

    let a = 0..N-1                  let a = 0..N-1
    let b = values(a, i => a)       let b = values(a, i => a)
    let c = values(a, i => b)       let p = subsets(b, 2..2)
    ask current choose from [true, false]

Exit 1 when the locals of either body hold more than 2 elements, nested ones
included, for each charged step.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
SEM = (ROOT / 'specs/komaji/SEMANTICS.md').read_text(encoding='utf-8')
SPEC = (ROOT / 'specs/komaji/SPEC.md').read_text(encoding='utf-8')


def need(pattern, text, what):
    m = re.search(pattern, text, re.S)
    if not m:
        print(f'probe cannot find {what}; the spec changed, review this probe')
        sys.exit(2)
    return m


limit = int(need(r'\| Steps per resolution \| ([0-9,]+) \|', SPEC, 'the step limit').group(1).replace(',', ''))
steps_sec = need(r'### 4\.2 Steps\n(.*?)\n### 4\.3', SEM, 'section 4.2').group(1)
range_charge = need(r'\| `Range` \| ([^|]+) \|\n', SEM, 'the Range element charge').group(1)
values_visits = need(r'\| `values\(S, f\)` \| [^|]+ \| ([^|]+) \|', SEM, 'the visits of values').group(1).strip()
subsets_visits = need(r'\| `subsets\(S, a\.\.b\)` \| [^|]+ \| ([^|]+) \|', SEM, 'the visits of subsets').group(1).strip()

assert 'number of integers' in range_charge, range_charge
assert values_visits == '`S.count`', values_visits
assert 'produced sub-lists' in subsets_visits, subsets_visits

m = re.search(r'\*\*Nesting charge\.\*\* ([^\n]*)', steps_sec)
nesting = m.group(1) if m else ''
lambda_paid = 'lambda' in nesting       # values pays for the collections that its lambda returns
source_paid = 'source' in nesting       # subsets pays for the collections that it takes from its source


def deep(v, seen=None):                 # elements of a value, nested ones included
    seen = {} if seen is None else seen
    if not isinstance(v, list):
        return 0
    if id(v) not in seen:               # shared lists are counted in full, once per occurrence
        seen[id(v)] = len(v) + sum(deep(x, seen) for x in v)
    return seen[id(v)]


def let_a(n):                           # Let, Range, two IntLit, n integers
    return 1 + 1 + 2 + n


def values_of(n, body):                 # Let, BCall, Local a, n visits, n bodies of one Local
    return 1 + 1 + 1 + n + n + (n * deep(body) if lambda_paid else 0)


ASK = 1 + 1 + 1 + 2 + 2                 # Ask, Name current, ListLit, two items, two BoolLit


def chain(n):
    a = list(range(n))
    b = [a] * n
    c = [b] * n
    steps = let_a(n) + values_of(n, a) + values_of(n, b) + ASK
    return steps, deep(a) + deep(b) + deep(c)


def pairs(n):
    a = list(range(n))
    b = [a] * n
    k = n * (n - 1) // 2                # sub-lists of size 2
    held_p = k + k * (2 + 2 * deep(a))
    subsets = 1 + 1 + 1 + 1 + 2 + 2 * k + (2 * k * deep(a) if source_paid else 0)   # Let, BCall, Local, Range, IntLit
    steps = let_a(n) + values_of(n, a) + subsets + ASK
    return steps, deep(a) + deep(b) + held_p


def largest(body):
    lo, hi = 0, limit
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if body(mid)[0] <= limit:
            lo = mid
        else:
            hi = mid - 1
    return lo


print(f'step limit {limit}, nesting charge of lambda results: {lambda_paid}, of source elements: {source_paid}')
defect = False
for name, body in (('values chain', chain), ('subsets of nested lists', pairs)):
    n = largest(body)
    steps, held = body(n)
    print(f'{name}: N = {n}, {steps} steps charged, the locals hold {held} elements '
          f'({held * 5 / 2**30:.2f} GiB of canonical bytes), {held / steps:.2f} per step')
    defect |= held > 2 * steps
if defect:
    print('DEFECT: one resolution within the step limit leaves locals that no engine can encode or hash')
    sys.exit(1)
print('ok: every element that the locals hold was charged when it was built')
