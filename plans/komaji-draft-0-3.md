# Komaji draft 0.3: design hardening plan

- Created: 2026-12-20
- Target: `atsuki-seo/takuza`, branch `draft-0.3` from `main` (D1). Design documents only. No engine or compiler code.
- Rules: [CLAUDE.md](../CLAUDE.md), [specs/README.md](../specs/README.md), [docs/README.md](../docs/README.md). The standing check is `tools/check.sh`, run by `.github/workflows/check.yml`.

## 0. How to read this plan

- Every task ends in a condition that a command decides. Human review goes to the hand-off list in section 8.
- Conditions name the goals of section 5 (`G-03-*`). Each goal's command is in a code block under its heading, never inside a table, so that it can be copied as is.
- Decisions that research or the project rules settle are marked `[Decided]` with a "Decision:" line. Decisions that only the owner can make are marked `[Open]` until P0-1 settles them.
- The facts in section 3 were checked on 2026-12-20 against the repository at `03d4afa` and the pstack 0.9.185 skill files.
- Checkable claims in section 4 carry ids `S1`, `S2`, and so on. The coverage table in section 5.3 gives each one a goal, or a hand-off with a reason.
- The owner settled D2, D3, and D4 on 2026-12-20 by accepting every recommendation at once, with no question asked one by one.
- An independent audit of the first version of this plan found 31 problems. All of them are taken into this version. Section 5.3 ends with the list.

---

## 1. Purpose and scope

**Purpose.** Draft 0.2 of Komaji was shaped by six reference games and two independent reviews. Draft 0.3 tests the design against games that 0.2 was not written for, settles the design forks those games expose, attacks the secrecy and determinism guarantees, and checks the execution model with a model checker. The work runs through pstack skills and two project skills that make it repeatable. The result is a spec set where every language question is decided and every guarantee that a tool can check is checked on each push.

### In scope

- Two project skills: `komaji-port-game` and `komaji-spec-change` (S1 to S6).
- A table checker for the research reports, with good and bad cases (S7 to S10).
- Ten stress games written in Komaji, with one gap report each (S11 to S15, D2).
- A summary that classifies every gap once (S16 to S18, D3).
- Design forks settled with `/arena`, and the resulting spec changes (S19 to S22).
- A prior-art comparison written with `/reframe` (S23).
- A TLA+ model of the decision machine, checked with TLC through `/statechart`, its project skill made with `/create-formal-verification-skill`, and a CI job (S24 to S31, D4, D5).
- Two `/interrogate` runs, on secrecy and on determinism, and fixes for their verified findings (S32 to S35).
- Draft 0.3 on every spec, no open or deferred language question, and documents that match (S36 to S41).

### Out of scope

- **Engine, checker, or client code.** `G-03-NO-IMPL` checks it.
- **Platform design** (accounts, matchmaking, registry API, operations). The owner keeps the platform mostly empty for now. D10 moves the platform entries out of the language sections of open-questions.
- **Business topics.** Out of scope since draft 0.1.
- **Games that need free text, real time, or unbounded choice.** D3 sets the boundary.
- **Human judgment of readability, fun, and fit of a mapping.** Section 8 hands it over.

---

## 2. Design decisions

### D1. Working branch [Decided]

