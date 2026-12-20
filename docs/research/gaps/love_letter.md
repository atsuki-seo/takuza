# Love Letter

Love Letter is a card game for 2 to 4 players by Seiji Kanai. The example follows the classic 16-card deck: five Guards, two each of Priest, Baron, Handmaid, and Prince, and one each of King, Countess, and Princess. Each round, one card is set aside face down, and in a 2-player game three more are set aside face up. Each player holds one card, draws a second at the start of the turn, and plays one of the two. Most cards target another player, and the Guard names a card that the target may hold. A player who is knocked out of the round takes no more turns. The round ends when one player remains or the deck is empty, and the highest card wins a token. The first player to reach 7, 5, or 4 tokens, for 2, 3, or 4 players, wins. A tie on the highest card goes to the larger total of discarded cards, as in the classic rules. If that total also ties, every tied player gets a token, as in the 2019 edition. The example writes the whole game with no rule left out.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | Knocked out for the rest of the round | covered | - | None. A public `var out` per player, `skip when .out` on the `turns` node, and `until count(players, not .out) <= 1`. `deal_round` clears `out` for the next round. |  | - | [S31](summary.md#s31) |
| G2 | Targeted effects, with Handmaid protection | covered | - | None. The card moves to the public `discards` first, then an `ask` over `targets(c.rank)` picks the target. The ask is skipped when no player can be chosen. A Prince with only its player as a target gets the automatic answer. Protection is a public `var protected` that `on turn_start` clears. |  | - | [S32](summary.md#s32) |
| G3 | Guessing a hidden card (Guard) | covered | - | None. `ask current: pick 1 from Rank where it != guard`, then the effect compares the answer with the target's hidden card. |  | - | [S30](summary.md#s30) |
| G4 | A private look and a private comparison (Priest, Baron) | covered | - | None. `reveal t.hand to current`, and for the Baron also `reveal current.hand to t`, before the comparison in the effect. |  | - | [S30](summary.md#s30) |
| G5 | A forced discard (Countess) | covered | - | None. The domain of `play` is `may_play(c)`, which the cover lemma accepts, so the checker proves that the `turns` node always has a move. |  | - | [S32](summary.md#s32) |
| G6 | Rounds until a token goal, and the round winner starts | covered | - | None. `repeat until` with three phases, an `end when` clause equal to the loop condition, an `if` expression for the goal by player count, and `var starter`. |  | - | [S31](summary.md#s31) |
| G7 | A card with no effect in a dispatch on its rank | spec-change | common-and-finite | A block needs at least one statement, so a `match` on `Rank` cannot give the Countess, or the cards that `resolve_card` never receives, an empty case. `play` and `resolve_card` use `if` and `elif` chains instead, which lose the exhaustiveness check `E0203`. | An empty statement that may stand alone in a block, so a `match` case can say that a member does nothing. | `pass` | [S13](summary.md#s13) |
| G8 | What a player knows about a card that moves between hidden hands (King) | spec-change | common-and-finite | After the trade, `reveal given to current` and `reveal taken to t` restore what the two traders know. A third player who saw one of the cards with a Priest loses that knowledge, because the move clears the reveal set. | A move from one `hidden` or `owner_only` container to another keeps every player who saw the piece's face just before the move in its reveal set. A shuffle still clears it. | - | [S14](summary.md#s14) |
| G9 | Choosing a target player on the table | built-in | common-and-finite | The options of `play.target` are players, and a player is not an element, so they appear as buttons in the `Prompt`. A player cannot tap an opponent's area to choose them. | `PlayerArea` displays its player as an element, so the options of an ask over players become live on each player's area without a binding. | - | [S25](summary.md#s25) |

## Hand trace

No engine exists, so the moves below follow the game file through the specs by hand. Alice, Bob, and Carol play, in that seat order, so the goal is 5 tokens.

### Alice plays a Guard and knocks Bob out

Alice holds a Guard and a Priest after her draw. Bob holds a Priest. Carol played a Handmaid on her last turn, so `Carol.protected` is true.

1. The `turns` node is at Alice's position. Its `until` is false, because the deck has cards and three players are in, and her `skip when .out` is false ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). `turn_start(Alice)` runs the trigger, which clears `Alice.protected` and draws her second card. The queue drains before the decision ([SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)).
2. `may_play` holds for both cards, because Alice holds no Countess. The cover lemma matches `c.rank == countess` against `not any(current.hand, .rank == countess)`, so `NoMove(play)` is `Empty(current.hand)`, and the node has no `W0804` ([CHECKER section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)).
3. Alice plays the Guard. `move c to current.discards` puts it in a public stack, so `know(c)` becomes `Public` ([CHECKER section 9.6](../../../specs/komaji/CHECKER.md#96-knowledge-in-effect-bodies)). The branches on `c.rank` that follow are public, and the asks behind them get no `W0804`.
4. `targets(guard)` is `others(Alice) where not .out and not .protected`, which is `[Bob]`. The option set reads only public variables, so the ask has `public_options` ([CHECKER section 9.8](../../../specs/komaji/CHECKER.md#98-public-options)). It has exactly one answer, so the engine answers it without asking ([SEMANTICS section 5.5](../../../specs/komaji/SEMANTICS.md#55-asks)). The rules agree: Alice must target Bob.
5. `resolve_card(guard, Bob)` asks `resolve_card.guess` with seven options, every rank except the Guard. Alice answers `priest`. Every viewer receives the answer as the enum member itself ([SPEC section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)), as when a player names a card aloud.
6. `first(Bob.hand).rank == priest` holds, so `eliminate(Bob)` sets `Bob.out` and moves his Priest to his public `discards`. The action finishes, and `actions: 1` ends the turn.
7. At Bob's position, `skip when .out` is true, so Bob gets no turn and Carol plays next ([SPEC section 8.2](../../../specs/komaji/SPEC.md#82-turn-order)).

The state: Bob is out for the round with a Priest and the earlier cards in his discards, and Alice holds her Priest. This matches the rules.

### The deck runs out and the game ends

Alice has 4 tokens. Carol's draw at the start of her turn took the last card of the deck. Bob is out.

1. Carol plays a card, and her turn ends. At Alice's position, the `until` reads `deck.count == 0`, which is true, so the `turns` node finishes before her turn starts ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). The rules agree: the round ends at the end of the turn that empties the deck.
2. The phase `reckoning` runs `score_round` in a `do` block ([SEMANTICS section 7.4](../../../specs/komaji/SEMANTICS.md#74-do)). Two players are in, so both hands are revealed to every player. Alice holds the Baron and Carol the Priest, so `best` is 3 and `winners` is `[Alice]`. Alice gets her fifth token and becomes `starter`.
3. The end check after the `do` block finds `any(players, .tokens >= tokens_to_win())` true, and `winner` names Alice ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The game ends before `repeat until` checks its condition again.
4. The last node of the flow is `repeat until C`, and the `end when` clause has the same condition, so the checker gives no `W0701` ([CHECKER section 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701)).

The state: the match is finished with Alice as the only winner. The set-aside card stays hidden, as in the rules.

### Alice plays the King, which shows gap G8

Earlier in the round, Carol played a Priest on Bob and saw his Prince. Alice now holds a King and a Baron, and plays the King on Bob.

1. `move c to current.discards` and the ask for the target run as in the first trace. `resolve_card(king, Bob)` binds `given` to Alice's Baron and `taken` to Bob's Prince.
2. `move given to t.hand` takes the Baron into another container, so its reveal set is cleared and its epoch grows ([SEMANTICS section 5.4](../../../specs/komaji/SEMANTICS.md#54-moving-a-piece)). Every viewer gets a new handle for it ([SEMANTICS section 11.3](../../../specs/komaji/SEMANTICS.md#113-handles)). `move taken to current.hand` does the same to the Prince, which clears Carol's seat from its reveal set.
3. `reveal given to current` and `reveal taken to t` put the traders back in the reveal sets ([SPEC section 14.1](../../../specs/komaji/SPEC.md#141-zone-visibility)). Alice sees her old Baron in Bob's hand, and Bob sees his old Prince in Alice's hand. Every viewer learns that the two reveals happened.

The state: Alice holds the Prince and Bob the Baron, and each trader knows both cards. The trace and the rules disagree for Carol. At the table, she saw the trade and knows that Alice now holds the Prince. In the projection, she sees a new handle in Alice's hand, and her client cannot show the Prince. Gap G8 records this.
