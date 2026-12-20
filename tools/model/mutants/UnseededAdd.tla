---------------------------- MODULE UnseededAdd ----------------------------
(* Breaks StateIsReplay. An engine step may add 1 to pts besides the     *)
(* step that SEMANTICS.md defines, like a roll that does not draw from   *)
(* the random stream of section 10. The state then depends on more than *)
(* the history.                                                          *)
EXTENDS ExecutionModel

UnseededEngine ==
    /\ st.busy # "rest"
    /\ \/ st' = Step(st)
       \/ st' = [Step(st) EXCEPT !.g.pts = Clamp(@ + 1)]
    /\ UNCHANGED hist
=============================================================================
