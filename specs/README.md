# Specs

This folder holds the normative documents: what every implementation of Komaji and Takuza must do. If a statement here and anything elsewhere disagree, this folder decides.

| Folder | Defines |
| --- | --- |
| [komaji/](komaji/) | The Komaji language. |
| [takuza/](takuza/) | The contracts between the parts of the Takuza platform. |

## Order of authority

1. [komaji/SPEC.md](komaji/SPEC.md) defines what each construct means.
2. [komaji/grammar.ebnf](komaji/grammar.ebnf) defines the surface syntax.
3. [komaji/CHECKER.md](komaji/CHECKER.md), [komaji/SEMANTICS.md](komaji/SEMANTICS.md), and [komaji/ir-schema.md](komaji/ir-schema.md) define the procedures and the data formats that follow from SPEC.md. Where one of them disagrees with SPEC.md, it has a bug.
4. [komaji/builtin-parts.md](komaji/builtin-parts.md) and [komaji/parts-api.d.ts](komaji/parts-api.d.ts) define the view parts and the custom part API.
5. [takuza/contracts.md](takuza/contracts.md) defines the engine API, the package format, the client protocol, the match record, and versioning.

## What belongs here

A document belongs here when an implementation can be wrong about it. Each statement is a rule that a test or a review can check.

- Write reference prose: dry, complete, and in the order of the thing described.
- Give a rule one sentence of reason at most. The longer reasoning, the alternatives, and the history go to [docs/decisions/](../docs/decisions/).
- Keep every cross-reference a working link. `tools/check.sh` checks them.
- Mark each document with its draft number and status in the first lines.
