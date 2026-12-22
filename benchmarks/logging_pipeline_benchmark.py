"""Logging-pipeline benchmark: cost of pykit's per-cycle logging pipeline under the GIL.

Run:  uv run python benchmarks/logging_pipeline_benchmark.py [--cycles N] [--json out.json]

Measures, per cycle, for several table sizes:
  * building the output table (``LogTable.put``)
  * ``LogTable.clone`` (one clone per receiver)
  * ``NT4Publisher.put_table`` (in-process NT instance, no clients)
  * ``WPILOGWriter.put_table`` (foreground file writer and native background writer)
Then measures GIL interaction: a pure-Python "robot loop" workload is timed alone, with the receiver
inline, and with the receiver running in a second Python thread.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import statistics
import sys
import tempfile
import threading
import time

from pykit.logtable import LogTable
from pykit.networktables.nt4Publisher import NT4Publisher
from pykit.wpilog.wpilogwriter import WPILOGWriter

SIZES = (100, 500, 2000)
CHANGED_FRACTION = 0.5
LOOP_BUDGET_MS = 20.0


def fill(table: LogTable, n: int, cycle: int) -> None:
    """Mixed-type table: 40% double, 15% int, 10% bool, 10% str, 15% double[3], 10% double[7]."""
    for i in range(n):
        kind = i % 20
        changing = (i % 100) < CHANGED_FRACTION * 100
        v = cycle if changing else 0
        key = f"Sub{i % 10}/Key{i}"
        if kind < 8:
            table.put(key, float(v) + i * 0.001)
        elif kind < 11:
            table.put(key, int(v) + i)
        elif kind < 13:
            table.put(key, bool(v & 1))
        elif kind < 15:
            table.put(key, f"state-{v % 7}")
        elif kind < 18:
            table.put(key, [float(v), 2.0, 3.0])
        else:
            table.put(key, [float(v)] * 7)


def stats(samples_ns: list[int]) -> dict[str, float]:
    ms = sorted(s / 1e6 for s in samples_ns)
    return {
        "mean_ms": statistics.fmean(ms),
        "p50_ms": ms[len(ms) // 2],
        "p99_ms": ms[min(len(ms) - 1, math.ceil(0.99 * len(ms)) - 1)],
        "max_ms": ms[-1],
    }


def timed(fn, cycles: int, warmup: int = 20) -> dict[str, float]:
    samples = []
    for c in range(cycles + warmup):
        t0 = time.perf_counter_ns()
        fn(c)
        dt = time.perf_counter_ns() - t0
        if c >= warmup:
            samples.append(dt)
    return stats(samples)


def bench_size(n: int, cycles: int) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    ts = [0]

    def make(c: int) -> LogTable:
        ts[0] += 20_000
        t = LogTable(ts[0])
        fill(t, n, c)
        return t

    out["build"] = timed(make, cycles)

    master = make(1)
    out["clone"] = timed(lambda c: LogTable.clone(master), cycles)

    pub = NT4Publisher(act_like_akit=False)
    tables = [make(c) for c in range(cycles + 20)]
    out["nt4_put_table"] = timed(lambda c: pub.put_table(tables[c]), cycles)

    for background in (False, True):
        tmp = tempfile.mkdtemp(prefix="pykit_bench_")
        try:
            w = WPILOGWriter(path=tmp)
            w.auto_rename = False
            w.start(background=background)
            name = "wpilog_bg_put_table" if background else "wpilog_fg_put_table"
            out[name] = timed(lambda c, w=w: w.put_table(tables[c]), cycles)
            w.end()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return out


def python_work(iterations: int) -> float:
    """Stand-in for robot code: pure-Python arithmetic that holds the GIL."""
    x = 0.0
    for i in range(iterations):
        x += math.sin(i) * 0.5
    return x


def bench_gil(n: int, cycles: int) -> dict[str, float]:
    iters = 20_000
    python_work(iters)
    t0 = time.perf_counter_ns()
    for _ in range(cycles):
        python_work(iters)
    work_ns = (time.perf_counter_ns() - t0) / cycles

    tables = []
    for c in range(cycles):
        t = LogTable(c * 20_000)
        fill(t, n, c)
        tables.append(t)

    pub = NT4Publisher(act_like_akit=False)
    t0 = time.perf_counter_ns()
    for c in range(cycles):
        python_work(iters)
        pub.put_table(tables[c])
    inline_ns = (time.perf_counter_ns() - t0) / cycles

    pub2 = NT4Publisher(act_like_akit=False)

    def receiver():
        for tbl in tables:
            pub2.put_table(tbl)

    th = threading.Thread(target=receiver)
    t0 = time.perf_counter_ns()
    th.start()
    for _ in range(cycles):
        python_work(iters)
    main_ns = time.perf_counter_ns() - t0
    th.join()
    total_ns = time.perf_counter_ns() - t0
    return {
        "work_only_ms": work_ns / 1e6,
        "inline_ms": inline_ns / 1e6,
        "threaded_main_ms": main_ns / cycles / 1e6,
        "threaded_total_ms": total_ns / cycles / 1e6,
    }


def calibrate_work(target_ms: float) -> int:
    """Pick a python_work iteration count that takes about target_ms on this host."""
    iters = 20_000
    for _ in range(5):
        t0 = time.perf_counter()
        python_work(iters)
        ms = (time.perf_counter() - t0) * 1000
        iters = max(1000, int(iters * target_ms / ms))
    return iters


def bench_paced(
    n: int, seconds: float, period_ms: float, work_ms: float, threaded: bool
) -> dict[str, float]:
    """Paced loop: user work + table build + receivers, sleeping to an absolute 20 ms deadline.

    Inline runs both receivers on the loop thread. Threaded hands each table to a receiver thread
    through a bounded queue (drop-on-full), as a P2-1 implementation would.
    """
    import queue

    iters = calibrate_work(work_ms)
    cycles = int(seconds * 1000 / period_ms)
    period = period_ms / 1000.0
    pub = NT4Publisher(act_like_akit=False)
    tmp = tempfile.mkdtemp(prefix="pykit_bench_")
    w = WPILOGWriter(path=tmp)
    w.auto_rename = False
    w.start(background=True)

    q: queue.Queue = queue.Queue(maxsize=50)
    dropped = 0
    max_depth = 0
    processed = [0]
    stop = object()

    def receiver():
        while True:
            tbl = q.get()
            if tbl is stop:
                return
            pub.put_table(tbl)
            w.put_table(tbl)
            processed[0] += 1

    th = None
    if threaded:
        th = threading.Thread(target=receiver, name="receiver")
        th.start()

    busy, late, overruns = [], [], 0
    start = time.perf_counter()
    deadline = start
    for c in range(cycles):
        deadline += period
        t0 = time.perf_counter()
        python_work(iters)
        tbl = LogTable(c * 20_000)
        fill(tbl, n, c)
        if threaded:
            try:
                q.put_nowait(tbl)
                max_depth = max(max_depth, q.qsize())
            except queue.Full:
                dropped += 1
        else:
            pub.put_table(tbl)
            w.put_table(tbl)
        t1 = time.perf_counter()
        busy.append((t1 - t0) * 1000)
        remaining = deadline - t1
        if remaining > 0:
            time.sleep(remaining)
        else:
            overruns += 1
        late.append(max(0.0, (time.perf_counter() - deadline) * 1000))
    loop_wall = time.perf_counter() - start

    backlog = q.qsize() if threaded else 0
    if th is not None:
        q.put(stop)
        th.join()
    w.end()
    shutil.rmtree(tmp, ignore_errors=True)

    busy.sort()
    late.sort()
    return {
        "cycles": cycles,
        "overruns": overruns,
        "overrun_pct": 100.0 * overruns / cycles,
        "busy_mean_ms": statistics.fmean(busy),
        "busy_p99_ms": busy[min(cycles - 1, math.ceil(0.99 * cycles) - 1)],
        "busy_max_ms": busy[-1],
        "wake_late_p99_ms": late[min(cycles - 1, math.ceil(0.99 * cycles) - 1)],
        "wake_late_max_ms": late[-1],
        "loop_wall_s": loop_wall,
        "dropped_tables": dropped,
        "max_queue_depth": max_depth,
        "backlog_at_end": backlog,
        "tables_processed": processed[0] if threaded else cycles,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles", type=int, default=200)
    ap.add_argument("--json")
    ap.add_argument(
        "--paced",
        action="store_true",
        help="run the paced-loop comparison instead of the micro tests",
    )
    ap.add_argument("--period-ms", type=float, default=LOOP_BUDGET_MS)
    ap.add_argument(
        "--work-ms", type=float, default=6.0, help="simulated user-code time per cycle"
    )
    ap.add_argument(
        "--seconds", type=float, default=10.0, help="duration of each paced run"
    )
    ap.add_argument("--paced-sizes", default="100,500,1000,2000")
    args = ap.parse_args()

    if args.paced:
        res: dict = {
            "python": sys.version.split()[0],
            "gil_enabled": getattr(sys, "_is_gil_enabled", lambda: True)(),
            "period_ms": args.period_ms,
            "work_ms": args.work_ms,
            "seconds": args.seconds,
            "paced": {},
        }
        for n in (int(s) for s in args.paced_sizes.split(",")):
            res["paced"][n] = {}
            for mode, threaded in (("inline", False), ("threaded", True)):
                r = bench_paced(n, args.seconds, args.period_ms, args.work_ms, threaded)
                res["paced"][n][mode] = r
                print(
                    f"{n:5d} keys {mode:8s} overruns {r['overruns']:4d}/{r['cycles']} ({r['overrun_pct']:5.1f}%) "
                    f"busy mean {r['busy_mean_ms']:6.2f} p99 {r['busy_p99_ms']:6.2f} max {r['busy_max_ms']:6.2f} ms  "
                    f"wake-late p99 {r['wake_late_p99_ms']:6.2f} max {r['wake_late_max_ms']:6.2f}  "
                    f"dropped {r['dropped_tables']} qmax {r['max_queue_depth']} backlog {r['backlog_at_end']}"
                )
        if args.json:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(res, fh, indent=2)
        return 0

    results: dict = {
        "python": sys.version.split()[0],
        "gil_enabled": getattr(sys, "_is_gil_enabled", lambda: True)(),
        "cycles": args.cycles,
        "changed_fraction": CHANGED_FRACTION,
        "sizes": {},
        "gil": {},
    }
    for n in SIZES:
        results["sizes"][n] = bench_size(n, args.cycles)
        print(f"\n== {n} keys ==")
        for name, s in results["sizes"][n].items():
            print(
                f"{name:22s} mean {s['mean_ms']:7.3f}  p50 {s['p50_ms']:7.3f}"
                f"  p99 {s['p99_ms']:7.3f}  max {s['max_ms']:7.3f} ms"
            )
    for n in SIZES:
        results["gil"][n] = bench_gil(n, min(args.cycles, 100))
        print(f"\n== GIL interaction, {n} keys ==")
        for k, v in results["gil"][n].items():
            print(f"{k:20s} {v:8.3f} ms/cycle")
    print(f"\nLoop budget: {LOOP_BUDGET_MS} ms")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
