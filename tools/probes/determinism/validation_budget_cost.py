"""Probe: validation in apply charges more than the search and the move tree, and the
spec never defines the predicate that decides whether a StepLimit in validation is an
illegal move or a match fault.

Spec parts read: SEMANTICS.md 4.2 (charges), 4.4 (values), 8.2 (candidate, candidate
budgets), 8.4 (check_args, answers), 9.2 (apply), SPEC.md 13.2 and 18.
Exit 1 when a move that the move tree lists cannot be accepted by apply, or when the
outcome of an over-budget validation is not defined by the documents.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SEM = (ROOT / "specs/komaji/SEMANTICS.md").read_text(encoding="utf-8")
SPEC = (ROOT / "specs/komaji/SPEC.md").read_text(encoding="utf-8")
ALL = "\n".join((ROOT / "specs/komaji" / n).read_text(encoding="utf-8")
                for n in ("SEMANTICS.md", "SPEC.md", "CHECKER.md", "ir-schema.md"))


def need(pattern, text, what):
    m = re.search(pattern, text, re.S)
    if not m:
        print(f"probe cannot find the spec text for: {what}")
        sys.exit(2)
    return m


# --- facts read from the documents -------------------------------------------------
max_steps = int(need(r"Steps per resolution \| ([\d,]+) \|", SPEC, "step limit").group(1).replace(",", ""))
budget_from_now = ("cx.candidate_limit.replace(cx.steps + cx.max_steps)" in SEM
                   or "cx.candidate_limit.replace(narrow(cx.candidate_limit, cx.steps + cx.max_steps))" in SEM)
err_rule = "Err(StepLimit) if cx.resolution_spent() => Err(StepLimit)" in SEM
apply_says_illegal = "every candidate fault, StepLimit included, makes the move illegal" in SEM
validation_in_resolution = "It runs inside `apply` and charges its steps to the resolution." in SEM
contains_charges = "`contains_charging` compares `v` with each element in order, charges 1 per comparison" in SEM
order_charges = bool(re.search(r"For `Count::Order`.*?charges 1 per comparison", SEM, re.S))
tree_listing = "A child is listed only when the canonical search below it finds a leaf" in SEM
tree_free = "It changes nothing and charges nothing to any resolution." in SEM
no_stop_claim = "So a player cannot stop a match by sending a move whose check would fault." in SPEC

# resolution_spent is called in 8.2. Look for any definition in the documents.
uses = len(re.findall(r"resolution_spent", ALL))
defined = bool(re.search(r"fn resolution_spent|`resolution_spent\(?\)?`\s+(is|means|holds|returns)", ALL))
print(f"step limit {max_steps}; resolution_spent appears {uses} time(s); defined: {defined}")

# --- a small model of the charges, with the table rows checked in the text --------------
need(r"\| `Range` \| The number of integers in the result\. \|", SEM, "Range element charge")
need(r"\| `values\(S, f\)` \| The `List` of `f` for each element, in order\. \| `S\.count` \|", SEM, "values visits")
need(r"1 step each time the evaluator starts an expression node", SEM, "node charge")


class Over(Exception):
    pass


class Cx:
    def __init__(self, in_resolution_flag):
        self.steps = 0
        self.max = max_steps
        self.cand = None
        self.flag = in_resolution_flag  # reading B of resolution_spent

    def charge(self, n):
        self.steps += n
        if self.cand is not None and self.steps > self.cand:
            raise Over()
        if self.steps > self.max and self.resolution_limit_applies:
            raise Over()

    resolution_limit_applies = True


def spent(cx, reading):
    # reading A: the resolution's own counter is past its limit
    if reading == "A":
        return cx.steps > cx.max
    # reading B: validation is outside the resolution, so the answer is false there
    return False


def candidate(cx, reading, f):
    outer = cx.cand
    cx.cand = cx.steps + cx.max if budget_from_now else None
    try:
        return ("ok", f())
    except Over:
        if err_rule and spent(cx, reading):
            return ("fault", None)
        return ("illegal", None)
    finally:
        cx.cand = outer


def domain_cost(n):
    # x in values(0..n-1, it): BCall 1, Range 1 + 2 literals + n, visits n, lambda body n
    return 1 + (1 + 2 + n) + n + n


def tree_lists(n):
    cx = Cx(False)
    cx.resolution_limit_applies = False  # tree pages run outside every resolution
    r = candidate(cx, "B", lambda: cx.charge(domain_cost(n)))
    return r[0] == "ok"


def validate(n, pos, reading):
    cx = Cx(False)

    def check():
        cx.charge(domain_cost(n))
        if contains_charges:
            cx.charge(pos + 1)
    return candidate(cx, reading, check)[0]


N = 30000
listed = tree_lists(N) if tree_listing and tree_free else False
print(f"domain values(0..{N - 1}, it): tree lists {N if listed else 0} moves; search cost {domain_cost(N)} <= {max_steps}")
bad = {"A": 0, "B": 0}
first_bad = {}
for pos in range(N):
    for rd in "AB":
        out = validate(N, pos, rd)
        if out != "ok":
            bad[rd] += 1
            first_bad.setdefault(rd, (pos, out))
print(f"listed moves that apply does not accept: reading A (resolution_spent = steps > limit): {bad['A']}, first {first_bad.get('A')}")
print(f"                                           reading B (validation outside the resolution): {bad['B']}, first {first_bad.get('B')}")

# pick order: the answer in reverse option order costs m(m+1)/2 comparisons
m = 1
while order_charges and m * (m + 1) // 2 <= max_steps:
    m += 1
print(f"pick order: the reversed answer to {m} options costs {m * (m + 1) // 2} comparisons > {max_steps}; the timeout answer costs {m}")

defect = False
if listed and (bad["A"] or bad["B"]):
    defect = True
    print("DEFECT 1: the move tree lists moves that validation rejects or faults on (SPEC 13.1: every listed move leads to a legal move)")
if apply_says_illegal and err_rule and not defined and first_bad.get("A", (0, ""))[1] != first_bad.get("B", (0, ""))[1]:
    defect = True
    print("DEFECT 2: resolution_spent() is undefined. Reading A makes a player's legal move end the match with StepLimit; "
          "reading B makes it Reject(Illegal). SPEC 13.2 and SEMANTICS 9.2 say a player cannot stop a match this way")
if order_charges and m < 10000:
    defect = True
    print("DEFECT 3: a legal pick order answer can cost more than the step limit to validate")
sys.exit(1 if defect else 0)
