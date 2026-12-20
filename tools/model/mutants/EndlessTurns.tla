---------------------------- MODULE EndlessTurns ----------------------------
(* Breaks Progress. The turns node never ends after a full cycle without *)
(* a move, so once no seat can move, the flow loops through positions    *)
(* without a decision. SEMANTICS.md section 7.5 pops the frame when idle *)
(* reaches the player count.                                             *)
EXTENDS ExecutionModel

NeverIdle(f) == FALSE
=============================================================================
