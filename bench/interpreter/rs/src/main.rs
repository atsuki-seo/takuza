use std::time::Instant;
fn main() {
    let n: u32 = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(100_000);
    kbench::run(1000, 1);
    let t = Instant::now();
    let sum = kbench::run(n, 12345);
    let secs = t.elapsed().as_secs_f64();
    println!("rust-native playouts={} secs={:.3} per_sec={:.0} checksum={}", n, secs, n as f64 / secs, sum);
}
