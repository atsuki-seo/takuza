"""Probe: the step limit does not bound the size of a stored value.

Intent: SPEC.md section 1, "Termination and isolation": step and move limits
bound every computation. SEMANTICS.md section 9.1 relies on a small state.

The probe reads the charges from SEMANTICS.md (the `Range` element charge,
the visits of `values`, the element charge of `set` with `assign`, the body of
`coerce`) and the step limit from SPEC.md section 18. It then prices this body:

    let a = 0..N-1
    let b = values(a, i => a)
    let c = values(a, i => b)
    set grid = c            # var grid: list of list of list of 0..9

and computes the canonical bytes of `grid` by SEMANTICS.md section 3.1.
Exit 1 when one resolution within the step limit stores more than 1 KiB of
canonical state per charged step.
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
range_charge = need(r'\| `Range` \| ([^|]+) \|\n', SEM, 'the Range element charge').group(1)
values_visits = need(r'\| `values\(S, f\)` \| [^|]+ \| ([^|]+) \|', SEM, 'the visits of values').group(1).strip()
assign_charge = need(r'\| `assign` \| [^|]+ \| ([^|]+) \|', SEM, 'the element charge of assign').group(1).strip()
coerce_body = need(r'fn coerce\(.*?\n}\n', SEM, 'fn coerce').group(0)
table = need(r'Element charges of expression nodes:\n\n(.*?)\n\n', SEM, 'the element charge table').group(1)
charged_nodes = re.findall(r'^\| `(\w+)`', table, re.M)

assert 'number of integers' in range_charge, range_charge
assert values_visits == '`S.count`', values_visits
store_is_free = assign_charge == '0' and 'charge' not in coerce_body
local_is_free = 'Local' not in charged_nodes and 'ListLit' not in charged_nodes


def deep(n):          # elements that a deep walk of c visits
    return n + n * n + n * n * n


def steps(n):
    let_a = 1 + 1 + 2 + n                 # Let, Range, two IntLit, n integers
    let_b = 1 + 1 + 1 + n + n             # Let, BCall, Local a, n visits, n bodies of one Local
    let_c = let_b
    store = 1 + 1 + 1 + (0 if store_is_free else deep(n))   # Set, VarRef, Local c
    return let_a + let_b + let_c + store


def canonical_bytes(n):                   # List = tag + u32 count + elements, Int = tag + i32
    inner = 5 + 5 * n
    mid = 5 + n * inner
    return 5 + n * mid


lo, hi = 0, limit
while lo < hi:
    mid = (lo + hi + 1) // 2
    if steps(mid) <= limit:
        lo = mid
    else:
        hi = mid - 1
n = lo
size = canonical_bytes(n)
print(f'step limit {limit}, assign charge "{assign_charge}", coerce charges: {"charge" in coerce_body}, '
      f'Local/ListLit element charge: {not local_is_free}')
print(f'N = {n}: the body charges {steps(n)} steps and stores {deep(n)} values')
print(f'canonical bytes of grid: {size} ({size / 2**40:.1f} TiB), {size // steps(n)} bytes per step')
print(f'coerce clamps {n ** 3} range elements with no charge' if store_is_free else 'the store is charged')
if size > 1024 * steps(n):
    print('DEFECT: one resolution within the step limit builds a state that no engine can encode or hash')
    sys.exit(1)
print('ok: the stored state stays within 1 KiB per charged step')
