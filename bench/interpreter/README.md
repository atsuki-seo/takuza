# Interpreter benchmark

The same tree-walking interpreter for `examples/honeycomb.kmj`, written in Rust and in TypeScript. [docs/decisions/tech-stack.md](../../docs/decisions/tech-stack.md) reports the results.

Run each variant from this folder. All three must print the same checksum for the same playout count.

```bash
cargo build --release --manifest-path rs/Cargo.toml
```

```bash
rs/target/release/kbench 200000
```

```bash
cargo build --release --lib --target wasm32-unknown-unknown --manifest-path rs/Cargo.toml
```

```bash
node wasm_run.mjs rs/target/wasm32-unknown-unknown/release/kbench.wasm 200000
```

```bash
node kbench.ts 200000
```

The TypeScript variant needs Node 23.6 or later, which runs `.ts` files by stripping types.
