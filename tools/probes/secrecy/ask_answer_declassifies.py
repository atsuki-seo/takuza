#!/usr/bin/env python3
"""Probe: an ask answer publishes a hidden scalar collection (SPEC 7.1, 14.5, 14.2; CHECKER 9.4, 9.6, 9.7, 9.9).

Scenario. Each player owns `var codes: list of int, owner_only`. A rule runs
`ask current: pick order from current.codes`, or a forced `pick 1` from a list
that holds one hidden value. The probe applies the spec rules to this ask:
option rule (E0802), W0804 fact 1, and the projection of the answer record.

Exit 1 when the spec rules accept the ask and still send the owner_only values to
another viewer. Exit 0 when a rule in the spec stops the leak.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = (ROOT / "specs/komaji/SPEC.md").read_text()
CHECKER = (ROOT / "specs/komaji/CHECKER.md").read_text()
SEM = (ROOT / "specs/komaji/SEMANTICS.md").read_text()


def has(text, pattern):
    return re.search(pattern, text, re.S) is not None


# Rules read from the documents. Each one is False when the sentence is gone or changed.
rules = {
    "owner_only variable read has label Owner(canon(p))": has(
        CHECKER, r"\| `PlayerVar\(p, v\)` for an `owner_only` variable `v` \| `Owner\(canon\(p\)\)` \|"),
    "ans(S) is Public for enum, integer, boolean, player elements": has(
        CHECKER, r"`ans\(S\)` is `Public` when the elements of `S` are enum members, integers, booleans, or players"),
    "answer value label is ans(S) alone, not joined with label(S)": has(
        CHECKER, r"`let x = ask P: pick \.\.\. from S` \| `val\(x\)` is the label of the answer as the other players receive it: `ans\(S\)`"),
    "W(ask) joins base, path and label(P) only": has(
        CHECKER, r"W\(ask\) = base\(body\) ⊔ path\(ask\) ⊔ label\(P\)"),
    "E0802 tests the options against the deciding player only": has(
        CHECKER, r"Label::Owner\(t\) => same_player\(t, d\)"),
    "every viewer gets the answer record with scalars as themselves": has(
        SPEC, r"Every viewer receives the record of an answer\. Each chosen element is projected for that viewer: an enum member, a number, or a player as itself"),
    "SEMANTICS projects Answer to All, scalar as itself": has(
        SEM, r"\| `Answer` with `auto: false` \| All \| The player and the choice, with each chosen element projected for the viewer: an enum member, a number, or a player as itself"),
    "pick order answers with every element of S": has(
        SPEC, r"The answer holds each element of `S` once"),
    "a forced single answer is still asked unless options are public": has(
        SPEC, r"Otherwise the engine asks even when one answer is possible"),
}
for k, v in rules.items():
    print(f"  rule {'found  ' if v else 'MISSING'}: {k}")
if not all(rules.values()):
    print("a rule this probe depends on changed; the finding no longer applies as written")
    sys.exit(0)

# Tiny model of the checker for this one ask.
ALICE, BOB = 0, 1
hidden_codes = {ALICE: [3, 7, 1], BOB: [9, 2, 5]}


def label_of_options(decider):
    # elements of `current.codes`: reads PlayerVar(current, codes), owner_only
    return ("Owner", decider)


def visible_to(label, d):
    kind, who = label
    return kind == "Public" or (kind == "Owner" and who == d)


# CHECKER 9.7 may require Public options for an ask whose answer every viewer receives as itself.
scalar_rule = has(CHECKER, r"For such an ask, the checker also requires `Public` for `vals\(S\)`")
print(f"  rule {'found  ' if scalar_rule else 'absent '}: a scalar ask needs Public values (CHECKER 9.7)")
def e0802(decider):
    if scalar_rule:
        return label_of_options(decider)[0] != "Public"
    return not visible_to(label_of_options(decider), decider)


def w0804_fact1():
    base, path, asked = "Public", "Public", "Public"  # action body, no condition, `current`
    return not all(x == "Public" for x in (base, path, asked))


def answer_record_for(viewer, asker, picked):
    # SPEC 14.5 and SEMANTICS 11.5: numbers reach every viewer as themselves.
    return {"player": asker, "choice": list(picked)}


cases = []
# Case 1: pick order from the whole list. The answer holds each element once.
picked = sorted(hidden_codes[ALICE], reverse=True)
cases.append(("pick order from current.codes", picked, hidden_codes[ALICE]))
# Case 2: forced pick 1 from a one-element list that holds a hidden value.
pin = [hidden_codes[ALICE][0]]
cases.append(("pick 1 from [current.codes[0]]", pin, pin))

defect = False
for name, picked, secret in cases:
    d_err = e0802(ALICE)
    d_warn = w0804_fact1()
    rec = answer_record_for(BOB, ALICE, picked)
    leaked = sorted(set(rec["choice"]) & set(secret))
    print(f"case: ask current: {name}")
    print(f"  E0802 on options: {d_err}; W0804 on ask: {d_warn}")
    print(f"  Bob receives {rec}; Alice's owner_only values in it: {leaked}")
    if not d_err and not d_warn and leaked:
        defect = True

if defect:
    print("DEFECT: the checker accepts the ask and the projection sends owner_only values to Bob.")
    print("Intent (SPEC 14.2): an owner_only variable reaches its owner only.")
    sys.exit(1)
print("no defect found")
sys.exit(0)
