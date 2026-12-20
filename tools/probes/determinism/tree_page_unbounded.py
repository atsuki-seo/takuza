"""Probe: no step bound applies to the work of a move tree page.

Spec parts read: SEMANTICS.md 8.2 (search, lazy Range production, candidate budgets),
8.3 (move tree pages), 12 (timeouts), SPEC.md 1 (the property "Step and move limits bound
every computation"), 13.4 and 17 (W0304 is a warning, warnings do not block publishing).
The probe runs the search of 8.2 for `a(x in 0..N where x == 5)` in two settings:
inside a resolution, and as a move tree page. It exits 1 when the page does more than ten
times the step limit of work without a StepLimit.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SEM = (ROOT / "specs/komaji/SEMANTICS.md").read_text(encoding="utf-8")
SPEC = (ROOT / "specs/komaji/SPEC.md").read_text(encoding="utf-8")


def need(cond, what):
    if not cond:
        print(f"probe cannot find the spec text for: {what}")
        sys.exit(2)


max_steps = int(re.search(r"Steps per resolution \| ([\d,]+) \|", SPEC).group(1).replace(",", ""))
need("then produce the integers in order, charging 1 for each" in SEM, "lazy Range production charges 1 each")
need("It changes nothing and charges nothing to any resolution." in SEM, "tree pages charge no resolution")
need("The page reports whether more children follow." in SEM or "The page reports whether more candidates follow" in SEM,
     "a page reports whether more follow")
need("Validation and move tree pages run outside every resolution" in SEM, "pages run outside a resolution")
step_bound_claim = "Step and move limits bound every computation" in SPEC
warn_only = "Errors block publishing. Warnings do not." in SPEC and "warns (`W0304`)" in SPEC
# SEMANTICS 8.3: a page has one budget of the step limit, which the lazy elements count toward.
page_budget = ("`Cx::page` makes it: it starts at 0, and its `cx.candidate_limit` is the step limit" in SEM
               and "each element that a lazy source produces from `start` on" in SEM)
narrows = "fn narrow(outer: Option<u32>, own: u32) -> u32 { outer.map_or(own, |l| l.min(own)) }" in SEM
print(f"a page has one budget of the step limit, lazy elements included: {page_budget}; nested checks narrow it: {narrows}")

# The order of the lines of `search` decides where the element charge lands.
search_src = re.search(r"fn search\(.*?\n}\n", SEM, re.S).group(0)
i_cand = search_src.index("candidate(cx, a, |cx| candidates(src")
i_for = search_src.index("for v in vs")
produce_outside_wrapper = i_cand < i_for  # the lazy elements are produced by the for loop
print(f"lazy production happens in the `for v in vs` loop, after the candidate wrapper closed: {produce_outside_wrapper}")


class Over(Exception):
    pass


class Cx:
    def __init__(self, resolution):
        self.steps = 0
        self.resolution = resolution   # True inside a resolution
        self.cand = None               # candidate_limit, set only inside candidate()

    def charge(self, n):
        self.steps += n
        if self.cand is not None and self.steps > self.cand:
            raise Over()
        if self.resolution and self.steps > max_steps:
            raise Over()


def candidate(cx, f):
    outer = cx.cand
    own = cx.steps + max_steps
    cx.cand = min(outer, own) if narrows and outer is not None else own
    try:
        return f()
    except Over:
        if outer is not None and cx.steps > outer:
            raise                      # the page budget is spent too
        return None
    finally:
        cx.cand = outer


def page(cx, n, want):
    """children of action a(x in 0..n where x == 5): scan until want+1 children or exhaustion."""
    found = []
    cx.charge(1)                       # Filter node
    cx.charge(1)                       # Range node
    cx.charge(2)                       # its two literals
    for x in range(n + 1):             # lazy production, outside candidate()
        cx.charge(1)                   # production of x
        cx.charge(1)                   # the Filter element charge
        keep = candidate(cx, lambda: (cx.charge(3), x == 5)[1])   # Bin(==), Local, IntLit
        if keep:
            found.append(x)
            if len(found) > want:
                break
    return found


N = 2_000_000
res = Cx(True)
try:
    page(res, N, 0)
    in_res = f"Choose stops at the first leaf, after {res.steps} steps"
except Over:
    in_res = f"StepLimit after {res.steps} steps (a rule fault)"
out = Cx(False)
if page_budget:
    out.cand = max_steps               # Cx::page
stopped = False
try:
    kids = page(out, N, 1)
except Over:
    kids, stopped = "found before the stop", True
print(f"domain 0..{N}: the search of a resolution (Choose): {in_res}")
print(f"domain 0..{N}: as a move tree page (start 0, limit 1): children {kids}, {out.steps} steps, "
      f"{'stopped by its budget' if stopped else 'no StepLimit'}")
full = 2**31 - 1
if not stopped:
    print(f"for 0..{full} the page needs about {out.steps * full // N} steps, {out.steps * full // N // max_steps} times the step limit")

defect = out.steps > 10 * max_steps and produce_outside_wrapper
if defect and step_bound_claim and warn_only:
    print("DEFECT: SPEC 1 says step and move limits bound every computation, but a page of the move tree "
          "has no bound, and the checker only warns (W0304) about such a decision")
sys.exit(1 if defect and step_bound_claim and warn_only else 0)
