// Replay only operation IDs through the pinned SVB crate. No vector files or adapters.
use vector_stream::aging::{Aging, AgingPlan, AgingSpec};
use vector_stream::data::{Op, Workload};

#[derive(Default)]
struct Counts {
    searches: usize,
    adds: usize,
    updates: usize,
    deletes: usize,
    settle: usize,
}

impl Counts {
    fn record(&mut self, op: Op) {
        match op {
            Op::Search(_) => self.searches += 1,
            Op::Add(..) => self.adds += 1,
            Op::Update(..) => self.updates += 1,
            Op::Delete(_) => self.deletes += 1,
        }
    }

    fn ops(&self) -> usize {
        self.searches + self.adds + self.updates + self.deletes
    }

    fn row(&self, n: usize, mix: &str) -> [usize; 9] {
        let source = n + self.adds + self.updates;
        let pool = source + if mix == "window" { self.updates } else { 0 };
        // One more slow search than the suffix above the zero-based rounded p99 rank.
        let stop = self.searches - (99 * (self.searches - 1) + 50) / 100;
        [
            self.ops(),
            self.searches,
            self.adds,
            self.updates,
            self.deletes,
            self.settle,
            source,
            pool,
            stop,
        ]
    }
}

fn growth(n: usize) -> Counts {
    let mut stream = Workload::new(3, n, 5000, "growth");
    let mut counts = Counts::default();
    for i in 1..=20 * n + 1000 {
        counts.record(stream.next_op());
        if i % 10 == 0 && 4 * (counts.updates + counts.deletes) >= n + counts.adds + counts.updates
        {
            return counts;
        }
    }
    panic!("growth did not reach 25% obsolete versions");
}

fn window(n: usize) -> Counts {
    // The burst is halfway through the trace. Find a candidate and replay with the
    // resulting midpoint, requiring the first eligible endpoint to agree.
    let mut ops = 3 * n;
    for _ in 0..8 {
        let spec = AgingSpec {
            n,
            ops,
            seed: 3,
            settle_ops: 1,
        };
        let plan = AgingPlan::for_mix(spec, "window").unwrap();
        let burst_end = spec.burst_at() + spec.burst_len();
        let mut stream = Aging::replay(plan, 0);
        let mut counts = Counts::default();
        for i in 1..=10 * n {
            counts.record(stream.next_op());
            if i > burst_end && counts.settle == 0 && stream.len() == n {
                counts.settle = i - burst_end;
            }
            if i % 10 == 0 && counts.deletes >= n && stream.len() == n {
                if i == ops {
                    assert!(stream.map.keys().all(|id| *id as usize > n));
                    assert_eq!(counts.adds, counts.deletes);
                    AgingSpec {
                        settle_ops: counts.settle,
                        ..spec
                    }
                    .validate()
                    .unwrap();
                    return counts;
                }
                ops = i;
                break;
            }
        }
    }
    panic!("no consistent full turnover and refill");
}

fn main() {
    println!("n\tmix\tops\tsearches\tadds\tupdates\tdeletes\tsettle\tsource\tpool\tstop");
    for n in [100_000, 1_000_000, 10_000_000] {
        for (mix, counts) in [("growth", growth(n)), ("window", window(n))] {
            let row = counts.row(n, mix);
            // Upstream paired.py and docs/paired.md. Fail on the wrong stream before using 10M.
            match (n, mix) {
                (100_000, "growth") => assert_eq!(
                    row,
                    [100110, 19987, 40083, 20070, 19970, 0, 160153, 160153, 201]
                ),
                (100_000, "window") => assert_eq!(
                    row,
                    [
                        332910, 66339, 100005, 66561, 100005, 23078, 266566, 333127, 664
                    ]
                ),
                (1_000_000, "growth") => assert_eq!(
                    row,
                    [
                        999380, 198973, 400402, 199608, 200397, 0, 1600010, 1600010, 1991
                    ]
                ),
                (1_000_000, "window") => assert_eq!(
                    row,
                    [
                        3333280, 666343, 1000001, 666935, 1000001, 233934, 2666936, 3333871, 6664
                    ]
                ),
                _ => {}
            }
            println!("{n}\t{mix}\t{}", row.map(|v| v.to_string()).join("\t"));
        }
    }
}
