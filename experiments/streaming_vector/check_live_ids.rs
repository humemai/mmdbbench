// check_paired_vector.py supplies the validated stream parameters and the exact
// payloads it read. Tuning comes first, then the initial and subsequent scores.
use std::collections::HashMap;
use std::io::{self, Read};
use vector_stream::aging::{Aging, AgingPlan, AgingSpec};
use vector_stream::data::{Op, Workload};

const BLOCK: usize = 1000 * 10 * 4;

fn check(bytes: &[u8], live: &HashMap<u32, usize>, label: &str) -> Result<(), String> {
    if bytes.len() != BLOCK {
        return Err(format!("{label}: expected {BLOCK} ID bytes"));
    }
    for (query, ten) in bytes.chunks_exact(40).enumerate() {
        let mut ids = [0; 10];
        for (rank, word) in ten.chunks_exact(4).enumerate() {
            let id = u32::from_le_bytes(word.try_into().unwrap());
            if !live.contains_key(&id) || ids[..rank].contains(&id) {
                return Err(format!(
                    "{label}, query {query}, rank {}: absent or duplicate ID {id}",
                    rank + 1
                ));
            }
            ids[rank] = id;
        }
    }
    Ok(())
}

#[derive(Default, Debug)]
struct Prefix {
    counts: [usize; 4],
    last_search: bool,
    checkpoints: Vec<[usize; 2]>,
}

impl Prefix {
    fn record(&mut self, op: Op) {
        let index = match op {
            Op::Search(_) => 0,
            Op::Add(..) => 1,
            Op::Update(..) => 2,
            Op::Delete(_) => 3,
        };
        self.counts[index] += 1;
        self.last_search = index == 0;
    }
}

fn replay(
    n: usize,
    mix: &str,
    ops: usize,
    settle_ops: usize,
    bytes: &[u8],
    done: usize,
) -> Result<Prefix, String> {
    let mut prefix = Prefix::default();
    let spec = AgingSpec {
        n,
        ops,
        seed: 3,
        settle_ops,
    };
    let (mut growth, mut window) = (None, None);
    let steps: Vec<usize> = match mix {
        "growth" => {
            growth = Some(Workload::new(3, n, 5000, "growth"));
            (1..=10).map(|i| i * (ops / 10)).collect()
        }
        "window" => {
            window = Some(Aging::replay(
                AgingPlan::for_mix(spec, "window").unwrap(),
                0,
            ));
            spec.checkpoints().into_iter().map(|(op, _)| op).collect()
        }
        _ => return Err(format!("unknown mix {mix}")),
    };
    if bytes.len() != (2 + steps.len()) * BLOCK {
        return Err("wrong number of answer blocks".into());
    }
    let mut previous = 0;
    for (i, step) in [0, 0].into_iter().chain(steps).enumerate() {
        for pos in previous..step {
            let op = if let Some(stream) = &mut growth {
                stream.next_op()
            } else {
                window.as_mut().unwrap().next_op()
            };
            if pos < done {
                prefix.record(op);
            }
        }
        let live = if let Some(stream) = &growth {
            &stream.map
        } else {
            &window.as_ref().unwrap().map
        };
        // The driver breaks before scoring a checkpoint on an early stop.
        if i > 0 && (step < done || done == ops) {
            prefix.checkpoints.push([step, live.len()]);
        }
        let label = if i == 0 {
            "tuning".into()
        } else {
            format!("score at operation {step}")
        };
        check(&bytes[i * BLOCK..(i + 1) * BLOCK], live, &label)?;
        previous = step;
    }
    Ok(prefix)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let [mix, n, ops, settle, extra @ ..] = args.as_slice() else {
        return Err("call through check_paired_vector.py --replay".into());
    };
    let ops = ops.parse()?;
    let done = match extra {
        [] => 0,
        [arg] => arg.parse()?,
        _ => return Err("expected at most one prefix length".into()),
    };
    if !extra.is_empty() && !(1..=ops).contains(&done) {
        return Err("invalid prefix length".into());
    }
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    let prefix = replay(n.parse()?, mix, ops, settle.parse()?, &bytes, done)?;
    println!("verified {} IDs", bytes.len() / 4);
    if done > 0 {
        println!(
            "[{:?}, {}, {:?}]",
            prefix.counts, prefix.last_search, prefix.checkpoints
        );
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn window_checks_burst_and_refill_against_their_own_live_sets() {
        let spec = AgingSpec {
            n: 1000,
            ops: 3000,
            seed: 3,
            settle_ops: 87,
        };
        spec.validate().unwrap();
        let mut stream = Aging::replay(AgingPlan::for_mix(spec, "window").unwrap(), 0);
        let mut bytes = Vec::new();
        let mut previous = 0;
        for step in [0, 0]
            .into_iter()
            .chain(spec.checkpoints().into_iter().map(|(op, _)| op))
        {
            for _ in previous..step {
                stream.next_op();
            }
            let mut ids: Vec<_> = stream.map.keys().copied().collect();
            ids.sort_unstable();
            bytes.extend(
                ids[..10]
                    .iter()
                    .cycle()
                    .take(10000)
                    .flat_map(|id| id.to_le_bytes()),
            );
            previous = step;
        }
        let verify = |b: &[u8]| replay(spec.n, "window", spec.ops, spec.settle_ops, b, spec.ops);
        let full = verify(&bytes).unwrap();
        assert_eq!(full.counts.iter().sum::<usize>(), spec.ops);
        assert_eq!(full.checkpoints.len(), 13);
        assert_eq!(full.checkpoints[6], [1600, 900]);
        let prefix = replay(spec.n, "window", spec.ops, spec.settle_ops, &bytes, 1500).unwrap();
        assert_eq!(prefix.counts.iter().sum::<usize>(), 1500);
        assert_eq!(prefix.checkpoints.last().unwrap()[0], 1200);
        for (block, step) in [(7, 1600), (8, 1687)] {
            let mut stale = bytes.clone();
            stale[block * BLOCK..block * BLOCK + 4].copy_from_slice(&1u32.to_le_bytes());
            assert!(
                verify(&stale)
                    .unwrap_err()
                    .contains(&format!("operation {step},"))
            );
        }
    }

    #[test]
    fn rejects_removed_ids_and_duplicates_even_in_the_last_query() {
        let mut live: HashMap<u32, usize> = (1..=10).map(|id| (id, 0)).collect();
        let mut bytes: Vec<_> = (1u32..=10)
            .cycle()
            .take(10000)
            .flat_map(u32::to_le_bytes)
            .collect();
        check(&bytes, &live, "load").unwrap();
        live.remove(&10);
        assert!(check(&bytes, &live, "after delete").is_err());
        live.insert(10, 99);
        bytes[BLOCK - 4..].copy_from_slice(&1u32.to_le_bytes());
        assert!(
            check(&bytes, &live, "duplicate")
                .unwrap_err()
                .contains("query 999")
        );
    }
}
