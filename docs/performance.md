# Performance investigation

How much of a 20 ms robot loop does pykit's per-cycle logging cost, and does moving receivers to a thread, free-threaded
CPython, or native code (`cpy6107`) help? This document records the **logging-pipeline benchmark**: its method, the
Raspberry Pi CM5 results, the earlier Windows 11 results, and how to re-run it on a SystemCore.

Backlog context (table-build cost, opt-in receiver thread, native receivers) is tracked in the
maintainer's local `pykit-work-todo.md`; the recommendations below are the evidence behind those items.
Working assumption: **GIL CPython 3.14** (vendor modules may not support free-threading).

## 1. Method

- **Harness:** `benchmarks/logging_pipeline_benchmark.py`
  - Micro tests: `PYTHONPATH=src uv run python benchmarks/logging_pipeline_benchmark.py --cycles 200 --json out.json`
  - Paced-loop test: add `--paced` (defaults: 20 ms period, `--work-ms 6` simulated user code, `--seconds 10`, `--paced-sizes 100,500,1000,2000`).
- **Workload:** N keys of mixed types (40 % double, 15 % int, 10 % bool, 10 % str, 25 % double arrays), 50 % of the values change each cycle.
- **Micro tests** time table build (`LogTable.put` × N), `LogTable.clone`, `NT4Publisher.put_table` (in-process NT, no clients) and
  `WPILOGWriter.put_table` (foreground and native background writer), plus a GIL-interaction test with a pure-Python work stand-in.
- **Paced-loop test** runs user work, table build and the two receivers either inline or on a receiver thread (bounded queue of 50, drop-on-full),
  sleeping to an absolute 20 ms deadline. *Busy* is loop-thread time per cycle; an *overrun* is work finishing after its deadline.
- **Raw data** is kept locally in `docs/perf_*.json` (excluded through `.git/info/exclude`, not committed).

### Re-running on a SystemCore

