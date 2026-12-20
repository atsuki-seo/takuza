import { readFileSync } from "node:fs";
const n = Number(process.argv[3] ?? 100000);
const { instance } = await WebAssembly.instantiate(readFileSync(process.argv[2]));
instance.exports.run(1000, 1);
const t = performance.now();
const sum = instance.exports.run(n, 12345) >>> 0;
const secs = (performance.now() - t) / 1000;
console.log(`rust-wasm-node24 playouts=${n} secs=${secs.toFixed(3)} per_sec=${(n / secs).toFixed(0)} checksum=${sum}`);
