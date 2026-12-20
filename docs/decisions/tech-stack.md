# Implementation languages and libraries

Draft 0.2. Status: decided for the first implementation. This document records which languages build Komaji and Takuza, and why. [SPEC.md](../../specs/komaji/SPEC.md) defines the language and [architecture.md](../architecture.md) defines the services.

## Decision

Takuza uses two languages.

- **Rust** builds everything that runs the rules or the server: the IR types, the engine, the compiler and checker, the language server, the bots, and every server service.
- **TypeScript** builds everything that runs in the browser: the client, the creator studio, and custom parts.

The engine and the compiler are compiled to WebAssembly for the browser. So one Rust implementation runs in all four places that architecture.md section 1 requires: the match host, the creator simulator, the bot runner, and the replay viewer.

## Why Rust for the core

The engine is the part where the choice matters. The client must be TypeScript because it runs in the browser, and custom parts are TypeScript by the language design. Only the engine and its neighbors have a real choice.

1. **One engine in four places.** The engine must give the same result on the server and in the browser. Rust compiles to native code for the server and to WebAssembly for the browser from one source. A TypeScript engine would also run in both places, so this point alone does not decide.
2. **Speed for bots.** Bots search by playing many random games ([architecture.md section 4](../architecture.md#4-clocks-disconnects-and-bots)). The benchmark below measured the same interpreter at about 3 times the speed of TypeScript in native Rust, and about 1.8 times in WebAssembly.
3. **Determinism enforced by tools.** Rust has checked integer arithmetic (`checked_add`), which maps directly to the rule fault on overflow in SPEC.md section 4.1. Lints can forbid floating point, hash-map iteration, clocks, and threads inside the engine crate. In TypeScript every number is a 64-bit float, so each integer operation needs a manual overflow check.
4. **Shared types.** The compiler emits the IR and the engine reads it. In one Rust workspace both use the same IR type definitions, so a change to the IR breaks the build in both places at once.
5. **No garbage-collection pauses on match hosts.** A host runs many matches in one process ([architecture.md section 9](../architecture.md#9-scaling)).

The cost is a second language, a longer build, and the time to learn Rust.

## Benchmark

The benchmark compared the same tree-walking interpreter written twice, once in Rust and once in TypeScript. Both versions have the same structure: a tagged expression tree, a new list for each `where` filter, and a group search for scoring.

- **Game.** `honeycomb.kmj`: a 37-cell hex board, 4 random rocks, random legal moves until the board is full, then the largest connected group for each player.
- **Work per playout.** About 33 moves. Each move evaluates the legal-move filter and the end condition over every cell.
- **Machine.** AMD Ryzen 7 9700X, one thread, CPU governor `powersave`.
- **Runs.** Each variant ran 200,000 playouts, three times, interleaved with the other variants. A 1,000-playout warm-up ran first.
- **Same work.** All three variants returned the checksum `21063467`. That checksum covers every winner and every group size, so all three played the same games.

| Variant | Playouts per second (three runs) | Relative to TypeScript |
| --- | --- | --- |
| Rust, native | 55,962 / 50,434 / 51,159 | 2.8 to 3.0 times |
| Rust, WebAssembly in Node 24 | 32,994 / 35,062 / 34,076 | 1.8 to 1.9 times |
| TypeScript, Node 24 | 18,727 / 18,450 / 18,399 | 1 |

What limits these numbers is the allocation of a new list for every filter call and the cost of walking the tree. Both versions pay these costs. The `powersave` governor lowers the clock for all three variants alike. The ratios are for interpreters of equal design. An engine that compiles the IR to a flat bytecode would be faster in both languages. That the gap would then be wider in Rust is an inference, not a measurement.

The sources and the commands to run them are in [bench/interpreter/](../../bench/interpreter/).

## Components

| Component | Language | Main libraries | Runs in |
| --- | --- | --- | --- |
| `komaji-ir` | Rust | `serde`, `serde_json` | Everywhere |
| `komaji-core`: engine, move tree, projection, random stream | Rust | `chacha20`, `sha2`, `hmac` | Server, browser (WebAssembly) |
| `komaji-compiler`: lexer, parser, checker, IR output, TypeScript types for parts | Rust | `ariadne` for diagnostics | Studio (WebAssembly), command line |
| `komaji-lsp`: language server | Rust | `tower-lsp` | Studio (WebAssembly in a Web Worker), VS Code |
| `takuza-bot`: bot runner | Rust | `komaji-core` linked directly | Server |
| `takuza-server`: match host, gateway, lobby, registry, replay service | Rust | `tokio`, `axum`, `sqlx` (PostgreSQL), `object_store` | Server |
| `@takuza/protocol`: client messages, IR, and projection types | TypeScript, generated | `ts-rs` | Client, studio |
| `@takuza/client`: renderer, input, part host | TypeScript | React, Vite, PixiJS | Browser |
| `@takuza/studio`: editor, simulator, projection diff | TypeScript | React, Vite, CodeMirror 6 | Browser |
| `@takuza/parts-sdk`: the API in parts-api.d.ts | TypeScript | none | Custom part frames |
| Part bundler | Go binary | `esbuild`, at a pinned version | Build worker on the server |

### Engine

- **Integers.** Every Komaji `int` is an `i32`. Arithmetic uses `checked_*` and turns `None` into a rule fault.
- **Order.** The engine crate uses no `HashMap` or `HashSet`. Collections are `Vec`, `BTreeMap`, or index-ordered maps, so iteration order is the same in every build.
- **Randomness.** The `chacha20` crate produces the raw key stream of SPEC.md section 12.7. The engine does not use the `rand` crate, because its algorithms can change between versions.
- **Hashes and handles.** `sha2` makes the seed commitment and the state hashes. `hmac` with SHA-256 makes the per-viewer handles of SPEC.md section 14.3.
- **State bytes.** The state has a hand-written canonical encoding with a version number. A general serializer could change its output in a new version, which would change the state hashes.
- **Guards as lints.** The engine crate denies floating-point arithmetic and disallows `std::time`, `std::thread`, and hash maps through Clippy configuration. A pull request that breaks determinism then fails to build.
- **WebAssembly interface.** `wasm-bindgen` exposes `init`, `decision`, `legal`, `apply`, `project`, and a view-expression evaluator.

### Compiler and checker

- The lexer is hand-written, because the indentation rules of SPEC.md section 3.2 need a stateful lexer.
- The parser is hand-written recursive descent, with precedence climbing for expressions. A hand-written parser gives the precise error messages of SPEC.md section 17 and can recover after an error, which the language server needs.
- `spec/grammar.ebnf` stays the reference. A conformance test parses every example with both the Rust parser and a parser generated from the EBNF, and requires both to accept the same files.
- `ariadne` prints diagnostics in the format of SPEC.md section 17.
- The checker builds the call graph, the trigger graph, and the information-flow tags of SPEC.md section 14.6 over the resolved IR, not over the source text.

### Server

- Each match is one `tokio` task that owns the match state. Messages for the match go through that task's channel, so a match has a single writer ([architecture.md section 9](../architecture.md#9-scaling)).
- `axum` serves the WebSocket gateway and the HTTP APIs.
- PostgreSQL stores the match header, the history, the snapshots, and the registry index. Object storage, compatible with Amazon S3, stores packages and assets.
- The lobby, the registry, and the replay service are also Rust. They are simple services, but they share the package and IR types, and one server language keeps one build, one deployment, and one set of skills.

### Client and studio

- **React and Vite.** These are the tools the project owner already uses.
- **PixiJS** draws the table on WebGL, with a 2D canvas fallback. It handles many moving sprites, which the automatic animations of SPEC.md section 15.8 need.
- **DOM overlay.** Text, buttons, and the `Prompt` are DOM elements over the canvas, so that screen readers and keyboard input work.
- **View expressions** run in the WebAssembly evaluator from `komaji-core`. So a view expression means exactly what the same expression means in the rules.
- **CodeMirror 6** is the studio editor. It is lighter than Monaco and works on touch screens. It talks to `komaji-lsp` in a Web Worker.
- **Generated types.** `ts-rs` generates the TypeScript types of the IR, the projection, and the protocol from the Rust definitions. The TypeScript side has no hand-written copy of these types.

### Testing

| Layer | Tool |
| --- | --- |
| Rust units and properties | `cargo test`, `proptest` |
| Diagnostics | `insta` snapshots of compiler output for broken files |
| Determinism | Golden histories with state hashes, run on native and on WebAssembly in CI. Both must give the same hashes. |
| Grammar conformance | The Rust parser and the EBNF-generated parser must accept the same files |
| TypeScript units | Vitest |
| Client end to end | Playwright |

## Repository layout

One repository holds both languages.

```
Cargo.toml            Rust workspace
crates/
  komaji-ir/
  komaji-core/
  komaji-compiler/
  komaji-lsp/
  komaji-wasm/        WebAssembly bindings for core, compiler, and LSP
  takuza-bot/
  takuza-server/
package.json          pnpm workspace
packages/
  protocol/           types generated by ts-rs
  client/
  studio/
  parts-sdk/
spec/
examples/
```

## Alternatives considered

| Alternative | Why not now |
| --- | --- |
| TypeScript for everything | One language and the fastest start. It ran at about a third of native Rust in the benchmark. It also needs manual overflow checks on every integer operation, and its engine and compiler would not share types with a Rust server. It remains the fallback if Rust proves too slow to write. |
| TypeScript first, Rust later | It starts fast, then pays for a rewrite. The golden histories would make the rewrite safe, but the rewrite would still cost about as much as writing the engine a second time. |
| Elixir for the server, with a Rust engine through a native function | The BEAM virtual machine fits one-process-per-match hosting and supervision well. It adds a third language and a boundary between the virtual machine and native code on every move. Revisit when one region must run many hosts as one cluster. |
| Go for the server | Simple services and fast builds. The engine would cross a cgo or WebAssembly-runtime boundary on every move, and the IR types would exist twice. |
| Monaco as the studio editor | Closer to VS Code. It is a larger download and works poorly on touch screens. |