1. Copy the repo (`git archive HEAD`) to the target and `uv sync --group dev` with the **GIL** build of CPython 3.14.
2. Micro tests: `PYTHONPATH=src uv run --no-sync python benchmarks/logging_pipeline_benchmark.py --cycles 200 --json perf_systemcore_gil.json`.
3. Paced: `... --paced --json perf_systemcore_paced.json` (set `--work-ms` to the team's real user-code time).
4. Record the CPU governor and any background load (the Pi runs showed the governor does not matter, section 2.6), save the JSON as
   `docs/perf_systemcore_*.json`, and compare `sizes.<N>.<step>.mean_ms`, `gil.<N>` and `paced.<N>.<mode>` with the Pi files.

## 2. Raspberry Pi Compute Module 5 (run 2026-12-06)

**Harness:** `benchmarks/logging_pipeline_benchmark.py --cycles 200`, same workload as section 3 (N keys, mixed types, 50 % changing).
**Host:** Raspberry Pi Compute Module 5 (`pivision`), 4× Cortex-A76, 4 GB, Raspberry Pi OS (Linux 6.18, aarch64),
CPU governor `ondemand` (1.8 GHz idle reading; see 2.6 for the `performance` comparison), CPython 3.14.9 **with the GIL** (pyenv), `uv sync --group dev`,
RobotPy 2027.0.0a8, sources from commit `d2f2d1e`. Not SystemCore (also a Pi CM5-class SoC, so the closest proxy so far,
but running a desktop OS image and without the robot's real-time tuning). Raw data: `docs/perf_pi_gil.json` (local only; the harness commit was `d2f2d1e`, see section 1 for the re-run procedure).

### 2.1 Per-cycle cost (mean ms; Windows 11 from section 3 in brackets)

| Step | 100 keys | 500 keys | 2000 keys |
|---|---|---|---|
| Build table (`LogTable.put` × N) | 0.43 [0.22] | 2.14 [1.44] | 8.99 [4.28] |
| `LogTable.clone` (per receiver) | 0.009 [0.005] | 0.04 [0.03] | 0.18 [0.10] |
| `NT4Publisher.put_table` | 0.15 [0.10] | 0.75 [0.45] | 3.16 [1.71] |
| `WPILOGWriter.put_table`, foreground | 0.16 [0.10] | 0.81 [0.50] | 3.40 [1.93] |
| `WPILOGWriter.put_table`, background | 0.16 [0.11] | 0.92 [0.50] | 3.47 [2.18] |
| **Full logging path** (build + clone×2 + NT4 + WPILOG bg) | **0.76 ms (4 %)** | **3.8 ms (19 %)** | **15.8 ms (79 %)** |

Percentages are of the 20 ms loop budget. Unit costs on the Pi: ~4.5 µs/key to build and ~1.6 µs/key per receiver, i.e.
about **1.5–2.1× slower than the Windows desktop**. Pi samples are very tight (p99 within ~3 % of mean) except for rare
outliers (one 27 ms build at 2000 keys and a 4.5 ms background-writer spike at 500 keys — GC or governor ramp-up).

### 2.2 GIL interaction (pure-Python "robot" work of ~3.7 ms per cycle)

| Keys | Work alone | Work + receiver inline | Main thread with receiver in 2nd thread | Total wall (threaded) |
|---|---|---|---|---|
| 100 | 3.72 | 3.89 | 3.75 | 3.90 |
| 500 | 3.72 | 4.54 | 3.72 | 4.51 |
| 2000 | 3.72 | 7.07 | 3.73 | 7.05 |

Unlike Windows, on Linux the main thread was **not slowed** by the receiver thread, but the receiver made progress only
when the main thread released the GIL, so total wall time equals the inline total. The benchmark's main thread never
sleeps, which a real 20 ms loop does. In a real loop that idle time would be available to a receiver thread, so
this result does *not* rule out a latency benefit on Linux; it must be re-measured with a paced loop
(sleep to a 20 ms period) before deciding.

### 2.3 Free-threaded CPython (3.14t) — what could and could not be measured

- `3.14.9t` is installed (pyenv), but **pykit cannot run on it today**: `pyntcore==2027.0.0a8` ships no `cp314t` wheel
  (and no sdist), so `uv sync` fails. Other RobotPy packages likely have the same gap. This reinforces the GIL-only assumption.
- Stdlib-only thread-scaling probe on the Pi (pure-Python arithmetic, N threads each doing the same work):

| Build | 1 thread | 2 threads | 4 threads |
|---|---|---|---|
| 3.14.9 (GIL) | 73 ms | 146 ms | 292 ms (serialised, no scaling) |
| 3.14.9t (free-threaded) | 91 ms | 91 ms | 92 ms (full 4-core scaling) |

  Free-threading costs ~25 % single-thread speed here but would give true parallelism, so a receiver thread would
  genuinely help *if* the RobotPy stack and vendor libraries supported it. Revisit when `cp314t` wheels exist.

### 2.4 Comparison with Windows 11 (section 3)

- The Pi is ~1.5–2.1× slower per key across every step; the ratios between steps are the same (build ≈ 2.8× one receiver),
  so conclusions about *where* time goes transfer.
- Pi is far more repeatable (low jitter) than the desktop, which is good for a deterministic loop.
- Windows showed the receiver thread hurting the main thread; Linux did not. Do not generalise either result to the robot controller without a paced-loop test.

### 2.5 Paced-loop test (added 2026-12-06)

**Method:** `logging_pipeline_benchmark.py --paced` (defaults: 20 ms period, 6 ms simulated user code, 10 s per run = 500 cycles). Each
cycle: user work → build an N-key table → either (**inline**) `NT4Publisher.put_table` + background `WPILOGWriter.put_table` on the
loop thread, or (**threaded**) put the table on a bounded queue (50, drop-on-full) drained by a receiver thread running the same two
receivers; then sleep to an absolute deadline. *Busy* = time the loop thread spent working per cycle; *overrun* = work finished after
its deadline. Raw data: `docs/perf_pi_paced.json` and `docs/perf_win_paced.json` (local only, see section 1).

**Raspberry Pi CM5, CPython 3.14.9 (GIL):**

| Keys | Mode | Overruns | Busy mean / p99 / max (ms) | Tables dropped | Max queue |
|---|---|---|---|---|---|
| 100 | inline | 0 / 500 | 7.60 / 8.57 / 8.90 | – | – |
| 100 | threaded | 0 / 500 | 6.15 / 7.07 / 7.44 | 0 | 1 |
| 500 | inline | 0 / 500 | 8.17 / 10.22 / 17.60 | – | – |
| 500 | threaded | 0 / 500 | 8.21 / 10.27 / 10.76 | 0 | 1 |
| 1000 | inline | 1 / 500 | 13.21 / 16.47 / 23.56 | – | – |
| 1000 | threaded | 0 / 500 | 10.33 / 10.39 / 10.89 | 0 | 1 |
| 2000 | inline | **500 / 500** | 21.41 / 23.14 / 42.60 | – | – |
| 2000 | threaded | 60 / 500 | 16.39 / 22.14 / 67.49 | **181** (36 %) | 50 (full) |

**Reading the Pi results:**

- Up to ~1000 keys (6 ms of user code) the Pi **inline path fits the 20 ms period** (one 3.6 ms wake-up stall in 500 cycles).
- A receiver thread **does help the loop thread when there is idle time**: at 1000 keys busy time drops 13.2 → 10.3 ms, the
  p99 from 16.5 → 10.4 ms and the one overrun disappears, with no tables dropped. The receivers ran entirely in the sleep
  gap (GIL released in `sleep`), which is exactly what the saturated benchmark in 2.2 could not show. Gain ≈ the receiver cost
  (~3 ms at 1000 keys), not more; build cost stays on the loop thread.
- At 100–500 keys the benefit is small or nil (≤ 1.5 ms, no overruns either way).
- At **2000 keys the system is over capacity** (6 ms user + 9 ms build + 7 ms receivers ≈ 22 ms of GIL-held Python per 20 ms):
  inline overruns every cycle and falls steadily behind (the wake-late figures in the JSON are accumulated lag); threaded keeps
  the loop thread near its period (mean busy 16.4 ms, 12 % overruns) but the receiver thread cannot keep up, so the queue is full
  and **36 % of tables are dropped** from NT and the log. Threading trades a missed loop deadline for lost log data; it
  does not create capacity.
- The threaded result needs safety parts (bounded queue, drop-count alert such as `Logger/DataReceivers/QueuedCycles` and an
  overflow fault) to be acceptable.

**Windows 11 desktop (for reference; not a reliable measurement):** 3–13 % overruns appeared at *every* size, even 100 keys with
~10 ms busy time, with p99 busy ≈ 24–31 ms — OS scheduling stalls on a non-real-time desktop, not logging cost. Threaded mode
was worse than inline (more overruns, receiver backlog up to 42 tables, wake-late p99 up to 99 ms), consistent with section 3. Raw data
is saved but should not be used for sizing.

**Conclusion for Reciever Queue + receiver thread in python:** worthwhile **for mid-size tables on Linux-class targets** (≈ 700–1500 keys at ~6 ms of user code),
where it recovers about the receiver cost (~15–25 % of the period) from the loop thread; useless below ~500 keys and harmful
(drops data) above capacity, where only less Python work (LogTable.put improvements) or native receivers help. Re-measure on SystemCore
with `--paced` and the team's real user-code time (`--work-ms`) before committing.

### 2.6 CPU governor: `ondemand` vs `performance` (Pi CM5, rerun 2026-12-06)

All four cores were set to `performance` (2.4 GHz, `cpuinfo_max_freq`) with `sudo`, both the micro tests and the paced test
were rerun with the same harness and settings as above, and the governor was **restored to `ondemand`** afterwards (the
setting does not persist across a reboot anyway). Raw data: `docs/perf_pi_gil_perf.json`, `docs/perf_pi_paced_perf.json` (local only).

**Micro tests:** every step is within 0–2 % of the `ondemand` run (build 0.996–0.998×, NT4 0.99–1.00×, WPILOG fg 0.98–0.99×);
the one larger delta (WPILOG background at 500 keys, 0.88×) was due to a single spike in the `ondemand` run. The GIL
interaction table is identical to within 1 %. Under a continuous benchmark load `ondemand` already boosts to full clock,
so there is nothing to gain for this workload.

**Paced test (6 ms user code, 20 ms period):**

| Keys | Mode | Overruns (ondemand → performance) | Busy mean ms (ondemand → performance) | Dropped (ondemand → performance) |
|---|---|---|---|---|
| 100 | inline | 0 → 0 | 7.60 → 6.72 | – |
| 100 | threaded | 0 → 0 | 6.15 → 6.45 | 0 → 0 |
| 500 | inline | 0 → 0 | 8.17 → 9.68 | – |
| 500 | threaded | 0 → 0 | 8.21 → 8.21 | 0 → 0 |
| 1000 | inline | 1 → 1 | 13.21 → 13.34 | – |
| 1000 | threaded | 0 → 0 | 10.33 → 10.44 | 0 → 0 |
| 2000 | inline | 500 → 500 | 21.41 → 21.75 | – |
| 2000 | threaded | 60 → 102 | 16.39 → 17.20 | 181 → 211 |

The paced differences are noise, not a governor effect: the simulated user-code time is calibrated to 6 ms at the start of each
run and differs slightly between runs (the 100- and 500-key inline rows moved in opposite directions), and the over-capacity
2000-key threaded run varies run to run in how many tables it drops. **No conclusion changes:** the ~1000-key threaded
benefit, the ≤ 500-key neutrality and the 2000-key overload are all reproduced under `performance`. For the SystemCore comparison,
record the governor but do not expect it to matter; make the paced harness calibrate user-code time over a longer window (or fix the iteration count) to reduce run-to-run noise.
### 2.7 Findings and recommendations

1. **Table size is the lever.** At ~500 keys logging costs ~19 % of the loop; at ~2000 keys it is ~79 % and
   leaves little room for user code on this class of hardware. Teams should be told this budget explicitly (docs/README).
2. **P1-13 (cheaper `LogTable.put` / `LogValue` build) is now the top performance item**: build is 57 % of the total at 2000
   keys and cannot be moved off-thread. Target ≥ 2× fewer µs/key.
3. **P2-1 (receiver thread) is now justified, scoped, and measured (2.5):** it recovers the receiver cost in the idle part of the
   period for ~700–1500-key tables. Build it with drop-with-alert semantics, make it **opt-in** (default inline), and keep the paced-loop mode as its regression benchmark.
4. **P3-1 / C-2 (native receivers in `cpy6107`)**: the data supports it for large tables (≥ ~1500 keys): receivers
   are 40 % of the cost and are the only part that could be both off the GIL and off the main thread. Native `put`
   (C-1/C-3) would address the other 57 %.
5. **Operational guidance now**: keep `WPILOGWriter(background=True)`; log big objects at reduced rate; target < 1000 keys/cycle on this hardware class.


## 3. Windows 11 desktop (historical, run 2026-12-04)

**Harness:** `benchmarks/logging_pipeline_benchmark.py` (`uv run python benchmarks/logging_pipeline_benchmark.py --cycles 200`).
**Host:** Windows dev PC, CPython 3.14.4 with the GIL, in-process NT instance with no clients, `WPILOGWriter` to a temp folder.
**Caveat:** a desktop CPU is several times faster than a roboRIO/SystemCore, so treat absolute numbers as a
lower bound; ratios and the shape of the result are what carry over. Re-run on the robot controller before final sizing.
**Workload:** N keys, mixed types (40 % double, 15 % int, 10 % bool, 10 % str, 25 % double arrays), 50 % of values changing per cycle.

### 3.1 Per-cycle cost (mean ms, 200 cycles; p99 in parentheses for 2000 keys)

| Step | 100 keys | 500 keys | 2000 keys |
|---|---|---|---|
| Build table (`LogTable.put` × N — what user code, `autolog` and inputs pay) | 0.22 | 1.44 | 4.28 (p99 8.3) |
| `LogTable.clone` (per receiver) | 0.005 | 0.03 | 0.10 |
| `NT4Publisher.put_table` | 0.10 | 0.45 | 1.71 (p99 3.4) |
| `WPILOGWriter.put_table`, foreground | 0.10 | 0.50 | 1.93 |
| `WPILOGWriter.put_table`, native background writer | 0.11 | 0.50 | 2.18 |

Cost is linear at about 2 µs/key to build and 0.85–1.1 µs/key per receiver. At 2000 keys build + both receivers +
clones ≈ 8.3 ms on this PC, which is ~40 % of the 20 ms budget. On hardware 3–5× slower the same table would not
fit in a cycle, which is the real risk.

### 3.2 GIL interaction (robot-loop stand-in of ~1.8 ms of pure-Python work per cycle)

| Keys | Work alone | Work + receiver inline | Work with receiver in a 2nd Python thread (main thread) | Same, total wall |
|---|---|---|---|---|
| 100 | 1.99 | 1.88 | 3.86 | 3.97 |
| 500 | 1.78 | 2.26 | 2.75 | 3.39 |
| 2000 | 1.72 | 3.42 | 2.88 | 4.67 |

With the receiver on a second thread the main thread gets *slower* than the work alone (+0.5–1.9 ms/cycle), and total
wall time is worse than doing the work inline. `NT4Publisher.put_table` and `WPILOGWriter.put_table` are dominated
by Python-side iteration, value conversion and dict/LogValue handling, which holds the GIL; only the final native
call (`DataLog` append / NT `set_*`) can release it, and that is a small fraction.

### 3.3 Findings

1. **The `WPILOGWriter` background mode is already off-GIL for disk I/O** (`DataLogBackgroundWriter` is native), so
   its `put_table` cost is just serialization; there is no blocking I/O left to hide, and foreground vs background
   differ by < 15 %.
2. **The largest single cost is building the table, not receiving it** (about 2.5× one receiver). That work is
   caller-side and cannot be moved to a receiver thread. Reducing it means fewer or cheaper `put` calls (cached
   key prefixes, avoiding per-cycle `LogValue` re-wrapping, a batched or native `put_many`), not threading.
3. **A pure-Python receiver thread (P2-1) does not improve loop time under the GIL**: it adds contention and
   (3.2) was slower than inline. Its only justification is isolating *blocking* I/O (e.g. a stalled NT write or
   a USB-stick `DataLogWriter` in foreground mode) and AKit-style `QueuedCycles` / overflow alerts.
4. Real parallelism requires the work to leave Python: either the receiver (serialization + NT/WPILOG calls) in
   `cpy6107` (C-2), or the table build itself (a native `put` path, C-1/C-3). The per-key numbers above are the
   budget a native path would have to beat.

### 3.4 Recommendations

| Action | Decision |
|---|---|
| **Python receiver thread** | ? optional. Build only the safety parts (bounded queue, drop-with-alert) if a blocking foreground writer is observed; do not expect throughput gain. |
| **Reduce table-build cost** | Profile `LogTable.put` / `LogValue` construction; target ≥ 2× fewer µs/key (precomputed type dispatch, avoiding the per-put prefix concatenation, optional `put_many`). Pure Python, benefits every user, bench via this harness. ~2–4 d. |
| **Native receivers in cpy6107)** | Keep as the only parallelism route, but **gate on an on-robot re-run**: proceed if full-cycle logging (build + receivers) exceeds ~25 % of the loop budget for the team's real table size (typically 500–2000 keys). |
| **Operational guidance (now)** | Use `WPILOGWriter(background=True)` (default); keep `NT4Publisher` on for dashboards but trim large per-cycle tables; log expensive objects at a lower rate. |
| **Harness** | Re-run on SystemCore/roboRIO with `--json` and append results here; add a CI smoke run only if it stays stable (timing is noisy, p99 can be 2× mean). |

## 4. Summary of conclusions

- Logging cost is linear in keys: about 2 µs/key to build and 0.9 µs/key per receiver on a desktop; about 4.5 µs/key and 1.6 µs/key on the Pi.
- On the Pi, full logging is ~4 % of the loop at 100 keys, ~19 % at 500 and ~79 % at 2000.
- Table build is the largest and cannot be moved off the loop thread; reducing it is the top optimisation.
- A receiver thread helps only when the loop has idle time and the table is mid-sized (~700–1500 keys); it is neutral at ≤ 500 keys and drops data when over capacity.
- Free-threaded CPython would scale but is not usable today (`pyntcore` has no `cp314t` wheel).
- Native receivers/build (`cpy6107`) are the only way past the GIL for tables of ~1500 keys or more.
- The CPU governor (`ondemand` vs `performance`) made no measurable difference.
- Windows 11 timings are too noisy for sizing; the SystemCore is still unmeasured.
