<!-- REMOVE WHEN: the idle-temperature test below is done (confirmed or refuted) and any change it asks for is registered in the next study's README, or the mini is replaced (new mini February 2027). Written 2026-11-15 by the post4 mini A/B fork, read-only, nothing was changed on the mini. -->
# The mini's idle package temperature (2026-11-15)

Why this note: in the post4 mini studies the harness waits for the package to reach 70 C before each arm (the registered start gate, cap 900 s). In the 2.45 hour study of #391 those waits were 3,554 s of 8,820 s of wall time (40 percent), 2,736 s of it in seven waits of more than a minute. The first 45 minutes of the integration gate showed 909 s of waits. No unit was dropped (the cap was never reached), so no data is lost: the cost is hours. The coordinator decided on 2026-11-15 to accept those hours: nothing changes in this campaign (no release of the hold, no change of the 70 C limit).

## What was measured (one sample during a real gate wait, 12:57:58Z, read-only)

- No `post4_ab.py` process was alive and the package read 74 C. The cpus were 99.4 percent idle (0.1 user, 0.3 system, 0.2 nice) over a 5 s `top` window. Load average 0.74, 1.24, 1.08.
- Idle-state residency over 8 s, all cpus together: 99 percent of the idle time in C1E, 0 percent in C6, C8 and C10 (POLL 0 percent). Only the shallow state is used.
- The study holds the PM QoS request `cpu_dma_latency` at 10 us through `mini_watch.py` (the solo convention of the spread study, kept by the post4 mini kit). The deep states have longer exit latencies than 10 us, so a 10 us request forbids them. That is the likely reason for the C1E-only residency and the warm idle package.
- The wear sampler (a sample every 5 min since 2 November, `~/.local/state/mini-wear/samples.csv`) gives, on the same day at similar idle load: with no hold (00:00 to 08:40Z) a median package of 64 C (range 55 to 71, 18 samples, median load1 0.40); with the hold on (09:31Z to the sample time) a median of 73 C (range 60 to 77, 14 samples, median load1 0.34). About 9 degrees. Caveat: the first set is early morning and the second afternoon, and the second follows timed runs, so ambient and heat soak are mixed in. The residency numbers above are the direct evidence, this comparison only fits them. On the unloaded days 7 and 14 November the idle median was 58 and 57 C.
- With the hold, the floor is about 67 to 70 C, so the 70 C gate sits on it: a wait that starts at 71 to 74 C takes 6 to 8 minutes to reach 70 C.

## What else was read

- All 16 core sensors read 69 to 72 C. The NVMe reads 62.9 C (composite) and 73.8 C (sensor 2), against a high mark of 81.8 C and a critical mark of 84.8 C. The Wi-Fi chip (mt7921) reads 66.0 C. The whole chassis is warm, not one core. The mini reaches the mid 50s at idle without the hold, so the cooler is not failed.
- No fan speed is exposed: five ACPI fan devices all show state 0 of 1 and there is no fan rpm input. The `acpitz` sensor reads a constant 27.8 C in every sample since 2 November (a stub, no room temperature). Package power (RAPL) is not readable without root. Dust, paste and the fan curve cannot be judged from the OS.
- What uses the cpu at idle: about 5 percent of one cpu in total. The Tower `controlplane serve` 1.2 percent (nice 19), five `btop` instances of the owner at 0.6 to 0.8 percent each (the three oldest have used 12.0, 8.8 and 8.4 CPU-hours over 51, 26 and 25 days), `mini_noise.py` 0.4 percent (nice 19, running for 23 days, not started by the post4 study), then cloudflared, tailscaled, dockerd and the hermes gateway under 0.5 percent each. `docker ps -a` lists no container. The only process the post4 study created that is alive is `mini_watch.py`, which has to stay while rounds run. The systemd and cron timers are light (sysstat every 10 min, the wear sampler every 5 min).

## What a clean test needs

A window of about 20 minutes between two studies in which `mini_watch.py` is not running (nothing holds `/dev/cpu_dma_latency`) and no other job runs. Sample the package temperature, the idle-state residency (`/sys/devices/system/cpu/cpu*/cpuidle/state*/time`) and the load every minute; then repeat with only the hold taken (a small script that opens `/dev/cpu_dma_latency` and writes 10 us) for another 20 minutes in the same hour, so time of day cancels. If the package settles at least several degrees lower without the hold and C6 or deeper shows residency, the hypothesis holds. The test changes no setting of a study and must not run beside a timed round.

## If confirmed

A registered change for FUTURE studies only: release the hold during the start-gate waits and take it again before the unit starts, so the package can cool in deep states while the harness waits; write it in the README of that study before its first run. The owner checks airflow and dust, and the NVMe temperature (73.8 C against 81.8 C high). The studies of this week keep the posture they began with.
