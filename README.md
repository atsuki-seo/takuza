# Komaji and Takuza

Komaji is a language for writing board games. Takuza is the platform that runs them. "Write it in Komaji, play it on Takuza."

This repository holds the design, draft 0.2. Nothing here is an implementation yet.

| File | Contents |
| --- | --- |
| [spec/SPEC.md](spec/SPEC.md) | The language specification. Start here. |
| [spec/grammar.ebnf](spec/grammar.ebnf) | The surface grammar. |
| [spec/CHECKER.md](spec/CHECKER.md) | How the checker analyzes a program: names, types, contexts, bounds, information flow, views. |
| [spec/SEMANTICS.md](spec/SEMANTICS.md) | How the engine runs a program, precisely enough that two engines give the same state hashes. |
| [spec/ir-schema.md](spec/ir-schema.md) | The typed IR, the canonical form of a game. |
| [spec/builtin-parts.md](spec/builtin-parts.md) | The built-in view parts, their props and gestures. |
| [spec/parts-api.d.ts](spec/parts-api.d.ts) | The TypeScript API of custom parts. |
| [spec/PLATFORM.md](spec/PLATFORM.md) | The services that run matches. |
| [spec/TECH_STACK.md](spec/TECH_STACK.md) | The implementation languages and libraries. |
| [examples/](examples/) | Six reference games. SPEC.md section 19 says what each one tests. |
| [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | Every provisional choice, with its status and alternatives. |
| [tools/](tools/) | Scripts that check the spec files against each other. |
| [bench/interpreter/](bench/interpreter/) | The interpreter benchmark behind TECH_STACK.md. |
