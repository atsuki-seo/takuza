--------------------------- MODULE ExecutionModel ---------------------------
(***************************************************************************)
(* A model of the Komaji execution model, specs/komaji/SEMANTICS.md        *)
(* sections 6 to 9 of draft 0.3: the trigger queue, the flow cursor, the   *)
(* current decision, and apply. Section numbers in the comments are        *)
(* sections of SEMANTICS.md.                                               *)
(*                                                                         *)
(* The variable st is the state record of section 2.2, cut down to the     *)
(* fields that sections 6 to 9 read or write, plus two fields of the       *)
(* engine call: cx (the resolution context of section 9.2) and busy.       *)
(* One TLC step of the action Engine is one stage of step_frame (sections  *)
(* 7.3 to 7.6), one iteration of the statement loop (section 5.2), or one  *)
(* check of advance (section 7.2). A player step offers one move to apply  *)
(* (section 9.2). A move is offered only while busy = "rest", so a call of *)
(* apply is one indivisible step for the players, as in an engine.         *)
(*                                                                         *)
(* The variable hist is the history: every accepted move in order.         *)
(***************************************************************************)
EXTENDS Integers, Sequences, TLC

CONSTANTS
    N,          \* player_count
    Goal,       \* the end clause holds when pts >= Goal
    MaxMoves,   \* max_moves of SPEC.md section 18
    CMax,       \* the highest submit counter that a client sends
    RLimit,     \* replacements per participant, 20 in SPEC.md section 12.6
    StepBound   \* the bound of Progress on engine steps per resolution

VARIABLES st, hist
vars == <<st, hist>>

Seats == 0 .. N - 1
None == -1
NoMove == [kind |-> "none"]

RECURSIVE SumSeq(_)
SumSeq(q) == IF q = <<>> THEN 0 ELSE Head(q) + SumSeq(Tail(q))

(***************************************************************************)
(* The game. It stands for one Komaji document, written here in Komaji    *)
(* terms. pts is a global int variable 0..Goal, which stores clamp        *)
(* (section 4.6). tok is a per-player variable, 1 for each seat.           *)
(*                                                                         *)
(*   flow:                                                                 *)
(*     turns from seat 0 clockwise, actions: 1, offers play and rest       *)
(*     simultaneous for all players per Elems(p), offers bid(e, x)         *)
(*     do: pts += 1, ask each p of all players pick 1 from [0, 1],         *)
(*         pts += the sum of the answers                                   *)
(*   action play, when tok > 0: tok -= 1, pts += 1, move a piece into pool *)
(*   action rest, when tok > 0: tok -= 1                                   *)
(*   action bid(e, x in [0, 1]), simultaneous, when x = 0 or pts < Goal:   *)
(*     pts += x                                                            *)
(*   trigger 1, on turn_start(p): ask p pick 1 from [0, 1] on turn 1 and   *)
(*     from [0] after it (public options), then pts += the answer          *)
(*   trigger 2, on enter(_, pool): ask current pick 1 from [0, 1],         *)
(*     then pts += the answer                                              *)
(*   trigger 3, on enter(_, pool): pts += 1                                *)
(*   end: when pts >= Goal                                                 *)
(***************************************************************************)

Clamp(v) == IF v > Goal THEN Goal ELSE IF v < 0 THEN 0 ELSE v

G0 == [pts |-> 0, tok |-> [p \in Seats |-> 1]]

Stmt(op) == [op |-> op, n |-> 0, id |-> "", each |-> FALSE, public |-> FALSE]
Add(n) == [Stmt("add") EXCEPT !.n = n]
AskStmt(id, each, public) == [Stmt("ask") EXCEPT !.id = id, !.each = each, !.public = public]

\* Blocks by id. A statement is one record. "move" raises leave and enter
\* as relocate does (section 5.4) and keeps no piece state.
Blocks == [
    play |-> << Stmt("spend"), Add(1), Stmt("move") >>,
    rest |-> << Stmt("spend") >>,
    bid  |-> << Stmt("addArg") >>,
    do   |-> << Add(1), AskStmt("do.vote", TRUE, FALSE), Stmt("addAns") >>,
    t1   |-> << AskStmt("t1.bonus", FALSE, TRUE), Stmt("addAns") >>,
    t2   |-> << AskStmt("t2.pick", FALSE, FALSE), Stmt("addAns") >>,
    t3   |-> << Add(1) >> ]

