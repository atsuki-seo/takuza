# Interrogate: secrecy

This report records the `/interrogate` run on secrecy for draft 0.3 (task P4-2). Three adversaries, on the opus, fable, and sonnet models, attacked SPEC section 14, CHECKER section 9, SEMANTICS section 11, and the paths that the draft 0.3 constructs open: `shown to`, `ask each`, the trial of `after`, `per` sheets, kept reveal sets, and `can_act`. A finding stays only when a probe proves it. Each probe reads the spec text, runs a small model of the rules it reads, and exits 1 while the defect is present. All 15 probes were run again on `draft-0.3` and exited 1. No finding was dropped. Findings that share a root cause are merged.

| Id | Finding | Proof | Resolution | Regression |
| --- | --- | --- | --- | --- |
| S1 | The identity of a hidden piece is `Public` to the checker. A public variable that holds a piece, a local bound before a shuffle, a comparison of pieces, and `.location`, `.position`, or `is` of such a piece let the legal moves follow a card through a shuffle or into a `count_only` zone (CHECKER 9.4, 9.5, 9.6, SPEC 14.3, 14.6). | [public_piece_variable](../../tools/probes/secrecy/public_piece_variable.py), [local_survives_shuffle](../../tools/probes/secrecy/local_survives_shuffle.py), [track_through_shuffle](../../tools/probes/secrecy/track_through_shuffle.py), [option_set_follows_token](../../tools/probes/secrecy/option_set_follows_token.py), [count_only_position_label](../../tools/probes/secrecy/count_only_position_label.py) | [CHECKER 9.4](../../specs/komaji/CHECKER.md#94-read-labels), [CHECKER 9.6](../../specs/komaji/CHECKER.md#96-knowledge-in-effect-bodies), [SPEC 14.6](../../specs/komaji/SPEC.md#146-the-option-visibility-rule) | `tools/probes/secrecy/public_piece_variable.py`, `tools/probes/secrecy/local_survives_shuffle.py`, `tools/probes/secrecy/track_through_shuffle.py`, `tools/probes/secrecy/option_set_follows_token.py`, `tools/probes/secrecy/count_only_position_label.py` |
| S2 | The trial of `after` reads the body with plain labels, so a move to a public zone in the body shows a hidden face, and a `State` fact survives a `set` in the body (CHECKER 9.2, 9.7, SPEC 9.4). | [trial_body_read](../../tools/probes/secrecy/trial_body_read.py), [trial_stale_state_term](../../tools/probes/secrecy/trial_stale_state_term.py) | pending | pending |
| S3 | The token of a public piece variable holds the piece's epoch, so it changes exactly when the piece moves and ties the variable to a handle (SEMANTICS 11.3, 11.4). | [token_follows_move](../../tools/probes/secrecy/token_follows_move.py), [token_epoch_follows_move](../../tools/probes/secrecy/token_epoch_follows_move.py) | pending | pending |
| S4 | The answer of an ask is public, and a scalar answer is `Public` whatever its options read, so an ask can publish `owner_only` values (CHECKER 9.6, 9.9, SPEC 14.5). | [ask_answer_declassifies](../../tools/probes/secrecy/ask_answer_declassifies.py) | pending | pending |
| S5 | `reveal X to players` makes a face known from the origin where `X` was bound, even after the body moved `X` into a `count_only` zone where the reveal shows nothing (CHECKER 9.3, 9.6, SPEC 14.1). | [reveal_into_count_only](../../tools/probes/secrecy/reveal_into_count_only.py) | pending | pending |
| S6 | A view may call `can_act` for another player, and no rule checks what it reads, so a view expression depends on data that `me` does not receive (CHECKER 9.10, SPEC 15.2). | [can_act_in_view](../../tools/probes/secrecy/can_act_in_view.py) | pending | pending |
| S7 | SPEC section 7 ends a reveal on a move unless both containers are `hidden` or `owner_only`, while SPEC 14.1 and SEMANTICS 5.4 also keep it for `shown to`. | [reveal_keep_rule](../../tools/probes/secrecy/reveal_keep_rule.py), [reveal_lifetime_shown_to](../../tools/probes/secrecy/reveal_lifetime_shown_to.py) | pending | pending |
| S8 | SPEC 14.1 lets the players of a reveal set see a piece in a `count_only` zone, while SEMANTICS 11.2 and CHECKER 9.4 show nothing there. | [count_only_reveal_conflict](../../tools/probes/secrecy/count_only_reveal_conflict.py) | pending | pending |

## Adversaries

- Opus: findings S1, S5, S6, and S7.
- Fable: findings S1, S2, S3, and S7. Its witness games are in [tools/probes/secrecy/cases/](../../tools/probes/secrecy/cases/).
- Sonnet: findings S1, S3, S4, and S8.

## Read and not broken

The adversaries read the spectator rule, the `Group` join and membership facts, the automatic answers of `ask each`, `per` sheets, and the view parts, and found nothing they could make leak.
