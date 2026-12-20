#[derive(Clone)]
enum Expr {
    Empty,
    Blocked,
    OwnerIs(P),
    Not(Box<Expr>),
    And(Box<Expr>, Box<Expr>),
    Or(Box<Expr>, Box<Expr>),
    Filter(Box<Expr>),
    All(Box<Expr>),
    MaxGroupSize(Box<Expr>),
}

#[derive(Clone, Copy)]
enum P { Current, Param }

enum Value { Bool(bool), Int(i32), Cells(Vec<u16>) }

struct Board { nbr: Vec<Vec<u16>>, n: usize }

struct State { owner: Vec<i8>, blocked: Vec<bool> }

struct Ctx { subject: u16, current: i8, param: i8 }

fn ev(e: &Expr, b: &Board, s: &State, c: &Ctx) -> Value {
    match e {
        Expr::Empty => Value::Bool(s.owner[c.subject as usize] < 0),
        Expr::Blocked => Value::Bool(s.blocked[c.subject as usize]),
        Expr::OwnerIs(p) => {
            let who = match p { P::Current => c.current, P::Param => c.param };
            Value::Bool(s.owner[c.subject as usize] == who)
        }
        Expr::Not(x) => Value::Bool(!bool_of(ev(x, b, s, c))),
        Expr::And(x, y) => Value::Bool(bool_of(ev(x, b, s, c)) && bool_of(ev(y, b, s, c))),
        Expr::Or(x, y) => Value::Bool(bool_of(ev(x, b, s, c)) || bool_of(ev(y, b, s, c))),
        Expr::Filter(pred) => {
            let mut out = Vec::new();
            for i in 0..b.n {
                let cc = Ctx { subject: i as u16, current: c.current, param: c.param };
                if bool_of(ev(pred, b, s, &cc)) { out.push(i as u16); }
            }
            Value::Cells(out)
        }
        Expr::All(pred) => {
            for i in 0..b.n {
                let cc = Ctx { subject: i as u16, current: c.current, param: c.param };
                if !bool_of(ev(pred, b, s, &cc)) { return Value::Bool(false); }
            }
            Value::Bool(true)
        }
        Expr::MaxGroupSize(src) => {
            let cells = match ev(src, b, s, c) { Value::Cells(v) => v, _ => unreachable!() };
            let mut inset = vec![false; b.n];
            for &x in &cells { inset[x as usize] = true; }
            let mut seen = vec![false; b.n];
            let mut best = 0;
            let mut stack: Vec<u16> = Vec::new();
            for &start in &cells {
                if seen[start as usize] { continue; }
                seen[start as usize] = true;
                stack.push(start);
                let mut size = 0;
                while let Some(x) = stack.pop() {
                    size += 1;
                    for &y in &b.nbr[x as usize] {
                        if inset[y as usize] && !seen[y as usize] { seen[y as usize] = true; stack.push(y); }
                    }
                }
                if size > best { best = size; }
            }
            Value::Int(best)
        }
    }
}

fn bool_of(v: Value) -> bool { match v { Value::Bool(b) => b, _ => unreachable!() } }
fn int_of(v: Value) -> i32 { match v { Value::Int(i) => i, _ => unreachable!() } }
fn cells_of(v: Value) -> Vec<u16> { match v { Value::Cells(c) => c, _ => unreachable!() } }

struct Rng(u32);
impl Rng {
    fn next(&mut self) -> u32 { let mut x = self.0; x ^= x << 13; x ^= x >> 17; x ^= x << 5; self.0 = x; x }
}

fn board(radius: i32) -> (Board, usize) {
    let mut coords = Vec::new();
    for r in -radius..=radius { for q in -radius..=radius {
        if (q + r).abs() <= radius { coords.push((q, r)); }
    } }
    let idx = |q: i32, r: i32| coords.iter().position(|&c| c == (q, r));
    let dirs = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)];
    let nbr = coords.iter().map(|&(q, r)| dirs.iter().filter_map(|&(dq, dr)| idx(q + dq, r + dr).map(|i| i as u16)).collect()).collect();
    let center = idx(0, 0).unwrap();
    let n = coords.len();
    (Board { nbr, n }, center)
}

#[no_mangle]
pub extern "C" fn run(playouts: u32, seed: u32) -> u32 {
    let (b, center) = board(3);
    let legal = Expr::Filter(Box::new(Expr::And(Box::new(Expr::Empty), Box::new(Expr::Not(Box::new(Expr::Blocked))))));
    let end = Expr::All(Box::new(Expr::Or(Box::new(Expr::Not(Box::new(Expr::Empty))), Box::new(Expr::Blocked))));
    let territory = Expr::MaxGroupSize(Box::new(Expr::Filter(Box::new(Expr::OwnerIs(P::Param)))));
    let template = State { owner: vec![-1; b.n], blocked: vec![false; b.n] };
    let mut rng = Rng(seed);
    let mut sum: u32 = 0;
    for _ in 0..playouts {
        let mut s = State { owner: template.owner.clone(), blocked: template.blocked.clone() };
        let mut placed = 0;
        while placed < 4 {
            let i = (rng.next() % b.n as u32) as usize;
            if i != center && !s.blocked[i] { s.blocked[i] = true; placed += 1; }
        }
        let mut current: i8 = 0;
        let mut turn = 1;
        'game: loop {
            let actions = if turn == 1 { 1 } else { 2 };
            for _ in 0..actions {
                let c = Ctx { subject: 0, current, param: -1 };
                let moves = cells_of(ev(&legal, &b, &s, &c));
                let m = moves[(rng.next() % moves.len() as u32) as usize];
                s.owner[m as usize] = current;
                if bool_of(ev(&end, &b, &s, &c)) { break 'game; }
            }
            current = 1 - current;
            turn += 1;
        }
        let t0 = int_of(ev(&territory, &b, &s, &Ctx { subject: 0, current, param: 0 }));
        let t1 = int_of(ev(&territory, &b, &s, &Ctx { subject: 0, current, param: 1 }));
        let winner = if t0 > t1 { 1 } else if t1 > t0 { 2 } else { 3 };
        sum = sum.wrapping_add(winner + (t0 as u32) * 3 + (t1 as u32) * 7);
    }
    sum
}