\* Triggers in source order. Patterns bind nothing that the bodies read
\* except the current player, so a trigger matches by event name.
Triggers == << [ev |-> "turn_start", body |-> "t1"],
               [ev |-> "enter", body |-> "t2"],
               [ev |-> "enter", body |-> "t3"] >>

AskOptions(s, a) ==
    IF a.id = "t1.bonus" /\ s.turnNumber > 1 THEN << 0 >> ELSE << 0, 1 >>

EndHolds(s) == s.g.pts >= Goal

TurnActions == << "play", "rest" >>        \* declaration order
TurnLegal(s, p, a) == s.g.tok[p] > 0

BidValues == << 0, 1 >>                    \* domain order
BidLegal(s, x) == x = 0 \/ s.g.pts < Goal
Elems(p) == IF p = 0 THEN << 1, 2 >> ELSE << 1 >>   \* the per lambda
ForS == [k \in 1 .. N |-> k - 1]                    \* for all players

\* The flow: node 1 is Root, and its body is nodes 2, 3, and 4.
Nodes == << [kind |-> "root"], [kind |-> "turns"], [kind |-> "sim"], [kind |-> "do"] >>
RootBody == << 2, 3, 4 >>
TurnsFrom == 0
TurnsLimit == 1

(***************************************************************************)
(* The state record, section 2.2.                                         *)
(***************************************************************************)

\* A flow frame. One record shape holds every kind. turn is << >> or
\* << Turn >>. seq is the number of Await or Collect, action the action of
\* stage Body. subs[k] = << >> means that participant k has no submission.
NewFrame(n) == [kind |-> Nodes[n].kind, node |-> n, stage |-> "Start", next |-> 0,
                seat |-> 0, idle |-> 0, positions |-> 0, turn |-> << >>,
                seq |-> 0, action |-> "", participants |-> << >>, elems |-> << >>,
                subs |-> << >>, replacements |-> << >>, counters |-> << >>,
                i |-> 0, j |-> 0]
NewTurn == [limit |-> None, done |-> 0, moved |-> FALSE]

\* A statement frame, section 5.1. trigger is 0 outside a trigger body.
\* ans holds the bound answer of an ask, in seat order for an ask each.
XFrame(block, cur, trig, args) ==
    [block |-> block, next |-> 0, current |-> cur, trigger |-> trig, ans |-> << >>, args |-> args]

CxRest == [resumed |-> FALSE, steps |-> 0]

InitRaw == [status |-> "running", reason |-> "none", lastSeq |-> 0, moveCount |-> 0,
            turnNumber |-> 0, flowDone |-> FALSE, g |-> G0,
            cursor |-> << NewFrame(1) >>,
            exec |-> [frames |-> << >>, queue |-> << >>, waiting |-> << >>],
            cx |-> CxRest, busy |-> "advance"]

Top(s) == s.cursor[Len(s.cursor)]
SetTop(s, f) == [s EXCEPT !.cursor[Len(s.cursor)] = f]
PopFlow(s) == [s EXCEPT !.cursor = SubSeq(@, 1, Len(@) - 1)]
PushFlow(s, f) == [s EXCEPT !.cursor = Append(@, f)]
XTop(s) == s.exec.frames[Len(s.exec.frames)]
PushExec(s, f) == [s EXCEPT !.exec.frames = Append(@, f)]
PopExec(s) == [s EXCEPT !.exec.frames = SubSeq(@, 1, Len(@) - 1)]
Finish(s, why) == [s EXCEPT !.status = "finished", !.reason = why]
\* advance returns, and apply goes on to the move limit (section 9.2).
Yield(s) == [s EXCEPT !.busy = "limit"]

