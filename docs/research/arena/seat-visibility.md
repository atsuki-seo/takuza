# Arena: visibility for a set of seats

This report records the arena run for row S08 of the [gap summary](../gaps/summary.md#s08): a zone or variable that a fixed set of seats sees, such as every player but the owner, or one role. The sources are hanabi#G1 and codenames#G2. The candidates also settled row S09 (codenames#G1, teams and roles from the lobby).

| Fork | Rubric | Candidates | Judge family | Base | Grafts | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| seat-visibility | D3 fit, coverage of the source gaps, guarantees kept, size of the addition, execution model | 1 `shown to S` with the owner as subject and spectators always outside (opus), 2 `shown to S` with `owner` and spectators seeing what every seat sees (opus), 3 `hidden, shown to S` with a `lobby` condition (sonnet) | fable | 2 | From 1: one label kind `Group` with a plain join, the old visibilities as special cases of `shown to`, and the view check `E0803`. From 3: the `lobby` condition for row S09 | [Visibility for a set of seats](../../decisions/open-questions.md#visibility-for-a-set-of-seats) |

## Synthesis

- **Scores.** The judge gave candidate 2 22 points, candidate 1 21, and candidate 3 15 out of 25, and recommended candidate 2.
- **Convergence.** All three add one visibility, `shown to S`, where `S` is a list of players that reads only seats and lobby values. `S` is computed once before `setup` and never changes, so the handle rules of SPEC section 14.3 stay as they are, and the state encoding does not change. All three add per-player options inside `per player` for row S09.
- **Why candidate 2.** It removes all three gap rows without a new warning. It finds that the rewritten Hanabi clue would still raise `W0804` and adds the enum cover rule that removes it. The owner is named `owner`, which stays readable inside `where`, so a per-player zone can say `shown to players where .team == owner.team`.
- **Spectators.** A spectator sees what every seat sees. A spectator who saw a Hanabi hand could tell its owner what the hand holds. The delayed full-information stream stays the way to watch the whole table. As a side effect, a piece revealed to every seat becomes visible to spectators.
- **Grafts.** From candidate 1: the checker gets one label kind, `Group(g)`, between `Public` and `Secret`, and two different groups join to `Secret`. The atom sets of candidate 2 are more precise than any source game needs. `public` equals `shown to players`, `hidden` equals an empty set, and `owner_only` equals `shown to [owner]`. A view that reads a field of a `shown to` zone gets the existing check `E0803`. From candidate 3: a `lobby` condition that the lobby checks before the match starts, such as one spymaster per team. Without it, the lobby could start a match that cannot be played.
- **Rejected.** Candidate 3 shows spectators every Hanabi hand, and its spectator rule depends on how `S` is written.
- **Kept as alternatives.** Sets that depend on hidden roles, as in werewolf games, stay with `owner_only` and `reveal`. Proving membership from the flow context, so that a guard such as `when current.role == spymaster` is not needed, is left for later.
- **Not measured.** No candidate gives move-tree numbers. One clue is one leaf, as before.

## Decided design

The text below is candidate 2's design, which the spec change applies with the grafts above.


**Syntax.** `visibility ::= ... | "shown" "to" where_expr` in [grammar.ebnf](../../../specs/komaji/grammar.ebnf), for `zone` and `var` alike. `per_player_decl` also accepts `option_decl`. `shown` is a new contextual keyword. In a seat set, `owner` names the owner of the declaration.

```
per player:
  option role: Role = operative
  zone hand: stack of Card, shown to others(owner)
zone board: grid 5 by 5 of Card, shown to players where .role == spymaster
```

**Meaning: text for SPEC.**

- §14.1, new row. `shown to S`: a player in `S` sees every piece with every field. Every other player, the owner included, sees it as `hidden`.
- §14.1, new paragraph. `S` is the seat set. It has type `list of Player`. It may read only values that the lobby fixes: `players`, `player_count`, `.seat`, `left_of`, `right_of`, `others`, options, per-player options, enum members, literals, `owner`, and functions that read only these (`E0806`). In a per-player declaration, `owner` is the player who has the zone or variable. In a global zone, `owner` is the `owner` field of each piece, and every component in the zone needs one (`E0806`). The engine evaluates `S` once per owner when the match starts. The set never changes during the match. `reveal` still adds viewers. `owner_only` is the same as `shown to [owner]`.
- §14.2, new row. A `shown to S` variable is seen by every player in `S`. A global variable cannot read `owner` (`E0806`).
- §5.8, new paragraph (S09). An `option` declared inside `per player` has one value per seat. The lobby sets it for each seat before the match. Rules and views read it as `p.role`. It is public, and no effect changes it. The values are part of the match options (§12.3).
- §14.6, new table row. A face field of a piece in a `shown to` zone, or a `shown to` variable: allowed when the checker can prove that the deciding player is in the set.
- §14.7, replaced. A spectator sees a piece or a variable only when every seat sees it. The old wording, "a player who owns nothing", would show every Hanabi hand to a spectator. A spectator account could then tell a player their own hand. The rule also shows a piece revealed to every player, such as a covered Codenames card, which the old wording hid. Delayed full-information spectating is unchanged.
- §14.3 needs no change. The set is fixed, so whether a seat sees a piece changes only when the piece moves, its zone is shuffled, or a reveal starts or ends. Those are the cases that already renew a handle or turn a handle into an id.

**CHECKER.**

- §9.1. A label becomes `Public`, `Secret`, or `Only(A)`, where `A` is a set of atoms: `Is(t)`, "the viewer is `t`", and `In(S, o)`, "the viewer is in `S` with `owner` bound to the term `o`". `Owner(t)` is `Only{Is(t)}`. The join is the union of the atoms, with `Public` as identity and `Secret` as absorbing. `visible_to(Only(A), d)` holds when every atom is proved for `d`. For `Owner` labels this gives the old join table.
- §9.2. Facts gain two kinds. A distinct fact `t ≠ u` comes from a condition `a != b` and from a binder over `others(e)`, which gives `b ≠ canon(e)`. `Seat(i) ≠ Seat(j)` holds for `i ≠ j`. A value fact `Opt(t, o) = m` comes from `t.o == m`, where `o` is a per-player option and `m` a constant or another option read.
- §9.2, guard rule. A top-level conjunct of `when` that reads no parameter and has the label `Public` is a guard. Calls in it are inlined. Its facts hold in every domain, filter, and conjunct of the action. When a guard is false, the move set is empty whatever the hidden state, so it shows nothing. When it is true, its facts hold.
- §9.4. The elements of a `shown to` zone are `Public`. A face field or variable field read from it has `face_label = Only{In(S, o)}`, where `o` is the owner term of the origin, or `FieldOf(canon(x), owner)` for a global zone. A `shown to` variable `p.v` has `Only{In(S, canon(p))}`. A per-player option read is `Public`. §9.6 `ans(S)` is `Public` for a `shown to` zone.
- New §9.x, membership. `member(d, S, o)` is three-valued and is proved only on `True`. `players` is `True`. `others(e)` is `True` on a fact `d ≠ canon(e)` and `False` on `d ≡ canon(e)`. A list literal is the `or` of `d ≡ e`. `S where P` is `member(d, S) and P` with the subject `d`. A call is inlined. `owner` is replaced by `o`. In `P`, `.o == m` uses value facts, `.seat` compares when the term is `Seat(i)`, and `and`, `or`, `not` follow three-valued logic. Anything else is `Unknown`.
- §9.7 label text: "`p.hand` is shown to `others(owner)`, and `current` may be its owner".
- §9.9, enum cover. A domain `x in D where any(S, .f == x)`, where `S` does not read `x` and `D` lists every value of the type of `f` (`EnumAll` of an enum field, or the literal range of a range field), is nonempty exactly when `S` is nonempty. In `no_move`, a later parameter with such a domain contributes `elems(earlier domains) ⊔ label(S.count)` instead of its domain label. Without it the Hanabi rewrite would warn `W0804` at its `turns` node.
- New `E0806`: "A `shown to` set reads something that the lobby does not fix, reads `owner` where the declaration has no owner, or is not a list of players."

**SEMANTICS.**

- §11.2. `sees` gains `ShownTo(k) => seat_sets[k][owner_index].contains(v)` for a seat. For `Viewer::Spectator`, `sees` is true when it is true for every seat. Reveals are checked first, as now.
- `init` computes `seat_sets` after it reads the options and before the variable initializers. It evaluates each set once per owner seat, or once for a global variable, with `owner` bound. The steps count toward `init`, and a fault stops the match before it starts (SPEC §5.5).
- `seat_sets` follow from the IR and the options, so they are not part of `State`. The canonical bytes, the state hash, the handle and token messages, and every vector stay the same. A per-player option takes one entry in `State.options`: a `Map` from `Player` to its value. A game without one encodes as before.
- §11.4. A `shown to` variable slot goes to every seat in its set, and to spectators when the set holds every seat. The spectator stream stays shared, because the spectator rule does not depend on the spectator.
- contracts.md §1 and §4. `init(ir, options, seed)` and the stored match header receive a value per seat for each per-player option. The lobby asks for them. Checking that each team has one spymaster stays with S09.

