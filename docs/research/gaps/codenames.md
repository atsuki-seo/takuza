# Codenames

Codenames is a word game for two teams, red and blue. Twenty-five word cards lie in a 5 by 5 grid. A key card, which only the two spymasters see, marks each word as a red agent, a blue agent, a bystander, or the assassin. The starting team has nine agents and the other team eight. On a team's turn, its spymaster gives a clue of one word and one number, and the team's operatives touch words one at a time. A word of their own color lets them go on, up to the number plus one. Any other word ends the turn, and the assassin loses the game at once. A team wins when all its agents are uncovered, by either team. [codenames.kmj](../../../examples/codenames.kmj) writes the game for 4 to 8 players. It shortens four rules. The clue word comes from a fixed list of 16 themes, as decision D3 requires. The clues "0" and "unlimited" are one choice, `0`, which allows 25 guesses. Only one operative per team guesses ([G3](#gaps)). The optional sand timer and the two- and three-player variants are left out.

<a id="gaps"></a>

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | Teams and roles that the players choose in the lobby | spec-change | common-and-finite | None after draft 0.3. | Per-player options that the lobby sets for each seat, declared inside `per player`, read as `p.team` and `p.role`, with a lobby check that each team has one spymaster. | `option team: Team`, `option role: Role`, `lobby all(` | [S09](summary.md#s09) |
| G2 | A key that one role sees and the other role does not | spec-change | common-and-finite | None after draft 0.3. | A zone visibility that names a fixed group of seats, `shown to P`, where `P` is a condition over the player that reads only seats and per-player options. The checker labels face fields in the zone with that group. `reveal` still adds viewers. | `shown to players where .role == spymaster` | [S08](summary.md#s08) |
| G3 | Operatives decide together, and any of them may touch a word | spec-change | common-and-finite | Only `guesser_of(t)`, the first operative of the team in seat order, plays the guessing turn. The other operatives cannot act. | A `turns` clause `shared by S` that lets every player of `S` make the moves of the turn. `current` stays the turn owner, and the engine takes the first move with a fresh sequence number. Draft 0.3 lets one player move for the team and adds no shared turn. | rule-only | [S03](summary.md#s03) |
| G4 | A turn for one named player | spec-change | common-and-finite | None after draft 0.3. | A flow node `turn of E:` that gives one turn to player `E`, with the `allow` and `actions` items of `turns`. | `turn spymaster_of(active):`, `turn guesser_of(active):` | [S02](summary.md#s02) |
| G5 | Showing an enum value or a text on the table | built-in | common-and-finite | None after draft 0.3. | A built-in part `Text`, with one positional `display` prop and a `color` prop. | `Text(` | [S25](summary.md#s25) |
| G6 | A free-text clue word and table talk | out-of-scope | free-text | The clue word is one member of the enum `Clue`. The rule that a clue must not be a word on the board is dropped, because `Clue` and `Word` share no member. Players talk outside the engine. | None. Decision D3 keeps free text out of the language. | - | [S28](summary.md#s28) |
| G7 | A clue as a word from a fixed set and a number | covered | - |  |  |  | [S32](summary.md#s32) |
| G8 | Up to the number plus one guesses, at least one guess, and a voluntary stop | covered | - |  |  |  | [S31](summary.md#s31) |
| G9 | A team wins when all its agents are uncovered, and loses at once on the assassin | covered | - |  |  |  | [S33](summary.md#s33) |
| G10 | A random key and word layout, with the starting team taken from the key | covered | - |  |  |  | [S34](summary.md#s34) |

The covered rows use these constructs. G7 is `give_clue(word in Clue, number in 0..9)`, whose domains are an enum and a range, so the generated prompt offers 160 moves as buttons. G8 is a turn without `actions:`, with `when guesses_left > 0` on `guess`, `when guessed > 0` on `end_guessing`, and `end turn` in the effects. G9 is one clause, `end when over(): winner players where won(.team)`, with the counts in the public map `found` and the public map `hit_assassin`. G10 is `random 1 from Team`, `random 25 from Word`, a shuffled `hidden` deck, and `draw 1 from deck to c` for each cell.

## Hand trace

The trace uses four players. In the lobby, seat 0 chose red and spymaster, seat 1 blue and spymaster, seat 2 red and operative, and seat 3 blue and operative. Both `lobby` conditions hold, so the match starts ([SPEC 5.8](../../../specs/komaji/SPEC.md#58-options)). Setup drew red as `starter`.

### Setup: the key reaches the spymasters only (G2)

Before the variable initializers, the engine evaluates the seat set of `board`, `players where .role == spymaster`, once. It reads only per-player options, so it is `[seat 0, seat 1]` for the whole match ([SPEC 14.1](../../../specs/komaji/SPEC.md#141-zone-visibility)). Setup creates 25 cards in the `hidden` stack `deck`, shuffles it, and draws one card onto each cell of `board`. Each draw moves a piece from a `hidden` container to a `shown to` cell, so `relocate` keeps the reveal set and adds the seats that saw the card in `deck`, which are none ([SEMANTICS 5.4](../../../specs/komaji/SEMANTICS.md#54-moving-a-piece)).

In the projection, `sees` returns true for seats 0 and 1 through the seat set, and false for seats 2 and 3 ([SEMANTICS 11.2](../../../specs/komaji/SEMANTICS.md#112-visibility-of-a-piece)). So the spymasters see each card as an id with `kind`, and the operatives see a handle with the public fields `word` and `covered` ([SPEC 14.3](../../../specs/komaji/SPEC.md#143-piece-identity-in-projections)). Setup raises no `revealed` event. A spectator sees only the words, because two seats do not see the kinds ([SPEC 14.7](../../../specs/komaji/SPEC.md#147-spectators)). The state matches the rule.

The static view now matches it too. `.kind` on a card of `board` has the label `Group(players where .role == spymaster)` ([CHECKER 9.4](../../../specs/komaji/CHECKER.md#94-read-labels)). The example has no option that reads it. A spymaster option such as `number in 0..count(board.pieces, .kind == agent(active))` would pass the option rule with a guard `when current.role == spymaster`, whose value fact proves that `current` is in the set ([CHECKER 9.1](../../../specs/komaji/CHECKER.md#91-labels), [CHECKER 9.2](../../../specs/komaji/CHECKER.md#92-player-terms)).

### Move 1: the red spymaster gives the clue "Water, 2" (G4)

`repeat until over()` evaluates `over()` with no current player. All counts are 0, so the body starts ([SEMANTICS 7.3](../../../specs/komaji/SEMANTICS.md#73-container-nodes)). In `phase clue`, `turn spymaster_of(active)` evaluates its player with no current player, which gives seat 0 ([SPEC 8.2](../../../specs/komaji/SPEC.md#82-turn-order)). The expression reads `active` and per-player options, which are public, so the flow position shows nothing hidden ([CHECKER 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)). The `Single` frame starts the turn, `turn_number` becomes 1, and `actions: 1` sets the limit ([SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). The move tree has one action, `give_clue`, with 16 words times 10 numbers ([SPEC 13.1](../../../specs/komaji/SPEC.md#131-the-move-tree), [SPEC 13.2](../../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite)). Its options read nothing hidden, so it has no `E0802`.

The move `act(give_clue, [water, 2])` sets `clue_word` to `water`, `clue_number` to 2, `guesses_left` to 3, and `guessed` to 0. At stage `Done`, the end check finds `over()` false. The limit is reached, so the turn ends, `turn_end` is raised, and the end check at `Ended` finds nothing. The `Single` frame pops. The view shows "Clue: Water, 2" in a `Text` part, because `{clue_word}` interpolates the label of the member in an optional ([SPEC 3.6](../../../specs/komaji/SPEC.md#36-literals)). The state matches the rule: the clue is public, and red may make three guesses.

### Move 2: the red operative touches a red agent, then a bystander

In `phase guessing`, `turn guesser_of(active)` gives seat 2 a turn without a limit. The legal moves are `guess` on each of the 25 handles, because none is covered and `guesses_left` is 3. `end_guessing` is not legal, because `guessed` is 0. Every read is public: the elements of a `shown to` zone, the public variable field `covered`, and two public variables ([CHECKER 9.4](../../../specs/komaji/CHECKER.md#94-read-labels)).

Seat 2 taps the handle of "Ocean". The body sets `covered`, reveals the card to every player, sets `guessed` to 1 and `guesses_left` to 2, and reads `kind`, which is `red_agent`. That equals `agent(red)`, so `found[red]` becomes 1, and no `end turn` runs. The card flips face up for seats 2 and 3, since their handle turns into an id ([SPEC 15.8](../../../specs/komaji/SPEC.md#158-automatic-animation)). The end check finds `won(red)` false, and the turn continues at step 3 of [SPEC 8.3](../../../specs/komaji/SPEC.md#83-turns). `end_guessing` is now legal.

Seat 2 then taps "Piano", a bystander. The `else` branch runs. `kind` is not `agent(blue)`, so `found` does not change, and `end turn` ends the turn after the body. The `Single` frame pops. The flow `do` sets `active` to blue, and the end check after it finds nothing ([SEMANTICS 7.4](../../../specs/komaji/SEMANTICS.md#74-do)). The state matches the rule.

The `end turn` statements of `guess` sit under conditions on `card.kind`, which has a `Group` label. The `reveal card to players` before them makes `know(card)` public, so the checker gives no `W0804` ([CHECKER 9.6](../../../specs/komaji/CHECKER.md#96-knowledge-in-effect-bodies), [CHECKER 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)).

The trace disagrees with the rule in one place, which [G3](#gaps) records. Seat 2 alone chose both words. In the game, every red operative may touch a word.

### Move 3: the blue operative touches the assassin, and red wins

After the blue spymaster's clue, seat 3 guesses the card whose `kind` is `assassin`. The body sets `hit_assassin[blue]` to true and runs `end turn`. The `Single` frame reaches stage `Done` and runs the end check before `turn_end` ([SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns), [SEMANTICS 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). `over()` is true, because `won(red)` reads `hit_assassin[rival(red)]`, which is `hit_assassin[blue]`. The outcome `winner players where won(.team)` evaluates to seats 0 and 2. Seats 1 and 3 lose ([SPEC 11](../../../specs/komaji/SPEC.md#11-end-conditions)). The state matches the rule.

The same clause covers the other end. When any guess makes `found[t]` equal `goal(t)`, team `t` wins, also when the other team uncovered the last agent. `repeat until over()` and the clause share the condition `over()`, so [CHECKER 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701) finds a matching clause and gives no `W0701`.

### Findings on the specification

- Fixed in draft 0.3: an `end turn` under a hidden condition is an observable fact. [CHECKER 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804) now lists it as fact 6. The example reveals the card first, so the checker gives no `W0804`. Without the `reveal` line it would warn at each `end turn` of `guess`.
- Fixed in draft 0.3: [CHECKER 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701) splits a `repeat until` condition into its top-level disjuncts, so one clause for `A` and another for `B` cover `A or B`. The example still uses one clause.
- Fixed in draft 0.3: [SPEC 3.6](../../../specs/komaji/SPEC.md#36-literals) lets `{expr}` interpolate an optional, and `none` interpolates as nothing. The view interpolates `clue_word`, of type `Clue?`, inside an `if clue_word != none` node, which still does not narrow a variable ([CHECKER 4.7](../../../specs/komaji/CHECKER.md#47-narrowing)). The `if` now only hides the text before the first clue.