(***************************************************************************)
(* Section 6.1. raise matches the event against every trigger in source   *)
(* order and queues each match with the current of the raise.             *)
(***************************************************************************)
Raise(s, ev, cur) ==
    LET ks == SelectSeq([k \in 1 .. Len(Triggers) |-> k], LAMBDA k: Triggers[k].ev = ev)
    IN [s EXCEPT !.exec.queue = @ \o [x \in 1 .. Len(ks) |-> [trigger |-> ks[x], current |-> cur]]]

(***************************************************************************)
(* Section 7.7. Every clause of the game reads no current player.         *)
(***************************************************************************)
EndCheck(s) == IF EndHolds(s) THEN Finish(s, "clause") ELSE s

(***************************************************************************)
(* Section 5.5. Asks.                                                     *)
(***************************************************************************)
Pending(s, a, p) ==
    LET o == AskOptions(s, a) IN
    IF Len(o) = 1 /\ a.public
    THEN [player |-> p, options |-> o, answer |-> o[1], auto |-> TRUE]
    ELSE [player |-> p, options |-> o, answer |-> None, auto |-> FALSE]

Result(asks) == [k \in 1 .. Len(asks) |-> asks[k].answer]

BindAnswer(s, r) == [s EXCEPT !.exec.frames[Len(s.exec.frames)].ans = r]

ExecAsk(s, a) ==
    LET asks == IF a.each THEN [k \in 1 .. N |-> Pending(s, a, ForS[k])]
                          ELSE << Pending(s, a, XTop(s).current) >>
    IN IF \A k \in 1 .. Len(asks): asks[k].answer # None
       THEN BindAnswer(s, Result(asks))
       ELSE [s EXCEPT !.lastSeq = @ + 1,
                      !.exec.waiting = << [ask |-> a.id, seq |-> s.lastSeq + 1,
                                           each |-> a.each, asks |-> asks] >>]

