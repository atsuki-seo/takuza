---------------------------- MODULE StaleReplace ----------------------------
(* Breaks NoStaleReplace. apply accepts a submit whose counter differs   *)
(* from the stored one, so a lower counter replaces the stored           *)
(* submission. SEMANTICS.md section 9.2 ignores every counter that is    *)
(* not above the stored one.                                             *)
EXTENDS ExecutionModel

StaleCounterIsNew(c, stored) == c # stored
=============================================================================
