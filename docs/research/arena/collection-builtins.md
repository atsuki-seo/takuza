# Arena: collection built-ins

This report records the arena run for row S15 of the [gap summary](../gaps/summary.md#s15): built-ins that build and fold collections. The sources are chess#G6, holdem#G6, holdem#G8, holdem#G9, holdem#G11, and mahjong_calls#G4.

| Fork | Rubric | Candidates | Judge family | Base | Grafts | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| collection-builtins | D3 fit, coverage of the source gaps, guarantees kept, size of the addition, execution model | 1 `values`, `concat`, `reduce` with an implicit `acc`, several sort keys (opus), 2 `values`, `distinct`, `concat`, `reduce` with `init as a`, several sort keys (opus), 3 `values`, `distinct`, `concat`, `top_by`, `fold` with `init as a`, list keys (sonnet) | fable | 2 | From 1: the accumulator of `reduce` is a scalar or an optional scalar, the interval and label rules of `reduce`, and `concat` with two or more arguments. From 3: list keys and `top_by` recorded as an alternative | [Collection built-ins](../../decisions/open-questions.md#collection-built-ins) |

## Synthesis

- **Scores.** The judge gave candidates 1 and 2 21 points each and candidate 3 17 out of 25, and recommended candidate 2.
- **Convergence.** All three add `values(S, f)` and `concat`, and a fold. None adds a keyword, a grammar rule, or an IR node. All three drop `seats_from(p)`, because `concat([p], others(p))` gives the same list.
- **Why candidate 2.** `reduce(S, init as a, f)` names the accumulator with the existing `as` form, so no game loses the name `acc`, and a nested fold can read the outer accumulator. `distinct(S)` removes holdem#G6 directly. Its rewrite of mahjong_calls keeps the original rule that a player who just called cannot win by self-draw.
- **The name.** `fold` is not used, because holdem.kmj declares `action fold`, and a built-in name would make that declaration `E0103`.
- **Grafts.** From candidate 1: the accumulator may be a `bool`, an `int` or a range, an enum, a `Player`, a piece, a cell, or an optional of these, never a collection. So `values` and `concat` stay the only list builders, and every list bound stays finite. The interval of `reduce` is the hull of the intervals of `init` and `f` with the accumulator at TOP. Its label is a fixpoint from the label of `init`, in at most three rounds. `concat` takes two or more arguments.
- **Rejected.** `top_by` and list-valued sort keys from candidate 3 would remove the base-15 packing of holdem#G9. They add the notion of an order on lists, which only the poker hand needs. The open-questions entry keeps them as the alternative. Several sort keys on `max_by`, `min_by`, and `sort_by`, as in candidates 1 and 2, cover the kickers.
- **Left to row S12.** `let` lines inside a `fn` body remove the long helper functions that all three rewrites still need.

## Decided design

The text below is candidate 2's design, which the spec change applies with the grafts above.


Four built-in functions and several keys for three existing ones. No grammar change, no keyword, no built-in value name, and no error code.

**Syntax.** Every new form is a call that the current `postfix` rule parses. The accumulator of `reduce` is named with `as` on the start value, which `arg ::= expr [ "as" name ]` already accepts.

**SPEC section 6.5, proposed rows.**

| Function | Returns | Meaning |
| --- | --- | --- |
| `values(S, f)` | `list of R` | The value of `f` for each element, in the order of `S`. |
| `distinct(S)` | `set of T` | The elements of `S` without repeats, in order of first appearance. `T` must be a type that `==` compares. |
| `concat(a, b)` | `list of T` | The elements of `a`, then the elements of `b`. |
| `reduce(S, init as a, f)` | the type of `init` | `a` starts as `init`. For each element of `S` in order, `f` is evaluated and its value becomes `a`. The result is the last `a`, or `init` when `S` is empty. |
| `max_by(S, f1, f2, ...)`, `min_by(...)` | `T` | The first element with the largest or smallest keys. Keys compare as `rank by` does: the first key, then each next key breaks ties. |
| `sort_by(S, f1, f2, ...)` | `list of T` | `S` sorted by the keys ascending. The sort is stable. |

**SPEC section 6.3, proposed changes.** Rule 2 adds: "The start value of `reduce` is evaluated once, in the enclosing scope." Rule 5 adds: "`init as a` names the accumulator of `reduce`. The name is required. It is a local name inside the last argument only." `E0206` in section 17 and CHECKER section 12 becomes: "`as` is written outside the collection argument of a built-in with per-element arguments and outside the start value of `reduce`, or the start value of `reduce` has no `as`."

**CHECKER.**

- Section 2.5 adds `values`, `distinct`, `concat`, and `reduce` to the function row.
- Section 3.1: `values` has a lambda at argument 2. `max_by`, `min_by`, and `sort_by` have lambdas at arguments 2 and later, all over one binder. `reduce` lowers argument 2 in the current environment and argument 3 as a lambda whose subject is the element and whose `acc` binder takes the `as` name. `E0110` keeps nested accumulators apart.
- Section 4.6 signatures, with `A` the type of the expectation when the call has one, and the inferred type of `init` otherwise:

```text
values(S: Coll<T>, f: Fn(T) -> R) -> List(R)
distinct(S: Coll<T>) -> Set(T)                     // T an equality type
concat(a: Coll<T>, b: Coll<U>) -> List(join(T, U))
reduce(S: Coll<T>, init: A, f: Fn(T, A) -> A) -> A
max_by(S: Coll<T>, k1: Fn(T) -> Int, ...) -> T     // min_by too. sort_by returns List(T)
```

- `f` of `reduce` is not a range entry, so a range-typed `A` needs a step that already has that type (SPEC section 4.9). An `init` of `[]` needs an expectation, as today.
- Section 5.2 needs no new rule. `reduce` visits each element of a finite collection once, and its step is one expression.
- Section 8.1: the elements of `values(S, f)` have the interval of `f`. `concat` has the hull of both sources, and `distinct` the interval of its source. `reduce` and its accumulator have the interval of the type `A`: `TOP` for `int`, `[a, b]` for `a..b`. So stage 9 needs no fixpoint.
- Section 8.4: `bound(values(S, _)) = bound(distinct(S)) = bound(S)`. `bound(concat(a, b)) = bound(a) + bound(b)`. A `reduce` of collection type is `Unbounded`, as a list variable is.
- Section 9 needs no new rule. The reads of every argument propagate as for other built-ins, and the accumulator carries the join of `init` and the step.

**SEMANTICS section 4.4.** Steps follow the existing rule: one visit per element.

| Function | Visits |
| --- | --- |
| `values(S, f)` | `S.count` |
| `distinct(S)` | `S.count`, as `ToSet` charges, so an engine that hashes and one that scans agree |
| `concat(a, b)` | `a.count + b.count` |
| `reduce(S, init, f)` | `S.count`. Order: `S`, then `init`, then per element push the element and accumulator bindings, evaluate `f`, and pop. |
| `max_by`, `min_by`, `sort_by` | `S.count`. Each visit evaluates every key in order. Comparisons are free, as today. |

A `reduce` that grows a list with `concat` pays for every copied element, so its cost is quadratic and the step limit bounds it. **State encoding** does not change. The results are existing value kinds, the state gains no field, and the vectors stay as they are.

**Properties.** Enumeration: every result has a finite bound, so it can be an action domain and `W0304` stays computable. Determinism: every order is fixed. Termination: no loop or recursion is added. Hidden information: no new kind of read, so `E0802` sees through lambdas as today. Ask: expressions never suspend.