(***************************************************************************)
(* Sections 5.2 and 5.3. One statement. The top frame's next already     *)
(* points past it.                                                        *)
(***************************************************************************)
ExecStmt(s, x) ==
    LET f == XTop(s) IN
    CASE x.op = "spend"  -> [s EXCEPT !.g.tok[f.current] = @ - 1]
      [] x.op = "add"    -> [s EXCEPT !.g.pts = Clamp(@ + x.n)]
      [] x.op = "move"   -> Raise(Raise(s, "leave", f.current), "enter", f.current)
      [] x.op = "addAns" -> [s EXCEPT !.g.pts = Clamp(@ + SumSeq(f.ans))]
      [] x.op = "addArg" -> [s EXCEPT !.g.pts = Clamp(@ + f.args[2])]
      [] x.op = "ask"    -> ExecAsk(s, x)

TriggerRunning(s) == \E k \in DOMAIN s.exec.frames: s.exec.frames[k].trigger # 0

\* One iteration of run_exec, section 5.2. The first branch is the drain
\* rule of section 6.2.
ExecStep(s) ==
    IF ~TriggerRunning(s) /\ s.exec.queue # << >>
    THEN LET q == Head(s.exec.queue) IN
         PushExec([s EXCEPT !.exec.queue = Tail(@)],
                  XFrame(Triggers[q.trigger].body, q.current, q.trigger, << >>))
    ELSE LET f == XTop(s) IN
         IF f.next < Len(Blocks[f.block])
         THEN ExecStmt([s EXCEPT !.exec.frames[Len(s.exec.frames)].next = @ + 1],
                       Blocks[f.block][f.next + 1])
         ELSE PopExec(s)

\* run_exec returns at an ask, and advance returns with it (section 7.2).
SuspendAtAsk(s) == Yield(s)

(***************************************************************************)
(* Section 7.3. Root.                                                     *)
(***************************************************************************)
RootStep(s) ==
    LET f == Top(s) IN
    IF f.next < Len(RootBody)
    THEN PushFlow(SetTop(s, [f EXCEPT !.next = @ + 1]), NewFrame(RootBody[f.next + 1]))
    ELSE PopFlow(s)

(***************************************************************************)
(* Section 7.5. Turns, clockwise, without once, until, skip, or free.     *)
(***************************************************************************)
StepSeat(p) == (p + 1) % N

HasLegalTurnMove(s, p) == \E k \in 1 .. Len(TurnActions): TurnLegal(s, p, TurnActions[k])

\* The rule that ends the node after a full cycle without a move.
FullCycleIdle(f) == f.idle = N

TurnsStep(s) ==
    LET f == Top(s) IN
    CASE f.stage = "Start" ->
           SetTop(s, [f EXCEPT !.seat = TurnsFrom, !.stage = "Position"])
      [] f.stage = "Position" ->
           Raise(SetTop([s EXCEPT !.turnNumber = @ + 1],
                        [f EXCEPT !.turn = << NewTurn >>, !.stage = "Started"]),
                 "turn_start", f.seat)
      [] f.stage = "Started" ->
           SetTop(s, [f EXCEPT !.turn[1].limit = TurnsLimit, !.stage = "Choose"])
      [] f.stage = "Choose" ->
           LET t == f.turn[1] IN
           IF t.limit # None /\ t.done >= t.limit THEN SetTop(s, [f EXCEPT !.stage = "End"])
           ELSE IF ~HasLegalTurnMove(s, f.seat)
                THEN SetTop(s, [f EXCEPT !.stage = "End"])          \* emit NoLegalMove
                ELSE Yield(SetTop([s EXCEPT !.lastSeq = @ + 1],
                                  [f EXCEPT !.stage = "Await", !.seq = s.lastSeq + 1]))
      [] f.stage = "Await" -> Yield(s)                             \* only apply leaves it
      [] f.stage = "Body" ->
           Raise(SetTop(s, [f EXCEPT !.turn[1].done = @ + 1, !.stage = "Done"]),
                 "action_done", f.seat)
      [] f.stage = "Done" ->
           EndCheck(SetTop(s, [f EXCEPT !.turn[1].moved = TRUE, !.stage = "Choose"]))
      [] f.stage = "End" ->
           Raise(SetTop(s, [f EXCEPT !.stage = "Ended"]), "turn_end", f.seat)
      [] f.stage = "Ended" ->
           LET t == EndCheck(s)
               g == [f EXCEPT !.idle = IF f.turn[1].moved THEN 0 ELSE @ + 1,
                              !.positions = @ + 1, !.seat = StepSeat(@),
                              !.turn = << >>, !.stage = "Position"]
           IN IF FullCycleIdle(g) THEN PopFlow(t) ELSE SetTop(t, g)

(***************************************************************************)
(* Section 7.6. Simultaneous with per.                                    *)
(***************************************************************************)
Kept(s, p) == SelectSeq(Elems(p), LAMBDA e: \E x \in 1 .. Len(BidValues): BidLegal(s, BidValues[x]))

OrderLegal(s, o) == o.action = "bid" /\ BidLegal(s, o.args[2])

SimStep(s) ==
    LET f == Top(s) IN
    CASE f.stage = "Start" ->
           LET S == SelectSeq(ForS, LAMBDA p: Kept(s, p) # << >>)    \* emit LeftOut for the rest
               L == Len(S)
           IN IF L = 0 THEN PopFlow(s)
              ELSE Yield(SetTop([s EXCEPT !.lastSeq = @ + 1],
                     [f EXCEPT !.participants = S, !.elems = [k \in 1 .. L |-> Kept(s, S[k])],
                               !.subs = [k \in 1 .. L |-> << >>],
                               !.replacements = [k \in 1 .. L |-> 0],
                               !.counters = [k \in 1 .. L |-> 0],
                               !.stage = "Collect", !.seq = s.lastSeq + 1]))
      [] f.stage = "Collect" -> Yield(s)                            \* only apply leaves it
      [] f.stage = "Resolve" ->
           IF f.i = Len(f.participants) THEN PopFlow(EndCheck(s))
           ELSE IF f.j = Len(f.subs[f.i + 1]) THEN SetTop(s, [f EXCEPT !.i = @ + 1, !.j = 0])
           ELSE LET o == f.subs[f.i + 1][f.j + 1]
                    p == f.participants[f.i + 1]
                IN IF OrderLegal(s, o)
                   THEN SetTop(PushExec(s, XFrame(o.action, p, 0, o.args)), [f EXCEPT !.stage = "Body"])
                   ELSE SetTop(s, [f EXCEPT !.j = @ + 1])            \* emit Void
      [] f.stage = "Body" ->
           Raise(SetTop(s, [f EXCEPT !.stage = "Done"]), "action_done", f.participants[f.i + 1])
      [] f.stage = "Done" ->
           SetTop(s, [f EXCEPT !.j = @ + 1, !.stage = "Resolve"])

(***************************************************************************)
(* Section 7.4. Do.                                                       *)
(***************************************************************************)
DoStep(s) ==
    LET f == Top(s) IN
    IF f.stage = "Start"
    THEN SetTop(PushExec(s, XFrame("do", None, 0, << >>)), [f EXCEPT !.stage = "After"])
    ELSE PopFlow(EndCheck(s))

StepFrame(s) ==
    CASE Top(s).kind = "root"  -> RootStep(s)
      [] Top(s).kind = "turns" -> TurnsStep(s)
      [] Top(s).kind = "sim"   -> SimStep(s)
      [] Top(s).kind = "do"    -> DoStep(s)

(***************************************************************************)
(* Section 7.2. One pass of the advance loop.                             *)
(***************************************************************************)
NextStepChecks(s) ==
    /\ s.cursor # << >>
    /\ \/ Top(s).kind = "turns" /\ Top(s).stage \in {"Body", "Done", "Ended"}
       \/ Top(s).kind = "sim" /\ Top(s).stage \in {"Resolve", "Body", "Done"}
       \/ Top(s).kind = "do" /\ Top(s).stage = "After"

AdvanceStep(s) ==
    IF s.exec.frames # << >> \/ s.exec.queue # << >>
    THEN LET t == ExecStep(s) IN IF t.exec.waiting # << >> THEN SuspendAtAsk(t) ELSE t
    ELSE IF s.cx.resumed
    THEN LET t == [s EXCEPT !.cx.resumed = FALSE] IN IF NextStepChecks(t) THEN t ELSE EndCheck(t)
    ELSE IF s.status # "running" THEN Yield(s)
    ELSE IF s.cursor = << >>
    THEN LET t == EndCheck([s EXCEPT !.flowDone = TRUE]) IN
         Yield(IF t.status = "running" THEN Finish(t, "flow") ELSE t)
    ELSE StepFrame(s)

\* The end of apply, section 9.2: the move limit, then the call returns.
LimitStep(s) ==
    LET t == IF s.status = "running" /\ s.moveCount >= MaxMoves THEN Finish(s, "limit") ELSE s
    IN [t EXCEPT !.busy = "rest", !.cx = CxRest]

Step(s) ==
    LET c == [s EXCEPT !.cx.steps = @ + 1] IN
    IF s.busy = "advance" THEN AdvanceStep(c) ELSE LimitStep(c)

(***************************************************************************)
(* Section 8.1. The current decision. seats are the seats that may move.  *)
(***************************************************************************)
Decision(s) ==
    IF s.status # "running" THEN [kind |-> "none", seq |-> 0, seats |-> {}]
    ELSE IF s.exec.waiting # << >>
    THEN LET w == s.exec.waiting[1] IN
         [kind |-> "ask", seq |-> w.seq,
          seats |-> {w.asks[k].player : k \in {x \in 1 .. Len(w.asks) : w.asks[x].answer = None}}]
    ELSE IF s.cursor # << >> /\ Top(s).kind = "turns" /\ Top(s).stage = "Await"
    THEN [kind |-> "turn", seq |-> Top(s).seq, seats |-> {Top(s).seat}]
    ELSE IF s.cursor # << >> /\ Top(s).kind = "sim" /\ Top(s).stage = "Collect"
    THEN [kind |-> "sim", seq |-> Top(s).seq,
          seats |-> {Top(s).participants[k] : k \in 1 .. Len(Top(s).participants)}]
    ELSE [kind |-> "none", seq |-> 0, seats |-> {}]

(***************************************************************************)
(* Sections 8.5 and 9.2. A move, and apply up to the call of advance.     *)
(* Accept returns the result and the state after the move. A rejected or  *)
(* ignored move keeps the state as it was.                                *)
(***************************************************************************)
MoveRec(kind, p, seq) == [kind |-> kind, player |-> p, seq |-> seq, action |-> "",
                          ask |-> "", choice |-> None, orders |-> << >>, counter |-> 0,
                          timeout |-> FALSE]

Ok(s) == [res |-> "ok", s |-> s]
No(s, why) == [res |-> why, s |-> s]

\* The counter check of a submit (section 9.2).
CounterIsNew(c, stored) == c > stored

SheetFits(E, orders) ==
    Len(orders) = Len(E) /\ \A n \in 1 .. Len(orders): orders[n].args[1] = E[n]

AcceptAct(s, m) ==
    IF ~(\E k \in 1 .. Len(TurnActions): TurnActions[k] = m.action) \/ ~TurnLegal(s, m.player, m.action)
    THEN No(s, "Illegal")
    ELSE Ok(SetTop([PushExec(s, XFrame(m.action, m.player, 0, << >>))
                      EXCEPT !.moveCount = @ + 1, !.busy = "advance"],
                   [Top(s) EXCEPT !.stage = "Body", !.action = m.action]))

AcceptAnswer(s, m) ==
    LET w == s.exec.waiting[1]
        k == CHOOSE x \in 1 .. Len(w.asks): w.asks[x].player = m.player
        w2 == [w EXCEPT !.asks[k].answer = m.choice]
        t == [s EXCEPT !.moveCount = @ + 1, !.exec.waiting = << w2 >>]
    IN IF m.ask # w.ask \/ ~(\E x \in 1 .. Len(w.asks[k].options): w.asks[k].options[x] = m.choice)
       THEN No(s, "Illegal")
       ELSE IF \E x \in 1 .. Len(w2.asks): w2.asks[x].answer = None
       THEN Ok([t EXCEPT !.busy = "limit"])          \* an ask each that waits for other seats
       ELSE Ok([BindAnswer([t EXCEPT !.exec.waiting = << >>], Result(w2.asks))
                  EXCEPT !.cx.resumed = TRUE, !.busy = "advance"])

AcceptSubmit(s, m) ==
    LET f == Top(s)
        k == CHOOSE x \in 1 .. Len(f.participants): f.participants[x] = m.player
        replaced == f.subs[k] # << >>
        g == [f EXCEPT !.replacements[k] = IF replaced THEN @ + 1 ELSE @,
                       !.counters[k] = m.counter, !.subs[k] = m.orders]
        full == \A x \in 1 .. Len(g.subs): g.subs[x] # << >>
        g2 == IF full THEN [g EXCEPT !.stage = "Resolve", !.i = 0, !.j = 0] ELSE g
        t == IF replaced THEN s ELSE [s EXCEPT !.moveCount = @ + 1]
    IN IF ~CounterIsNew(m.counter, f.counters[k]) THEN No(s, "Ignored")
       ELSE IF m.timeout /\ replaced THEN No(s, "Illegal")
       ELSE IF replaced /\ f.replacements[k] >= RLimit THEN No(s, "ReplaceLimit")
       ELSE IF ~SheetFits(f.elems[k], m.orders) \/ \E n \in 1 .. Len(m.orders): ~OrderLegal(s, m.orders[n])
       THEN No(s, "Illegal")
       ELSE Ok([SetTop(t, g2) EXCEPT !.busy = "advance"])

Asked(s, p) == \E x \in 1 .. Len(s.exec.waiting[1].asks): s.exec.waiting[1].asks[x].player = p

Accept(s, m) ==
    LET d == Decision(s) IN
    IF s.status # "running" THEN No(s, "Finished")
    ELSE IF m.seq # d.seq THEN No(s, "Stale")
    ELSE CASE m.kind = "act" /\ d.kind = "turn" /\ m.player \in d.seats -> AcceptAct(s, m)
           [] m.kind = "answer" /\ d.kind = "ask" /\ m.player \in d.seats -> AcceptAnswer(s, m)
           [] m.kind = "answer" /\ d.kind = "ask" /\ Asked(s, m.player) -> No(s, "Stale")
           [] m.kind = "submit" /\ d.kind = "sim" /\ m.player \in d.seats -> AcceptSubmit(s, m)
           [] OTHER -> No(s, "WrongMove")

(***************************************************************************)
(* Section 12. The move that the host applies when a player's time runs  *)
(* out.                                                                   *)
(***************************************************************************)
FirstSheet(E) == [n \in 1 .. Len(E) |-> [action |-> "bid", args |-> << E[n], BidValues[1] >>]]

TimeoutMove(s, p) ==
    LET d == Decision(s) IN
    IF p \notin d.seats THEN NoMove
    ELSE CASE d.kind = "turn" ->
                [MoveRec("act", p, d.seq) EXCEPT !.timeout = TRUE,
                    !.action = TurnActions[CHOOSE k \in 1 .. Len(TurnActions):
                                 /\ TurnLegal(s, p, TurnActions[k])
                                 /\ \A x \in 1 .. k - 1: ~TurnLegal(s, p, TurnActions[x])]]
           [] d.kind = "ask" ->
                LET w == s.exec.waiting[1]
                    k == CHOOSE x \in 1 .. Len(w.asks): w.asks[x].player = p
                IN [MoveRec("answer", p, d.seq) EXCEPT !.timeout = TRUE, !.ask = w.ask,
                                                       !.choice = w.asks[k].options[1]]
           [] d.kind = "sim" ->
                LET f == Top(s)
                    k == CHOOSE x \in 1 .. Len(f.participants): f.participants[x] = p
                IN IF f.subs[k] # << >> THEN NoMove
                   ELSE [MoveRec("submit", p, d.seq) EXCEPT !.timeout = TRUE,
                            !.orders = FirstSheet(f.elems[k]), !.counter = f.counters[k] + 1]

(***************************************************************************)
(* The specification.                                                     *)
(***************************************************************************)
Init == st = InitRaw /\ hist = << >>

\* apply: the move is accepted, and the engine steps run the resolution.
Offer(m) ==
    /\ st.busy = "rest"
    /\ LET r == Accept(st, m) IN r.res = "ok" /\ st' = r.s
    /\ hist' = Append(hist, m)

Act(p, a) == Offer([MoveRec("act", p, Decision(st).seq) EXCEPT !.action = a])

AnswerAsk(p, c) ==
    /\ st.exec.waiting # << >>
    /\ Offer([MoveRec("answer", p, Decision(st).seq) EXCEPT !.ask = st.exec.waiting[1].ask, !.choice = c])

Sheets(p) ==
    IF Decision(st).kind = "sim" /\ p \in Decision(st).seats
    THEN LET f == Top(st)
             E == f.elems[CHOOSE x \in 1 .. Len(f.participants): f.participants[x] = p]
         IN {[n \in 1 .. Len(E) |-> [action |-> "bid", args |-> << E[n], xs[n] >>]] :
               xs \in [1 .. Len(E) -> {BidValues[v] : v \in 1 .. Len(BidValues)}]}
    ELSE {}

Submit(p, sheet, c) ==
    Offer([MoveRec("submit", p, Decision(st).seq) EXCEPT !.orders = sheet, !.counter = c])

TimeOut(p) == LET m == TimeoutMove(st, p) IN m.kind # "none" /\ Offer(m)

Engine == st.busy # "rest" /\ st' = Step(st) /\ UNCHANGED hist

\* A finished match stays as it is, so the end is no deadlock.
Over == st.busy = "rest" /\ st.status = "finished" /\ UNCHANGED vars

Next ==
    \/ Engine
    \/ \E p \in Seats:
         \/ \E k \in 1 .. Len(TurnActions): Act(p, TurnActions[k])
         \/ \E c \in {0, 1}: AnswerAsk(p, c)
         \/ \E sheet \in Sheets(p), c \in 1 .. CMax: Submit(p, sheet, c)
         \/ TimeOut(p)
    \/ Over

Spec == Init /\ [][Next]_vars

(***************************************************************************)
(* Properties.                                                            *)
(***************************************************************************)

\* S25. A submit whose counter is at or below the stored one never changes
\* the stored submission. So the accepted submits of one participant in one
\* node have rising counters, and the frame holds the last of them.
SubmitsOf(q, p) == SelectSeq(hist, LAMBDA m: m.kind = "submit" /\ m.seq = q /\ m.player = p)

NoStaleReplace ==
    \A x \in DOMAIN st.cursor:
        LET f == st.cursor[x] IN
        f.kind = "sim" /\ f.stage # "Start" =>
            \A k \in 1 .. Len(f.participants):
                LET H == SubmitsOf(f.seq, f.participants[k]) IN
                /\ \A y \in 1 .. Len(H) - 1: H[y].counter < H[y + 1].counter
                /\ IF H = << >> THEN f.subs[k] = << >> /\ f.counters[k] = 0
                   ELSE f.subs[k] = H[Len(H)].orders /\ f.counters[k] = H[Len(H)].counter

\* S26. While a resolution waits at an ask, the match ends only by the
\* move limit.
NoEndWhileAsking ==
    st.status = "finished" /\ st.exec.waiting # << >> => st.reason = "limit"

\* S27. The state between moves is the fold of apply over the history.
RECURSIVE Run(_)
Run(s) == IF s.busy = "rest" THEN s ELSE Run(Step(s))

RECURSIVE ReplayFrom(_, _)
ReplayFrom(s, h) == IF h = << >> THEN s ELSE ReplayFrom(Run(Accept(s, Head(h)).s), Tail(h))

Replay(h) == ReplayFrom(Run(InitRaw), h)

StateIsReplay == st.busy = "rest" => st = Replay(hist)

\* S28. Every resolution reaches a decision or the end within StepBound
\* engine steps, and a running state between moves has a decision.
Progress ==
    /\ st.cx.steps <= StepBound
    /\ st.busy = "rest" /\ st.status = "running" => Decision(st).kind # "none"

(***************************************************************************)
(* Witnesses, S30. Each is written to be violated. A violation shows that *)
(* the model reaches the behavior.                                        *)
(***************************************************************************)

\* A simultaneous node resolved every order and reaches its end check.
SimultaneousResolved ==
    ~(st.cursor # << >> /\ Top(st).kind = "sim" /\ Top(st).stage = "Resolve"
      /\ Top(st).i = Len(Top(st).participants))

\* Every seat answered an ask each, and the do block resumes.
AskAnswered ==
    ~(st.cx.resumed /\ st.exec.frames # << >> /\ XTop(st).block = "do")

\* The move limit ended the match.
EndedByMoveLimit == ~(st.status = "finished" /\ st.reason = "limit")

\* A trigger body ran its last statement.
TriggerRan ==
    ~(st.exec.frames # << >> /\ XTop(st).trigger # 0
      /\ XTop(st).next = Len(Blocks[XTop(st).block]))

\* An end clause ended the match.
EndedByClause == ~(st.status = "finished" /\ st.reason = "clause")

\* The engine accepted a timeout move.
TimedOut == ~(\E i \in DOMAIN hist: hist[i].timeout)

\* A timeout answered an ask.
TimedOutAsk == ~(\E i \in DOMAIN hist: hist[i].timeout /\ hist[i].kind = "answer")

\* A timeout submitted the orders of a simultaneous node.
TimedOutSim == ~(\E i \in DOMAIN hist: hist[i].timeout /\ hist[i].kind = "submit")

\* A participant replaced its submission in one simultaneous node.
Replaced ==
    ~(\E i, j \in DOMAIN hist: i < j /\ hist[i].kind = "submit" /\ hist[j].kind = "submit"
        /\ hist[i].seq = hist[j].seq /\ hist[i].player = hist[j].player)

=============================================================================
