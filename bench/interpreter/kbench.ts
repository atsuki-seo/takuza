type P = "current" | "param";
type Expr =
  | { k: "empty" } | { k: "blocked" } | { k: "ownerIs"; p: P }
  | { k: "not"; x: Expr } | { k: "and"; x: Expr; y: Expr } | { k: "or"; x: Expr; y: Expr }
  | { k: "filter"; pred: Expr } | { k: "all"; pred: Expr } | { k: "maxGroupSize"; src: Expr };
type Value = boolean | number | number[];
interface Board { nbr: number[][]; n: number }
interface State { owner: Int8Array; blocked: Uint8Array }
interface Ctx { subject: number; current: number; param: number }

function ev(e: Expr, b: Board, s: State, c: Ctx): Value {
  switch (e.k) {
    case "empty": return s.owner[c.subject] < 0;
    case "blocked": return s.blocked[c.subject] === 1;
    case "ownerIs": return s.owner[c.subject] === (e.p === "current" ? c.current : c.param);
    case "not": return !(ev(e.x, b, s, c) as boolean);
    case "and": return (ev(e.x, b, s, c) as boolean) && (ev(e.y, b, s, c) as boolean);
    case "or": return (ev(e.x, b, s, c) as boolean) || (ev(e.y, b, s, c) as boolean);
    case "filter": {
      const out: number[] = [];
      for (let i = 0; i < b.n; i++) {
        if (ev(e.pred, b, s, { subject: i, current: c.current, param: c.param }) as boolean) out.push(i);
      }
      return out;
    }
    case "all": {
      for (let i = 0; i < b.n; i++) {
        if (!(ev(e.pred, b, s, { subject: i, current: c.current, param: c.param }) as boolean)) return false;
      }
      return true;
    }
    case "maxGroupSize": {
      const cells = ev(e.src, b, s, c) as number[];
      const inset = new Uint8Array(b.n);
      for (const x of cells) inset[x] = 1;
      const seen = new Uint8Array(b.n);
      let best = 0;
      const stack: number[] = [];
      for (const start of cells) {
        if (seen[start]) continue;
        seen[start] = 1;
        stack.push(start);
        let size = 0;
        while (stack.length > 0) {
          const x = stack.pop()!;
          size++;
          for (const y of b.nbr[x]) if (inset[y] && !seen[y]) { seen[y] = 1; stack.push(y); }
        }
        if (size > best) best = size;
      }
      return best;
    }
  }
}

class Rng {
  x: number;
  constructor(x: number) { this.x = x; }
  next(): number { let x = this.x; x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0; this.x = x; return x; }
}

function board(radius: number): [Board, number] {
  const coords: [number, number][] = [];
  for (let r = -radius; r <= radius; r++) for (let q = -radius; q <= radius; q++) if (Math.abs(q + r) <= radius) coords.push([q, r]);
  const idx = (q: number, r: number) => coords.findIndex(([a, b]) => a === q && b === r);
  const dirs = [[1, 0], [1, -1], [0, -1], [-1, 0], [-1, 1], [0, 1]];
  const nbr = coords.map(([q, r]) => dirs.map(([dq, dr]) => idx(q + dq, r + dr)).filter((i) => i >= 0));
  return [{ nbr, n: coords.length }, idx(0, 0)];
}

export function run(playouts: number, seed: number): number {
  const [b, center] = board(3);
  const legal: Expr = { k: "filter", pred: { k: "and", x: { k: "empty" }, y: { k: "not", x: { k: "blocked" } } } };
  const end: Expr = { k: "all", pred: { k: "or", x: { k: "not", x: { k: "empty" } }, y: { k: "blocked" } } };
  const territory: Expr = { k: "maxGroupSize", src: { k: "filter", pred: { k: "ownerIs", p: "param" } } };
  const rng = new Rng(seed);
  let sum = 0;
  for (let g = 0; g < playouts; g++) {
    const s: State = { owner: new Int8Array(b.n).fill(-1), blocked: new Uint8Array(b.n) };
    let placed = 0;
    while (placed < 4) {
      const i = rng.next() % b.n;
      if (i !== center && !s.blocked[i]) { s.blocked[i] = 1; placed++; }
    }
    let current = 0, turn = 1;
    game: for (;;) {
      const actions = turn === 1 ? 1 : 2;
      for (let a = 0; a < actions; a++) {
        const c: Ctx = { subject: 0, current, param: -1 };
        const moves = ev(legal, b, s, c) as number[];
        const m = moves[rng.next() % moves.length];
        s.owner[m] = current;
        if (ev(end, b, s, c) as boolean) break game;
      }
      current = 1 - current;
      turn++;
    }
    const t0 = ev(territory, b, s, { subject: 0, current, param: 0 }) as number;
    const t1 = ev(territory, b, s, { subject: 0, current, param: 1 }) as number;
    const winner = t0 > t1 ? 1 : t1 > t0 ? 2 : 3;
    sum = (sum + winner + t0 * 3 + t1 * 7) >>> 0;
  }
  return sum;
}

const n = Number(process.argv[2] ?? 100000);
run(1000, 1);
const t = performance.now();
const sum = run(n, 12345);
const secs = (performance.now() - t) / 1000;
console.log(`ts-node24 playouts=${n} secs=${secs.toFixed(3)} per_sec=${(n / secs).toFixed(0)} checksum=${sum}`);
