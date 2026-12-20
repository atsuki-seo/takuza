--------------------------- MODULE EndWhileAsking ---------------------------
(* Breaks NoEndWhileAsking. advance checks the end clauses when a        *)
(* statement suspends at an ask. SEMANTICS.md section 7.2 returns at     *)
(* once, and section 7.7 checks the clauses only while exec is empty.    *)
EXTENDS ExecutionModel

CheckingSuspendAtAsk(s) == Yield(EndCheck(s))
=============================================================================