- **Decision:** Work on `draft-0.3`, cut from `main`. Push the branch at each phase gate and read its CI run. Merge into `main` with `--no-ff` after the final gate. (2026-12-20, settled by the global rule that work goes on a working branch, and the owner's standing permission to push and merge in their own repositories.)
- Alternative: commit to `main` directly. Rejected, because the arena and interrogate runs produce intermediate states that should not land on `main` one by one.

### D2. The ten stress games [Decided]

- **Decision:** The ten games of the recommendation, with the slugs of its table. (2026-12-20, owner confirmed the recommendation.)
- **Recommendation:** these ten, each chosen for a mechanic that draft 0.2 has not met. The slug is the file name in `examples/` and `docs/research/gaps/`.

  | Slug | Game | Mechanic it tests |
  | --- | --- | --- |
  | `hanabi` | Hanabi | A player sees every hand but their own. Cooperative scoring. |
  | `love_letter` | Love Letter | Elimination during a round, targeted effects, guessing a hidden card. |
  | `mahjong_calls` | Mahjong calls (pon, chi, ron) | Out-of-turn claims by several players at once, with priority. |
  | `holdem` | Texas hold'em | Betting rounds, folding, side pots, showdown. |
  | `codenames` | Codenames | Teams, a key visible to one role, clues as limited choices. |
  | `diplomacy_orders` | Diplomacy (orders only) | Simultaneous orders on a graph, conflict resolution, support. |
  | `catan` | Catan | Dice production, robber, building on edges and vertices, fixed-offer trades. |
  | `chess` | Chess | Move generation, check and checkmate, castling, en passant, repetition. |
  | `go` | Go | Capture by liberties, ko, territory scoring. |
  | `pandemic_lite` | Pandemic (simplified) | Cooperative play, a shared loss, an event deck. |

- Alternative: the owner names other games, or fewer than ten. Fewer games cost less and find fewer gaps.

### D3. How far the language grows [Decided]

- **Decision:** The recommendation: add a feature when the mechanic is common and its moves stay finite and enumerable, and mark a mechanic out of scope when it needs free text, real time, or unbounded choice. (2026-12-20, owner confirmed the recommendation.)
- **Recommendation:** add a feature when the mechanic is common in published board games and its moves stay finite and enumerable. Mark a mechanic out of scope when it needs free text, real time, or unbounded choice. So out-of-turn claims, team play, and "visible to everyone but me" are in. Free negotiation by chat is out. Catan trades are in only as fixed offers that the other player accepts or declines.
- Alternative: keep the language at its 0.2 size and accept workarounds in the examples. The language stays small, and some genres stay awkward.
- Alternative: grow for every gap. Every game becomes writable, and the language grows without a rule.

### D4. Downloads for the model checker [Decided]

- **Decision:** Download the Temurin JDK 21 archive and `tla2tools.jar` to `~/.local/share/takuza-tla/` in P4-1, each checked against its published SHA-256. (2026-12-20, owner confirmed the recommendation, which is also the explicit permission for these two downloads.)
- **Recommendation:** allow two downloads to `~/.local/share/takuza-tla/` on this machine: an Eclipse Temurin JDK 21 archive (about 200 MB) from `api.adoptium.net`, and `tla2tools.jar` (about 4 MB) from the TLA+ GitHub releases, each with its published SHA-256 checked. `tools/model/check.sh` reads them through the `JAVA` and `TLA2TOOLS` variables, which the `statechart` skill also reads. The `statechart` skill does not install `mise` itself, and `mise` is not on this machine, so the skill's own install path does not apply.
- Alternative: no download. The execution model is then checked by hand only. In that case P0-1 also deletes S24 to S31, their rows in section 5.3, P4-1, and the goals `G-03-MODEL` and `G-03-MODEL-SYNC`, and drops D5.

### D5. TLC in CI [Decided]

- **Decision:** Add a job `model` to `.github/workflows/check.yml`. It installs Java with `actions/setup-java`, downloads the pinned `tla2tools.jar` and checks its SHA-256, runs `tools/model/check.sh` in all three modes with small bounds, and has `timeout-minutes: 5`. (2026-12-20, settled by the project rule that a check that guards a guarantee runs on each push. Falls away if D4 is declined.)
- Alternative: run TLC only by hand. A spec change could then break the model unnoticed.

### D6. Decisions that come up mid-run [Decided]

- **Decision:** Arena and interrogate outcomes are applied with the recommended answer, recorded in `docs/decisions/open-questions.md` with the three lines Status, Choice, and Alternatives, and reported at the next phase gate so that the owner can reverse them. (2026-12-20, settled by the global rule that mid-run preference decisions proceed on the recommendation and stay reversible.)

### D7. Where new material goes [Decided]

- **Decision:** Stress games go to `examples/`, with rows in SPEC section 19. Gap reports, the gap summary, arena reports, the prior-art comparison, and interrogate reports go to `docs/research/`, because they explain and record and do not define. The TLA+ model, its mutants, and the probe scripts go to `tools/model/` and `tools/probes/`, because they are checks. Project skills go to `.claude/skills/`. Subagent worktrees go outside the repository, under the scratch folder, so that no check walks into them. (2026-12-20, settled by the split in specs/README.md and docs/README.md, and by the audit finding that `doc_check.py` walks every folder of the repository.)

### D8. Version numbers [Decided]

- **Decision:** Every file under `specs/` except `README.md` says "Draft 0.3" or "draft 0.3" in its first five lines at the end of the plan. `ir_version` becomes `0.3` in both places that state it, ir-schema.md and the golden example of SEMANTICS.md, only if the IR changes. (2026-12-20, settled by the convention that each document carries its draft number.)

### D9. Agent models and counts [Decided]

- **Decision:** Each pstack skill picks its models from its own Models section, with no `pstack-models.md` override. The plan runs at most ten swarm workers, at most five arena runs with at most three candidates each, and two interrogate runs. (2026-12-20, settled by the pstack defaults and the cost risk R1.)

### D10. Platform entries in the language sections [Decided]

- **Decision:** P5-1 moves "Full-information spectators", "Bot determinization", and "Watchdog and budgets" from the language sections of open-questions to its Platform section, because they are platform questions. The language entries "Logs" (Deferred) and "Track" (Open) are decided in draft 0.3. (2026-12-20, settled by the scope of section 1. The audit found these five entries in the language sections.)

---

## 3. State on 2026-12-20

### 3.1 The repository

- `main` is at `03d4afa`. `plans/` holds only this file, untracked until the plan is committed.
- `specs/komaji/` holds seven language documents of about 6,800 lines. `specs/takuza/contracts.md` and `docs/architecture.md` hold about 270 lines of platform design.
- `examples/` holds six games. `tools/grammar_cases/accept/` holds 27 cases and `reject/` holds 10.
- `tools/check.sh` prints one `OK` line per parsed file, then `33/33 as expected` for the examples and accept cases, then one line per reject case and `10/10 as expected`, then the results of `doc_check.py`, the vector check, and the type check.
- `tools/doc_check.py` walks every folder of the repository except `.venv` and `.git`, checks every relative Markdown link, and skips `http` links.
- `docs/decisions/open-questions.md` has 60 entries. In the language sections, "Logs" is Deferred, "Track" is Open, and "Full-information spectators", "Bot determinization", and "Watchdog and budgets" are "Open, platform".
- `specs/komaji/grammar.ebnf` and `specs/komaji/parts-api.d.ts` say "draft 0.2" in lower case. The other spec files say "Draft 0.2".
- `ir_version` is `0.2` in ir-schema.md line 78 and SEMANTICS.md line 1453.
- `.gitignore` holds `target/`, `.venv/`, and `__pycache__/`.

### 3.2 The pstack skills (version 0.9.185)

| Skill | Fact that shapes this plan |
| --- | --- |
| `swarm` | Fans out N workers with one brief each. Each worker needs its own writable output. Reports are `PASS`, `ISSUES`, or `BLOCKED` with evidence. |
| `arena` | Runs N candidates on one prompt with a rubric of 3 to 6 criteria, picks a base with a judge from another model family, and grafts the best parts of the others. |
| `interrogate` | Keeps only findings proven by a run. For a design, a prototype or a probe counts as a run. |
| `statechart` | Checks a TLA+ model with TLC. It finds TLC through `mise`, or through the `TLA2TOOLS` and `JAVA` variables. It does not install `mise`. |
| `create-formal-verification-skill` | Writes a project-local skill that verifies the riskiest part, with a sync commit that records which source the model matches. It says not to copy the `statechart` commands into the generated scripts. |
| `reframe` | Maps the operator's terms to the terms of neighboring fields. |

### 3.3 Limits of the checks

- No engine exists, so no game can be played. A stress game is checked for syntax by `grammar_check.py` and for meaning by a hand trace against SPEC, CHECKER, and SEMANTICS.
- `interrogate` can prove findings only with runnable artifacts: the grammar check, the vector scripts, the TLA+ model, and probe scripts.
- `doc_check.py` checks that links resolve. It does not check that a link is present. Presence is checked by `tools/research_check.py` (S7).
- `gh run list` shows one run per workflow and not its jobs. Jobs are read with `gh run view --json jobs`.
- Neither `java` nor `mise` is installed.

### 3.4 Assumptions that P0-2 runs as commands

```bash
command -v java mise || true
ls ~/.claude/plugins/cache/pstack-claude/pstack/0.9.185/skills/{swarm,arena,interrogate,statechart,reframe,create-formal-verification-skill}/SKILL.md
```

After P4-1, `time tools/model/check.sh` must stay under 5 minutes, the CI limit of D5. If it does not, lower the bounds of the CI configuration and keep the larger bounds for local runs.

---

## 4. Specification of the results

### 4.1 Project skills

- **S1** `.claude/skills/komaji-port-game/SKILL.md` exists with `name` and `description` in its front matter.
- **S2** `komaji-port-game` names `examples/<slug>.kmj` as the place of the game.
- **S3** `komaji-port-game` names `docs/research/gaps/<slug>.md` as the place of the gap report, in the format of section 4.2.
- **S4** `.claude/skills/komaji-spec-change/SKILL.md` exists with `name` and `description` in its front matter.
- **S5** `komaji-spec-change` lists the order of a spec change: SPEC.md, grammar, CHECKER, SEMANTICS, ir-schema, builtin-parts, parts-api, contracts, open-questions, grammar cases, vectors, the model, and then the checks.
- **S6** `CLAUDE.md` links to both skill files and names `tools/model/check.sh` among the checks.

### 4.2 The research table checker

`tools/research_check.py KIND PATH...` checks the tables of research reports. Each kind has fixed columns, in order.

| Kind | Columns |
| --- | --- |
| `gap` | `Id`, `Mechanic`, `Class`, `Criterion`, `Workaround in the example`, `Proposal`, `New construct`, `Decision` |
| `summary` | the `gap` columns, then `Sources`, `Fork` |
| `arena` | `Fork`, `Rubric`, `Candidates`, `Judge family`, `Base`, `Grafts`, `Decision` |
| `interrogate` | `Id`, `Finding`, `Proof`, `Resolution`, `Regression` |
| `prior-art` | `Concept`, `Ludii`, `GDL and GDL-II`, `Regular Boardgames`, `boardgame.io`, `Sources` |

- **S7** For every kind, the checker fails on a missing or reordered column, and on an empty cell, except `Workaround in the example`, `Proposal`, and `New construct` when `Class` is `covered`.
- **S8** In `gap` and `summary`, `Class` is one of `spec-change`, `built-in`, `out-of-scope`, and `covered`. `Criterion` is `common-and-finite` for `spec-change` and `built-in`, one of `free-text`, `real-time`, and `unbounded-choice` for `out-of-scope`, and `-` for `covered`.
- **S9** In a `gap` report, `Decision` is `pending` or a link to a row of `summary.md`. In `summary`, `Decision` is `pending` or a link to an open-questions entry, and `pending` is accepted only with `--allow-pending`.
- **S10** The checker passes every file in `tools/research_cases/good/` and fails every file in `tools/research_cases/bad/`, each with the error id that the case's first line names. Every error id of the checker has a bad case. Case files end in `.case`, so `doc_check.py` does not read them.

### 4.3 Stress games

- **S11** For every slug of D2, `examples/<slug>.kmj` exists, so 16 games in total.
- **S12** `tools/grammar_check.py` accepts every game with exactly one reading.
- **S13** For every slug, `docs/research/gaps/<slug>.md` exists and passes `research_check.py gap`.
- **S14** Every gap report has a section `## Hand trace` that names the SPEC, CHECKER, or SEMANTICS sections it traced.
- **S15** Every file in `examples/` has a row in SPEC section 19.

### 4.4 Gap summary and decisions

- **S16** `docs/research/gaps/summary.md` passes `research_check.py summary`, and every `<slug>#<Id>` of every gap report appears in exactly one `Sources` cell.
- **S17** Every summary row links to an open-questions entry whose Status is "Changed in 0.3" for `spec-change` and `built-in`, and "Decided in 0.3" for `out-of-scope`.
- **S18** Every open-questions entry added in draft 0.3 has the three lines Status, Choice, and Alternatives.
- **S19** Every summary row with `Fork` equal to `yes` links to an open-questions entry that links to a report in `docs/research/arena/`, and that report passes `research_check.py arena` with D3 named in `Rubric` and a judge family that differs from every candidate family.
- **S20** After the changes, every stress game contains each pattern of its `New construct` cells.
- **S21** Every new keyword is in SPEC section 3.5 and the grammar, and every new error code is in SPEC section 17 and CHECKER section 12 with the same wording. `doc_check.py` already checks both.
- **S22** A spec change that removes or renames a construct rewrites, in the same commit, every example that uses it.

### 4.5 Prior art

- **S23** `docs/research/prior-art.md` passes `research_check.py prior-art`, with one row for each of `ask`, `simultaneous`, visibility, the move tree, handles, triggers, and `flow`, and an `http` link in every `Sources` cell.

### 4.6 Formal model

- **S24** `tools/model/` holds a TLA+ model of SEMANTICS sections 6 to 9: turns, ask suspension and resumption, the trigger queue, simultaneous submissions with replacement and counters, timeouts, the move limit, and end checks.
- **S25** TLC finds no violation of `NoStaleReplace`: a submit with a counter at or below the stored one never changes the stored submission.
- **S26** TLC finds no violation of `NoEndWhileAsking`: the match never ends while a resolution waits at an ask, except by the move limit.
- **S27** TLC finds no violation of `StateIsReplay`: the model keeps the history of moves, and the state always equals the fold of `Apply` over that history. So the state is a function of the history.
- **S28** TLC finds no violation of `Progress`: from every reachable state, a decision point or the end comes within a bounded number of steps.
- **S29** Each of the four properties has a mutant in `tools/model/mutants/` that breaks it, and `tools/model/check.sh --mutants` requires TLC to report a violation of that property for that mutant.
- **S30** The witnesses `SimultaneousResolved`, `AskAnswered`, `EndedByMoveLimit`, and `TriggerRan`, and since P5-2 `EndedByClause`, `TimedOut`, `TimedOutAsk`, `TimedOutSim`, and `Replaced`, are invariants written to be violated. `tools/model/check.sh --witnesses` requires TLC to report a violation of each, which shows that the model reaches each behavior.
- **S31** The `model` job of CI runs all three modes on each push, and the formal verification skill records the commit of SEMANTICS.md that the model matches.

### 4.7 Attacks

- **S32** `docs/research/interrogate-secrecy.md` and `docs/research/interrogate-determinism.md` pass `research_check.py interrogate`, and every `Proof` cell links to a script in `tools/probes/`.
- **S33** Every finding's `Resolution` links to a spec section that changed, or to an open-questions entry that accepts the finding with its reason.
- **S34** Every fixed finding's `Regression` names a grammar case, a vector check, a model property, or a probe script, and `tools/check.sh` or `tools/model/check.sh` runs it.
- **S35** For every fixed finding, reverting the fix makes `tools/check.sh` or `tools/model/check.sh` fail. `tools/revert_check.sh <commit>` checks this in a temporary worktree outside the repository.

### 4.8 Draft 0.3 and matching documents

- **S36** Every file under `specs/` except `README.md` says draft 0.3 in its first five lines, in any letter case.
- **S37** No entry in the language sections of open-questions (Syntax, Types, Rules semantics, Visibility, Views, Custom parts) has status Open or Deferred.
- **S38** README.md says draft 0.3 and counts 16 reference games.
- **S39** Every script in `tools/` and `tools/model/` is named in `tools/README.md`, and every folder in `docs/` is named in `docs/README.md`.
- **S40** The final push of `draft-0.3` passes the jobs `check` and `model`, and `main` after the merge passes them too.
- **S41** The merge commit on `main` has two parents, and the second is the last commit of `draft-0.3`.

### 4.9 Files that the plan adds or changes

| Kind | Paths |
| --- | --- |
| Project skills | `.claude/skills/komaji-port-game/SKILL.md`, `.claude/skills/komaji-spec-change/SKILL.md`, `.claude/skills/<formal verification skill>/` |
| Checks | `tools/research_check.py`, `tools/research_cases/`, `tools/revert_check.sh`, `tools/model/`, `tools/probes/`, `tools/check.sh`, `tools/doc_check.py`, `tools/README.md`, `.github/workflows/check.yml`, `.gitignore` |
| Examples | ten new files in `examples/`, and rewrites of existing ones (S22) |
| Research | `docs/research/gaps/*.md`, `docs/research/arena/*.md`, `docs/research/prior-art.md`, `docs/research/interrogate-*.md` |
| Specs | files under `specs/komaji/`, and `specs/takuza/contracts.md` if the protocol changes |
| Records | `docs/decisions/open-questions.md`, `docs/README.md`, `CLAUDE.md`, `README.md`, `plans/komaji-draft-0-3.md` |

Files in `tools/` and `tools/probes/` are limited to the extensions `.py`, `.sh`, `.tla`, `.cfg`, `.case`, `.kmj`, `.md`, and `.txt`, so that no engine code hides there.


### 4.10 Facts found during the run

The run added these claims. Each has a goal or a check in section 5.3.

- **S42** `tools/check.sh` runs every probe in `tools/probes/`, and every probe exits 0. A probe exits 1 while its defect is present.
- **S43** No statement runs while a resolution waits at an ask. The TLA+ model has no property for it, so `tools/probes/determinism/ask_wait.py` and `ask_wait_guard.py` check the guards of SEMANTICS sections 5.2, 7.2, and 9.2.
- **S44** `tools/revert_check.sh` reverts a commit at its own position and exits 0 when a check that passed fails. It exits 1 for a commit that no check guards, such as `ce9d717`.
- **S45** `tools/check.sh` runs the research checks of `G-03-RESEARCH`, so every push checks the reports.
- **S46** Every example follows the writing rules of `komaji-port-game`: no comments, two-space indentation, labels on the game and on each action, and a view. `doc_check.py` checks them.

---

## 5. Goals

`BASE` is `$(git merge-base draft-0.3 main)`, computed before the merge. When a goal fails, report which command failed and its output.

### 5.1 Structure and data

#### G-03-CHECK

```bash
out=$(tools/check.sh); rc=$?
accept=$(( $(ls examples/*.kmj | wc -l) + $(ls tools/grammar_cases/accept/*.kmj | wc -l) ))
reject=$(ls tools/grammar_cases/reject/*.kmj | wc -l)
echo "$out" | grep -E '^[0-9]+/[0-9]+ as expected$'
test $rc -eq 0 && echo "$out" | grep -qx "$accept/$accept as expected" && echo "$out" | grep -qx "$reject/$reject as expected"
```

Passes when the last command exits 0. The run added a second command, which checks that every part of `tools/check.sh` ran and that the probe count equals the number of probes:

```bash
for line in '0 problems,' 'computed vector values appear in SEMANTICS.md' 'selftest: 0 failures' 'parts-api.d.ts type-checks' "$(ls tools/probes/*/*.py | wc -l) probes run"; do echo "$out" | grep -q "$line" || echo "check.sh: no line with $line"; done
```

It passes when it prints nothing.

#### G-03-GAMES

```bash
for s in hanabi love_letter mahjong_calls holdem codenames diplomacy_orders catan chess go pandemic_lite; do
  test -f "examples/$s.kmj" || echo "missing examples/$s.kmj"
  test -f "docs/research/gaps/$s.md" || echo "missing docs/research/gaps/$s.md"
  grep -q '^## Hand trace' "docs/research/gaps/$s.md" 2>/dev/null || echo "no hand trace in $s"
done
test "$(ls examples/*.kmj | wc -l)" -eq 16 || echo "example count is not 16"
```

Passes when the output is empty. The slugs follow D2 as decided.

#### G-03-RESEARCH

```bash
.venv/bin/python -I tools/research_check.py gap $(ls docs/research/gaps/*.md | grep -v '/summary.md$')
.venv/bin/python -I tools/research_check.py summary docs/research/gaps/summary.md
.venv/bin/python -I tools/research_check.py arena docs/research/arena/*.md
.venv/bin/python -I tools/research_check.py prior-art docs/research/prior-art.md
.venv/bin/python -I tools/research_check.py interrogate docs/research/interrogate-*.md
```

Passes when every command exits 0. Before P3-1, the summary command runs with `--allow-pending`. A command whose files do not exist yet is skipped until the task that writes them.

#### G-03-RESEARCH-SELFTEST

```bash
.venv/bin/python -I tools/research_check.py --selftest tools/research_cases
```

Passes when it exits 0. The self-test passes every good case, fails every bad case with the error id on the case's first line, and fails when an error id of the checker has no bad case.

#### G-03-MODEL

```bash
tools/model/check.sh && tools/model/check.sh --mutants && tools/model/check.sh --witnesses
```

Passes when all three exit 0. The first prints "No error has been found" and a state count above 0. The second requires the expected violation from each mutant. The third requires a violation of each witness.

#### G-03-MODEL-SYNC

```bash
skill=$(ls -d .claude/skills/*verif*/ | head -1)
synced=$(grep -oE 'sync commit: [0-9a-f]{7,40}' "$skill/SKILL.md" | awk '{print $3}')
git merge-base --is-ancestor "$(git log -1 --format=%H -- specs/komaji/SEMANTICS.md)" "$synced"
```

Passes when the last command exits 0, so the model is synced at or after the last change to SEMANTICS.md.

#### G-03-OPEN

```bash
awk '/^## (Syntax|Types|Rules semantics|Visibility|Views|Custom parts)$/{on=1;next} /^## /{on=0} on' docs/decisions/open-questions.md | grep -cE 'Status\.\*\* (Open|Deferred)'
```

Passes when it prints 0. On 2026-12-20 it prints 5 (section 3.1).

#### G-03-DRAFT

```bash
for f in $(git ls-files specs | grep -v '/README.md$'); do head -5 "$f" | grep -qi 'draft 0\.3' || echo "$f"; done
```

Passes when the output is empty.

#### G-03-DOCS

```bash
grep -qi 'draft 0\.3' README.md || echo "README.md: draft"
grep -qE '(16|Sixteen) reference games' README.md || echo "README.md: game count"
for f in $(git ls-files tools | grep -E '\.(py|sh)$'); do grep -q "$(basename "$f")" tools/README.md || echo "tools/README.md: $f"; done
for d in $(git ls-files docs | awk -F/ 'NF>2{print $2}' | sort -u); do grep -q "$d/" docs/README.md || echo "docs/README.md: $d"; done
grep -q '.claude/skills/komaji-port-game/SKILL.md' CLAUDE.md || echo "CLAUDE.md: port skill"
grep -q '.claude/skills/komaji-spec-change/SKILL.md' CLAUDE.md || echo "CLAUDE.md: spec skill"
grep -q 'tools/model/check.sh' CLAUDE.md || echo "CLAUDE.md: model check"
```

Passes when the output is empty.

#### G-03-NO-IMPL

```bash
git diff --name-only "$BASE" draft-0.3 | grep -vE '^(specs/|docs/|examples/|tools/|\.claude/skills/|plans/|\.github/workflows/check\.yml$|\.gitignore$|README\.md$|CLAUDE\.md$)'
git diff --name-only "$BASE" draft-0.3 -- tools | grep -vE '\.(py|sh|tla|cfg|case|kmj|md|txt)$'
git status --porcelain
```

Passes when all three print nothing. It runs on `draft-0.3` before the merge. The third command also catches untracked files, such as TLC traces.

#### G-03-CI

```bash
branch=${1:-draft-0.3}
id=$(gh run list --branch "$branch" --commit "$(git rev-parse "$branch")" --workflow check.yml --json databaseId --jq '.[0].databaseId')
test -n "$id" && gh run watch "$id" --exit-status >/dev/null
gh run view "$id" --json jobs --jq '[.jobs[] | select(.conclusion=="success") | .name] | sort | join(",")'
```

Passes when the last command prints `check,model`. Before P4-1, it prints `check`. The job `model` must run all three modes:

```bash
for mode in 'tools/model/check.sh$' 'tools/model/check.sh --mutants' 'tools/model/check.sh --witnesses'; do grep -qE "$mode" .github/workflows/check.yml || echo "check.yml: $mode"; done
```

It passes when it prints nothing.

#### G-03-REVERT

```bash
tools/revert_check.sh ce9d717; test $? -eq 1 || echo "revert_check: ce9d717 should change no check"
for c in 98f57ad 808203a b282a41 47cc1dc c37c880 50647e5 30f4670 ec1a71d a23bc8d 0a504db 6f18e3c 2b9f2b9 91216e5 2595263 3afac3e; do tools/revert_check.sh "$c" >/dev/null || echo "no regression check for $c"; done
```

Passes when it prints nothing. The commits are the fixes of the 15 interrogate findings S1 to S8 and D1 to D7.

#### G-03-MERGE

```bash
test "$(git rev-list --parents -1 main | wc -w)" -eq 3 && test "$(git rev-list --parents -1 main | awk '{print $3}')" = "$(git rev-parse draft-0.3)"
```

Passes when it exits 0.

#### G-03-RECORD

```bash
sed -n '/^## 9\./,/^## 10\./p' plans/komaji-draft-0-3.md | grep -c ': (P'
sed -n '/^### 5\.3/,/^## 6\./p' plans/komaji-draft-0-3.md | grep -c 'None yet'
```

Passes when both print 0, so no placeholder is left in the record.

### 5.2 Checks that the plan adds

| Check | What it decides | Main task |
| --- | --- | --- |
| `tools/research_check.py` | The columns, classes, criteria, links, and sources of every research report. | P1-1 |
| `tools/research_cases/good/`, `bad/` | One good case per kind, and one bad case per error id. | P1-1 |
| `tools/doc_check.py` exclusions | It skips `*.case` files. | P1-1 |
| `tools/revert_check.sh` | Reverting a commit makes a check fail, in a temporary worktree outside the repository. | P4-4 |
| `tools/model/` | The four properties, their mutants, and the four witnesses. | P4-1 |
| `tools/probes/` | One probe per interrogate finding. | P4-2, P4-3 |
| SPEC section 19 check in `tools/check.sh` | Every `examples/*.kmj` file has a row. | P3-4 |

When a check fails, find the cause. Do not loosen the check. Report a conflict with the specs to the owner.

Machines check the syntax of every game, the consistency of every document, the shape and links of every research report, the execution model, and every fixed finding. The meaning of a game is checked by a hand trace that each gap report must contain, because no engine exists. Readability, fun, and the fit of a mapping go to section 8.

### 5.3 Coverage table

| S | Aspect | Goal or check | How to break it | Task |
| --- | --- | --- | --- | --- |
| S1 | Normal | `research_check.py --skill .claude/skills/komaji-port-game/SKILL.md` | Delete the `description` line | P1-2 |
| S2 | Real path | `G-03-GAMES` finds the games that the P2-2 workers wrote with the skill | Point the skill at another folder | P1-2, P2-2 |
| S3 | Real path | `G-03-GAMES` and `G-03-RESEARCH` find the reports that the workers wrote | Point the skill at another folder | P1-2, P2-2 |
| S4 | Normal | `research_check.py --skill .claude/skills/komaji-spec-change/SKILL.md` | Delete the `name` line | P1-3 |
| S5 | Real path | `G-03-CHECK` passes after every spec commit of P3-3 and P4-4 | Skip the error table step, and `doc_check.py` reports a wording mismatch | P1-3, P3-3 |
| S6 | Doc agreement | `G-03-DOCS` | Delete the link from CLAUDE.md | P1-3, P4-1 |
| S7 | Data integrity | `G-03-RESEARCH-SELFTEST` | Make the column check accept any order | P1-1 |
| S8 | Data integrity | `G-03-RESEARCH-SELFTEST` | Accept the class `maybe` | P1-1 |
| S9 | Data integrity | `G-03-RESEARCH-SELFTEST` | Accept `pending` without `--allow-pending` | P1-1 |
| S10 | Self-test | `G-03-RESEARCH-SELFTEST` | Delete one bad case, and the self-test reports an error id without a case | P1-1 |
| S10 | Side effect | `G-03-CHECK`, because `doc_check.py` skips `.case` files | Rename a case to `.md` | P1-1 |
| S11 | Normal | `G-03-GAMES` | Leave one slug out | P2-2 |
| S12 | Normal | `G-03-CHECK` | Write an ambiguous `if` in a layout | P2-2 |
| S12 | Boundary | `G-03-CHECK` runs the ambiguous grammar of `tools/grammar_cases/ambiguous/` with `--expect-fail` | Run the parser with `ambiguity='resolve'` | P2-2, P5-2 |
| S13 | Data integrity | `G-03-GAMES`, `G-03-RESEARCH` | Delete one report | P2-2 |
| S14 | Data integrity | `G-03-GAMES`, and `G-03-RESEARCH` gap mode requires a link to SPEC, CHECKER, or SEMANTICS in the hand trace | Replace the hand trace with one word | P2-2, P5-2 |
| S15 | Doc agreement | the SPEC section 19 check in `G-03-CHECK` | Drop one row from section 19 | P3-4 |
| S16 | Data integrity | `G-03-RESEARCH` summary mode | List one source twice | P2-3 |
| S17 | Data integrity | `G-03-RESEARCH` summary mode follows each link and reads the Status | Leave a `spec-change` entry at Open | P3-1, P3-3 |
| S18 | Data integrity | `G-03-RESEARCH` summary mode checks the three lines of each linked entry | Delete an Alternatives line | P3-1 |
| S19 | Data integrity | `G-03-RESEARCH` arena mode, and summary mode follows `Fork` rows to arena reports | Give the judge the candidates' family | P3-2 |
| S20 | Normal | `G-03-RESEARCH` gap mode greps each `New construct` pattern in its game | Leave a game on its workaround | P3-4 |
| S21 | Data integrity | `doc_check.py` inside `G-03-CHECK` | Add a keyword to the grammar only | P3-3 |
| S22 | Real path | `G-03-CHECK` after every commit of P3-3 | Remove a construct without rewriting its examples | P3-3 |
| S23 | Data integrity | `G-03-RESEARCH` prior-art mode | Leave a cell empty, or a row without an `http` link | P2-1 |
| S23 | Content | §8 (Why a command cannot decide: whether a mapping between two fields is apt is a judgment of meaning) | — | — |
| S24 | Normal | `G-03-MODEL` witnesses mode, with witnesses for timeouts, replacement, and ending by a clause | Remove the simultaneous actions or `TimeOut` from `Next`, and a witness is no longer violated | P4-1, P5-2 |
| S25 | Safety | `G-03-MODEL` | Let a lower counter replace the stored submission | P4-1 |
| S26 | Safety | `G-03-MODEL` | Allow the end check while asking | P4-1 |
| S27 | Safety | `G-03-MODEL` | Add a nondeterministic branch to `Apply` | P4-1 |
| S28 | Liveness | `G-03-MODEL` | Remove the rule that ends a turns node after a full cycle without a move | P4-1 |
| S29 | Self-test | `G-03-MODEL` mutants mode | Make one mutant equal to the model | P4-1 |
| S30 | Reachability | `G-03-MODEL` witnesses mode | Remove the move limit from the model | P4-1 |
| S31 | Real path | `G-03-CI` prints `check,model`, and `G-03-MODEL-SYNC` | Remove the job, or change SEMANTICS.md without resyncing | P4-1, P4-4 |
| S32 | Data integrity | `G-03-RESEARCH` interrogate mode, and `doc_check.py` for the probe links | Link a proof to a missing script | P4-2, P4-3 |
| S33 | Data integrity | `G-03-RESEARCH` interrogate mode | Leave a Resolution empty | P4-4 |
| S34 | Real path | `G-03-CHECK` counts the probes that `tools/check.sh` runs, and `G-03-RESEARCH` interrogate mode accepts only a probe, a grammar case, or a model property that a runner runs | Remove the probe loop from `tools/check.sh`, or name `the` as a regression | P4-4, P5-2 |
| S35 | Real path | `tools/revert_check.sh <fix>` exits 0 for every fix commit | Make a fix that its artifact does not detect | P4-4 |
| S36 | Normal | `G-03-DRAFT` | Leave `grammar.ebnf` at draft 0.2 | P5-1 |
| S37 | Normal | `G-03-OPEN` | Leave Logs deferred | P5-1 |
| S38 | Doc agreement | `G-03-DOCS` | Leave "Six reference games" in README.md | P5-1 |
| S39 | Doc agreement | `G-03-DOCS` | Add a script without a README row | P5-1 |
| S40 | Real path | `G-03-CI` on `draft-0.3` and on `main` | Push a commit that breaks a grammar case | P5-3 |
| S41 | Normal | `G-03-MERGE` | Merge with fast-forward | P5-3 |
| S42 | Real path | `G-03-CHECK` counts the probes | Make one probe exit 1 | P4-4 |
| S43 | Safety | `tools/probes/determinism/ask_wait.py` and `ask_wait_guard.py` in `G-03-CHECK` | Remove the guard of SEMANTICS section 9.2 | P4-3 |
| S44 | Self-test | `G-03-REVERT` requires exit 1 for `ce9d717` | Make `revert_check.sh` exit 0 always | P4-4 |
| S45 | Real path | `G-03-CHECK`, because `tools/check.sh` runs the commands of `G-03-RESEARCH` | Leave a gap row on a wrong class | P5-2 |
| S46 | Doc agreement | `doc_check.py` inside `G-03-CHECK` | Add a comment line to an example | P5-2 |

Coverage check, run after P0 and in P5-2. Both commands print nothing and 0:

```bash
diff <(sed -n '/^## 4\./,/^## 5\./p' plans/komaji-draft-0-3.md | grep -oE '\*\*S[0-9]+\*\*' | tr -d '*' | sort -u) \
     <(sed -n '/^### 5\.3/,/^## 6\./p' plans/komaji-draft-0-3.md | grep -oE '^\| S[0-9]+' | tr -d '| ' | sort -u)
sed -n '/^## 8\./,/^## 9\./p' plans/komaji-draft-0-3.md | grep '^- ' | grep -vc 'Why a command cannot decide:'
```

The independent audit of the first version found 31 problems, and every one is taken into this version: commands moved out of tables (A1), the corrected facts of section 3.1 and D10 (A2, A9), case files that `doc_check.py` skips and worktrees outside the repository (A3), `pending` decisions and links to summary rows (A4), the order of the phase 1 tasks and of P4-2 after P4-1 (A5, A7), example rewrites in the same commit (A6), job names in `G-03-CI` (A8), the file list of `G-03-DRAFT` (A10), the download of D4 and the CI install of D5 (A11), witnesses (B1), error ids per bad case and good cases (B2), presence checks in `research_check.py` (B3), the `Sources` column and Status checks (B4), the `New construct` column (B5), prior-art completeness (B6), `revert_check.sh` (B7), slug-based checks (B8), the hand trace section (B9), the allow list and the clean status in `G-03-NO-IMPL` (B10), `.gitignore` for TLC output (B11), `G-03-MODEL-SYNC` (B12), one mutant per property and `StateIsReplay` (B13), the checks of D1, D5, D6, D7, D8, and D9 (C1), the `Criterion` column and the arena columns (C2), the commands of section 3.4 (C3), `G-03-DOCS` (C4), and `G-03-RECORD` with the plan committed before P0-2 (C5).

An independent audit in P5-2 ran every goal on `6181f32`, replayed `tools/check.sh` at each of the 114 commits of the branch, reverted each fix at its own position, and broke copies of the tree. It found these gaps. The ones taken became checks in P5-2:

- Taken: a hand trace with no spec link passed (S14). `research_check.py` gap mode now requires one.
- Taken: `ambiguity='resolve'` passed every case (S12). An ambiguous grammar case now fails it.
- Taken: any word passed as a regression, and removing the probe loop changed nothing (S34). Regressions must name a probe or grammar case that a runner runs, or a model property, and `G-03-CHECK` counts the probes.
- Taken: removing `TimeOut` from the model kept every mode green (S24). New witnesses cover timeouts, replacement, and ending by a clause.
- Taken: a gap row could stay `pending` without `--allow-pending`, which also skipped S20. Gap mode now needs the flag for `pending`.
- Taken: a changed gap row with `-` as its new construct checked nothing (S20). Such a row now needs a pattern or `rule-only`.
- Taken: only the linked open-questions entries were checked for three lines (S18). `doc_check.py` now checks every entry with a 0.3 status.
- Taken: `G-03-CHECK` read only the exit code and the grammar counts. It now checks every summary line of `tools/check.sh`, and `tools/check.sh` runs the research checks (S45).
- Taken: the model job could drop a mode unnoticed (S31). `G-03-CI` greps the three modes.
- Taken: no command listed the fixes for S35. `G-03-REVERT` runs `revert_check.sh` on each fix and checks its exit 1 on `ce9d717`.
- Taken: an arena row could name a base outside its candidates (S19). Arena mode checks it.
- Taken: the writing rules of the examples had no check (section 8). `doc_check.py` checks them (S46).
- Taken: the port-game skill still said "draft 0.2", and so did docs/architecture.md, which draft 0.3 changed. Both are updated.
- Taken: the probe witness games in `tools/probes/secrecy/cases/` ran through no check. `tools/check.sh` parses them.
- Not taken: the skill paths of S2, S3, and S5 are not grepped. `G-03-GAMES` found every game and report that the workers wrote with the skill, which is the real path, and the skill files pass `--skill`.
- Not taken: `G-03-DOCS` matches script names by substring, and `G-03-OPEN` names the language sections. No script name is a substring of another one, and the section list follows open-questions.md, which the plan keeps.
- Not taken: the defects D01 to D18 of the gap summary have no claim of their own. Each names the commit that fixed it, and the audit confirmed that every such commit is on the branch and changes `specs/`.
- Not taken: the three game fixes that the hand traces found (`0d71ea6`, `ce9d717`, `3f06db8`) have no regression check. Without an engine, the meaning of a game is checked by hand, and section 8 hands this over.
- Not taken: the links of prior-art.md are not checked on each push, because CI should not depend on outside sites. A run on 2026-12-21 opened all 26 links with status 200.

---

## 6. Phases and tasks

- A task's condition is a goal of section 5 or a command with one outcome.
- Status reports name each check: "check.sh: pass. Model: pass. CI: check, model. Readability: not reviewed."
- Commits are task-sized or smaller. Commit messages are in English.
- At each phase gate, run the goals named in the gate, push `draft-0.3`, and run `G-03-CI` before the next phase.

### Phase 0: decisions and setup

| Id | Task | Done when |
| --- | --- | --- |
| P0-1 | Settle D1 to D10 with the owner and write them into this file. If D4 is declined, delete what D4 says to delete. | `grep -c '^### D[0-9]*\. .*\[Decided\]' plans/komaji-draft-0-3.md` is 10, `grep -c '^### D[0-9]*\. .*\[Open\]' plans/komaji-draft-0-3.md` is 0, and `grep -c '^- \*\*Decision:' plans/komaji-draft-0-3.md` is 10. |
| P0-2 | Cut `draft-0.3` from `main`, which holds this plan. Run the commands of section 3.4. Record the start commit and the counts of `G-03-CHECK` in section 9. | `git rev-parse --verify draft-0.3` succeeds, `git merge-base --is-ancestor main draft-0.3` succeeds, `git log -1 --format=%H -- plans/komaji-draft-0-3.md` is an ancestor of `draft-0.3`, and `G-03-CHECK` passes. |

### Phase 1: levers

| Id | Task | Done when |
| --- | --- | --- |
| P1-1 | Write `tools/research_check.py` with the kinds of section 4.2 and a `--skill` mode for front matter, its cases in `tools/research_cases/`, the `.case` exclusion in `tools/doc_check.py`, and its rows in `tools/check.sh` and `tools/README.md`. | `G-03-RESEARCH-SELFTEST` and `G-03-CHECK` pass. Making the class check accept any value makes the self-test fail, and the commit message says so. |
| P1-2 | Write the `komaji-port-game` skill, and link it from `CLAUDE.md`. | `research_check.py --skill` passes on it, the paths in the skill equal those that `G-03-GAMES` reads, and `G-03-CHECK` passes. |
| P1-3 | Write the `komaji-spec-change` skill, and link it from `CLAUDE.md`. | `research_check.py --skill` passes on it, and `G-03-CHECK` passes. |
| P1-G | Phase gate. | `G-03-CHECK`, `G-03-RESEARCH-SELFTEST`, `G-03-NO-IMPL`, `G-03-CI`. |

### Phase 2: exploration

| Id | Task | Done when |
| --- | --- | --- |
| P2-1 | Run `/reframe` on the concepts of S23 and write `docs/research/prior-art.md`. | `research_check.py prior-art` passes and `G-03-CHECK` passes. |
| P2-2 | Run `/swarm` with ten workers, one per slug of D2, each in a worktree outside the repository. Each worker follows `komaji-port-game`, sets every `Decision` to `pending`, and changes no spec. | `G-03-GAMES` prints nothing, `research_check.py gap` passes on the ten reports, and `G-03-CHECK` passes. |
| P2-3 | Merge the ten reports into `docs/research/gaps/summary.md`, one row per root cause, classified by D3, and link each game row to its summary row. | `research_check.py summary --allow-pending` passes, and `research_check.py gap` passes on the ten reports. |
| P2-G | Phase gate, with the gap summary reported to the owner. | `G-03-CHECK`, `G-03-GAMES`, the P2-3 commands, `G-03-NO-IMPL`, `G-03-CI`. |

### Phase 3: decisions

| Id | Task | Done when |
| --- | --- | --- |
| P3-1 | Write an open-questions entry for every summary row, with Status Open and the three lines of S18, and link each row to it. | `research_check.py summary` without `--allow-pending` reports only `R011`, the Status check of S17 that P3-3 completes, and `R015`, the arena link of S19 that P3-2 completes. |
| P3-2 | Run `/arena` once per row with `Fork` equal to `yes`, at most five runs. Save each report to `docs/research/arena/<fork>.md` and link it from its open-questions entry. | `research_check.py arena` passes on every report, and `G-03-CHECK` passes. |
| P3-3 | Apply the decisions with `komaji-spec-change`, one fork per commit. Each commit rewrites the examples that the change affects, recomputes the vectors when the state encoding changes, and sets the entry's Status to "Changed in 0.3" or "Decided in 0.3". | `G-03-CHECK` passes after each commit, and `G-03-RESEARCH` passes at the end. |
| P3-4 | Rewrite the stress games to use the new features, add their rows to SPEC section 19, and add the section 19 check to `tools/check.sh`. | `G-03-CHECK` and `G-03-RESEARCH` pass. |
| P3-G | Phase gate, with the decisions reported to the owner (D6). | `G-03-CHECK`, `G-03-GAMES`, `G-03-RESEARCH`, `G-03-NO-IMPL`, `G-03-CI`. |

### Phase 4: attacks

| Id | Task | Done when |
| --- | --- | --- |
| P4-1 | Install the D4 tools. Write the TLA+ model of S24 with `/create-formal-verification-skill`, check it with `/statechart`, add the mutants, the witnesses, `tools/model/check.sh`, the `model` CI job of D5, and the TLC output patterns in `.gitignore`. Name the model check in `CLAUDE.md` and `tools/README.md`. | `G-03-MODEL` and `G-03-MODEL-SYNC` pass, `time tools/model/check.sh` is under 5 minutes, and `git status --porcelain` prints nothing after the run. |
| P4-2 | Run `/interrogate` on secrecy: SPEC section 14, CHECKER section 9, SEMANTICS section 11, with the model as one of the probes. Write `docs/research/interrogate-secrecy.md` and the probes in `tools/probes/secrecy/`. | `research_check.py interrogate` passes on the report, with `Resolution` and `Regression` set to `pending` until P4-4. |
| P4-3 | Run `/interrogate` on determinism: SEMANTICS sections 2 to 10. Write `docs/research/interrogate-determinism.md` and the probes in `tools/probes/determinism/`. | Same as P4-2. |
| P4-4 | Write `tools/revert_check.sh`. Fix every verified finding with `komaji-spec-change`, one finding per commit, with its regression artifact. Resync the model after any change to SEMANTICS.md. | `G-03-CHECK`, `G-03-MODEL`, `G-03-MODEL-SYNC`, and `G-03-RESEARCH` pass with no `pending` left, and `tools/revert_check.sh` exits 0 for every fix commit. |
| P4-G | Phase gate. | `G-03-CHECK`, `G-03-MODEL`, `G-03-MODEL-SYNC`, `G-03-RESEARCH`, `G-03-NO-IMPL`, and `G-03-CI` printing `check,model`. |

### Phase 5: finish

| Id | Task | Done when |
| --- | --- | --- |
| P5-1 | Set draft 0.3 on every spec file. Decide Logs and Track. Move the three platform entries (D10). Update README.md, docs/README.md, tools/README.md, and the first sentence of SPEC section 19. | `G-03-DRAFT` and `G-03-DOCS` print nothing, and `G-03-OPEN` is 0. |
| P5-2 | Coverage audit. Add to the coverage table any fact found during the work. Recheck each item of section 8, and turn into a check whatever a command can decide. Ask an independent subagent to list claims without a check and hand-off items that a command can decide. | Both coverage commands print nothing and 0, and the audit's findings and their handling replace "None yet" at the end of section 5.3. |
| P5-3 | Final gate. Fill section 9. Merge `draft-0.3` into `main` with `--no-ff`, push, and give section 8 to the owner. | Every goal of section 5 passes on `draft-0.3` before the merge, `G-03-MERGE` passes, `G-03-CI main` prints `check,model`, and `G-03-RECORD` prints 0 and 0. |

---

## 7. Dependencies and parallel work

Tasks in one phase whose dependencies are done and whose files do not overlap run in separate worktrees outside the repository.

| Id | Depends on | Files |
| --- | --- | --- |
| P0-1 | none | `plans/komaji-draft-0-3.md` |
| P0-2 | P0-1 | `plans/komaji-draft-0-3.md` (section 9) |
| P1-1 | P0-2 | `tools/research_check.py`, `tools/research_cases/`, `tools/doc_check.py`, `tools/check.sh`, `tools/README.md` |
| P1-2 | P1-1 | `.claude/skills/komaji-port-game/`, `CLAUDE.md` |
| P1-3 | P1-2 | `.claude/skills/komaji-spec-change/`, `CLAUDE.md` |
| P2-1 | P1-G | `docs/research/prior-art.md` |
| P2-2 | P1-G, D2, D3 | `examples/<slug>.kmj` and `docs/research/gaps/<slug>.md`, one slug per worker |
| P2-3 | P2-2, D3 | `docs/research/gaps/` |
| P3-1 | P2-G | `docs/decisions/open-questions.md`, `docs/research/gaps/summary.md` |
| P3-2 | P3-1 | `docs/research/arena/`, `docs/decisions/open-questions.md` |
| P3-3 | P3-2 | `specs/`, `examples/`, `docs/decisions/open-questions.md`, `tools/grammar_cases/`, `tools/vectors/` |
| P3-4 | P3-3 | `examples/`, `specs/komaji/SPEC.md` section 19, `tools/check.sh` |
| P4-1 | P3-G, D4, D5 | `tools/model/`, `.claude/skills/<formal verification skill>/`, `.github/workflows/check.yml`, `.gitignore`, `CLAUDE.md`, `tools/README.md` |
| P4-2 | P4-1 | `docs/research/interrogate-secrecy.md`, `tools/probes/secrecy/` |
| P4-3 | P4-1 | `docs/research/interrogate-determinism.md`, `tools/probes/determinism/` |
| P4-4 | P4-2, P4-3 | `tools/revert_check.sh`, `specs/`, `docs/decisions/open-questions.md`, `docs/research/interrogate-*.md`, `tools/`, `tools/model/`, the formal verification skill |
| P5-1 | P4-G | `specs/`, `docs/decisions/open-questions.md`, `README.md`, `docs/README.md`, `tools/README.md` |
| P5-2 | P5-1 | `plans/komaji-draft-0-3.md`, checks named by the audit |
| P5-3 | P5-2 | `plans/komaji-draft-0-3.md` (section 9) |

P2-1 runs in parallel with P2-2. P4-2 and P4-3 run in parallel. The phase 1 tasks run in order, because each later one needs the earlier one's file or touches `CLAUDE.md`. Spec edits stay in P3-3 and P4-4, one writer at a time, because every fork touches SPEC.md.

---

## 8. Hand-off to the owner

The plan covers what a command can decide. The owner reviews the rest.

- Read two or three of the rewritten stress games and judge whether a creator would find them natural to write. `doc_check.py` already checks the writing rules of the port-game skill. — Why a command cannot decide: readability for a human author is a judgment, and no metric stands in for it.
- Read the hand traces of one or two gap reports against their games. The traces found and fixed three game errors (`0d71ea6`, `ce9d717`, `3f06db8`). — Why a command cannot decide: no engine exists, so whether a game means what its rules say is checked by reading.
- Review the out-of-scope rows of the gap summary and confirm that D3 drew the line where the owner wants it. — Why a command cannot decide: `research_check.py` checks that each row names a criterion, but whether the criterion fits the product is a product choice.
- Skim `docs/research/prior-art.md` and judge whether the mappings are apt. Every link opened on 2026-12-21. — Why a command cannot decide: whether two concepts from different fields match is a judgment of meaning.
- Review each arena decision at the phase gate and reverse any that does not fit the intended language. — Why a command cannot decide: the arena judge scores against a rubric, and the rubric cannot hold every intent of the owner.

---

## 9. Record

Only these four kinds of line.

- Start: `draft-0.3` cut from `main` at `a48b38a` on 2026-12-20. `G-03-CHECK` passes with `33/33 as expected` and `10/10 as expected`. `java` and `mise` are absent, and the six pstack skill files exist.
- Phase gates: P1-G pushed `e6e78b2`, CI run 50632412871 passed `check`. P2-G pushed `9bb2a37`, CI run 50634786562 passed `check`. P3-G pushed `3f06db8`, CI run 50653357785 passed `check`. P4-G pushed `b3bc500`, CI run 50665544778 passed `check` and `model`.
- Changed outputs: outside section 4.9, `tools/grammar_cases/` gained the cases of the grammar changes of P3-3 and the ambiguity self-test of P5-2, `tools/vectors/` was recomputed for the tokens of S3, and `docs/architecture.md` follows the spectator rule of S08 (`9bbb84c`) and says draft 0.3.
- End: `draft-0.3` merges into `main` with `--no-ff` after every goal of section 5 passed on it. Draft 0.3 settles every language question, has sixteen reference games, a checked TLA+ model, and 27 probes that guard the fixes of 15 interrogate findings.

---

## 10. Risks

- **R1. Cost of the fan-out.** Ten swarm workers, up to five arenas, and two interrogate runs spawn many agents. Mitigation: D9 fixes the counts, and each phase gate reports to the owner before the next phase starts.
- **R2. Spec drift between parallel workers.** Workers that change the specs at once would conflict. Mitigation: the swarm workers change no spec, and spec edits stay in P3-3 and P4-4, one writer at a time.
- **R3. Language growth without a rule.** Each gap can tempt a new feature. Mitigation: D3 is a column of every gap row and a criterion of every arena rubric, and the owner reviews the out-of-scope rows.
- **R4. State explosion in TLC.** The model may not finish within the CI limit. Mitigation: small bounds in CI and larger bounds locally (section 3.4). The witnesses fail if the bounds are too small to reach a behavior.
- **R5. Findings that cannot be run.** Without an engine, some interrogate findings cannot be proven and are dropped. Mitigation: P4-1 lands before P4-2 and P4-3, so that the model serves as a probe. Dropped findings are listed in the interrogate reports with the reason.
- **R6. Hand-checked meaning.** A stress game can parse and still mean something wrong. Mitigation: each gap report must have a hand trace, and the audit in P5-2 samples games against SEMANTICS.
- **R7. Downloads.** The JDK and `tla2tools.jar` come from the network. Mitigation: D4 asks the owner first, and both files are checked against their published SHA-256.
