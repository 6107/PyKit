# pykit — AdvantageKit Alignment, Threading/Native Opportunities & Work To-Do

> **Status snapshot: 2026-12-04 (revised after P0 work).** Originally planning-only; the four P0 items in §5 have since
> been **implemented and unit-tested** (suite: **470 passed, 0 failed**; coverage in Appendix A).
> Supersedes `docs/lib_6107-api-work-todo.md` (written against `lib_6107.pykit` / AdvantageKit `v26.0.2` and
> `main @ 1fad15f`). That file is left untouched for history.
>
> **Working assumption (from the maintainer): pykit runs under GIL CPython 3.14, not free-threaded**, because vendor
> extension modules may not support free-threading. Every threading recommendation below is judged on that basis (§4.2).

**Audience:** maintainers of `pykit` (this repo, version `2027.0.0.0a8`) and the sibling C++ module `cpy6107`.

**Scope:**

1. Re-baseline pykit against AdvantageKit (AKit) `v26.0.2` and current `main` (`4521b734`, 2026-11-29, 87 commits past
   `v26.0.2`, past tag `v27.0.0-alpha-7`).
2. Inventory where AKit uses **Java threads** or **native C++** and decide whether each can be done in pykit (Python),
   in `cpy6107` (C++/nanobind), or not at all.
3. Produce a prioritized, estimated backlog.

Effort scale (one engineer, including tests + docs): **XS** ≤ 0.5 d, **S** 0.5–1.5 d, **M** 2–4 d, **L** 5–10 d,
**XL** > 10 d.

---

## 1. Method and sources

| Source | How it was used |
|---|---|
| `D:\Source\repos\github\AdvantageKit` | `main` @ `4521b734` vs tag `v26.0.2` (`git ls-tree`, `git grep`, `git diff`); remote branches `2027-templates`, `vendor-log-capture`, `vendor-log-capture-improvement`, `normalize-usb-prefix`, `output-multithreading`, others |
| `src/pykit/**` (this repo) | Read directly; keys/APIs grep-verified |
| `D:\Source\repos\github\cpy6107` | `README.md`, `AGENTS.md`, `docs/PLAN*.md`, `TODO.md`, `bindings/module.cpp`, `src/framework/*` |
| Prior in-repo docs | `docs/pykit-akit/2026-akit-v-pykit-deltas.md`, `2027-akit-v-pykit-deltas.md` (2026-10-25 snapshot), `docs/WPILOG-Background-Writer.md`, `docs/Telemetry.md` |

**Branch-status caveat.** AKit squash-merges, so `git branch --merged` and `git log main..branch` are misleading: a
branch can look "unmerged" after its work landed. Status below was decided by checking that the branch's files/APIs exist
on `main`. **Several items the 2026-10-25 snapshot called "branch only" are now on `main`** (see §3.2).

---

## 2. Where pykit stands now (what changed since the old document)

### 2.1 Done since the previous document

| Old backlog item / area | Status now | Evidence |
|---|---|---|
| #1 `add_data_reciever` typo | ✅ `Logger.add_data_receiver`; misspelled module/names kept as deprecated shims | `logger.py:383`, `_legacy.py`, `_compat.py` |
| #6 PEP 8 rename of `Logger`/`LogTable`/`LogValue` | ✅ done, with camelCase deprecation shim | `logger.py` (`record_output`, `process_inputs`, `periodic_before_user`…) |
| Standalone package | ✅ no longer part of `lib_6107` | commit `19cfd85` |
| WPILib/RobotPy 2027 alpha 8 | ✅ pinned `>= 2027.0.0a8`; `DriverStationBackend`, `OpMode` key in DS log | `pyproject.toml`, `inputs/loggableds.py:205-217` |
| `LoggedPowerDistribution` CAN bus (old #12) | ✅ `can_port: CANPort = CANPort.CAN_S0` (AKit `dd2cea90` equivalent) | `inputs/loggablepowerdistribution.py:142` |
| Loop timing / watchdog | ✅ **now in C++ via `cpy6107.TimedCommandRobot`** (HAL notifier, watchdog, `LoopTiming`, `OverrunInfo`, configurable overrun) | `loggedrobot.py:42-120` |
| WPILOG file I/O off the robot thread | ✅ `DataLogBackgroundWriter` (native flush thread, 0.25 s) | `wpilog/wpilogwriter.py:39,154`, `docs/WPILOG-Background-Writer.md` |
| Tunables/choosers, telemetry bridge, alerts in-process | ✅ `telemetry_bridge.py` (`BufferedPykitBackend`), `LoggedNetwork*` on tunables, `AlertLogger.set_alerts` | `logger.py:502-525` |
| Thread hygiene (console capture) | ✅ queued console capture (`SimpleQueue`) | `logger.py:257-316` |
| Mechanism2d logging | ✅ Moved to `src/pykit/mechanism/` (mirrors AKit `...junction.mechanism`); API parity evaluated in §2.4 (AKit has the same four classes since `v26.0.x`, not pykit-only) | `mechanism/LoggedMechanism*.py` |

### 2.2 Still open from the old document (re-verified in source)

| Old item | Verified state |
|---|---|
| 2D arrays (`list[list[...]]`) in `LogValue` | ❌ `LogValue.__init__` `match` handles only bool/int/float/str/bytes/1-D list (`logvalue.py:221-250`) |
| Native `Enum` logging | ❌ not supported |
| Lazy/deferred `record_output` | ❌ |
| `LogFileUtil.find_replay_log` | ❌ `WPILOGReader(filename)` needs an exact path |
| `RLOGServer` | ❌ |
| `RadioLogger` | ❌ (`logger.py:731,750` TODO stubs) |
| `Logger.runEveryN` | ❌ |
| `Logger.AdvancedHooks` / `disableRobotBaseCheck` | ❌ |
| `registerURCL` | ⛔ **Drop from backlog** — AKit removed URCL support on `main` (`7c16b024`; `git grep -i urcl main -- akit/src/main` is empty). Replaced by vendor log capture (§3.2) |
| Protobuf logging | ❌ (still low value) |
| Fix `elapsed * 1_000_0000` in `robot.py`, `StatusLogger`, pathplanner names, Tuner X, Pigeon 2 (old #20/#21) | Belonged to `lib_6107`/team robot code; **not tracked here** |

### 2.3 Test-suite health — **resolved 2026-12-04**

Baseline before the work (Windows host): 4 mechanism modules failed to import and the rest gave **99 failed / 262 errors /
152 passed**. Causes: 2026 import paths (`wpimath.geometry`, `wpilib.Color`), tests patching `NetworkTableInstance` in
`loggednetwork*` (now tunables-based), removed camelCase names (`Logger.recordOutput`, `replaySource`, `dashboardInputs`…),
stale `RobotBase.isSimulation` mocks, `WPILOGReader.updateTable`, wrong alert topic paths, `onTrue`-style command names.

Now: **470 passed, 0 failed, 0 errors** (`uv run python -m pytest`), 2 s runtime. What was done:

| Area | Change |
|---|---|
| `tests/test_loggedmechanism*.py` | 2027 imports; `NTSendableBuilder` tests rewritten around `publish(table)`; **many functions lacked a `test_` prefix and were never run — renamed**; new `tests/test_mechanism_package.py` |
| `tests/networktables/*` | rewritten for tunables with a new `conftest.py` (`MockTunableBackend`, simulated operator edits, replay helpers) |
| `tests/test_logger.py` | rewritten for the current API with an autouse state save/restore fixture; added console-queue, telemetry-backend, `periodic_after_user`, and `set_replay_source` tests |
| `tests/test_alertlogger.py`, `test_autolog.py`, `test_loggednetworkbutton.py` | renamed API calls; alert topic path fixed; `set_alerts` tests |
| `tests/wpilog/*` | reader tests rewritten with a fake `DataLogReader` + fake records, including the nanosecond regression test; writer mocks use `is_simulation` |
| `tests/test_legacy_aliases.py` | warning assertions removed (see below); new tests for legacy hooks in `process_inputs`, old mechanism module paths, module-alias finder |

**Finding — legacy shim had silently rotted** (fixed as part of P0-1): the 2027 sync deleted `from pykit import _legacy`
from `pykit/__init__.py` and the `logdatareciever.py` forwarding module, `_legacy.py` still mapped
`LoggedDriverStation.saveToTable/loadFromTable` to names that no longer exist (now `save_to_log`/`replay_from_log`), and
`Logger.process_inputs` no longer honoured legacy `toLog`/`fromLog` hooks. All restored. `warn_deprecated()` is
deliberately a no-op (commit `1926611`, "do not spam developers"), so tests no longer expect `DeprecationWarning` from
aliases (the `logdatareciever` module import still warns).

### 2.4 Mechanism2d package move and AKit parity (added 2026-12-04)

**Move status:** `LoggedMechanism{2d,Ligament2d,Object2d,Root2d}.py` → `src/pykit/mechanism/`. AKit layout is
`org.littletonrobotics.junction.mechanism.LoggedMechanism{2d,Ligament2d,Object2d,Root2d}` — same four classes, same
package name, so the layout now matches.

**Move leftovers — all resolved (P0-4):**

| Leftover | Resolution |
|---|---|
| Stale docstring import in `mechanism/LoggedMechanism2d.py:113` | now `from pykit.mechanism import LoggedMechanism2d` |
| Sphinx `automodule:: pykit.LoggedMechanism*` pointing at non-existent modules | removed from `docs/source/pykit.rst`; new `docs/source/pykit.mechanism.rst`, added to the subpackage toctree |
| Empty `mechanism/__init__.py` | re-exports the four classes with `__all__` |
| No shims at old import paths | `_compat.install_module_aliases` meta-path finder (registered in `_legacy.py`) makes `pykit.LoggedMechanism2d` etc. resolve to the **same module objects** as `pykit.mechanism.*`, without recreating the old files |
| Tests not importable | fixed (§2.3) |

**API/object parity vs AKit `main`** (Java classes inspected under `akit/src/main/java/.../mechanism`):

| Aspect | AKit | pykit | Verdict |
|---|---|---|---|
| Classes | `LoggedMechanism2d`, `Root2d`, `Object2d` (abstract), `Ligament2d` | same four | ✅ |
| `LoggedMechanism2d` | ctor `(w, h[, Color8Bit])`, `getRoot`, `setBackgroundColor`, `logTo`, `getTelemetryType`, `logOutput`, `generate3dMechanism` | `__init__`, `get_root`, `set_background_color`, `log_to`, `get_telemetry_type`, `log_output`, `generate3d_mechanism`, plus `publish`, `close` | ✅ (extras: NT `publish`/`close`, a WPILib-`Mechanism2d` heritage) |
| `LoggedMechanismLigament2d` | ctor `(name, length, angle[, weight, color])`, get/set angle (double, `Rotation2d`, `Angle`), length, color, line weight, `logTo`, `getObject2dRange` | all present as snake_case; `set_angle` accepts degrees or `Rotation2d`; `update_entries`, `log_output` | ✅ except units-type overloads (`Distance`/`Angle`) — Python takes plain floats |
| `LoggedMechanismObject2d` | abstract; `append`, `getName`, `generate3dMechanism(seed)`, abstract `getObject2dRange`/`getAngle`; implements `TelemetryLoggable` | non-abstract (no `ABC`), has `append`, `get_name`, `generate3d_mechanism(seed)`, `get_object2d_range`, `get_angle`, `update`/`update_entries`/`log_output`; **does not implement `TelemetryLoggable`** (only `LoggedMechanism2d` does) | ⚠️ |
| `LoggedMechanismRoot2d` | **extends `LoggedMechanismObject2d`**; `setPosition` ×3 (incl. `Translation2d`), `getPosition`, `getX`, `getY`, `getObject2dRange`, `getAngle` | **does not subclass `Object2d`**; only `set_position(x, y)`; **no `get_position`/`get_x`/`get_y`, `get_object2d_range`, `get_angle`**; has `flush` | ❌ |
| Thread safety | all public methods `synchronized` | `record_output` is thread-safe via an off-thread queue drained on the robot thread (P1-2 done); `process_inputs` off-thread warns; everything else robot-thread-only | ✅ for outputs; ⚠️ AKit semantics differ (deferred to next drain, not immediate) |
| Telemetry output | `logTo(TelemetryTable)` (new 2027 telemetry API) | `log_to` → `log_table_to_telemetry` bridge | ✅ equivalent via bridge |

**Net:** the object model and method set match AKit for `Mechanism2d` and `Ligament2d`. Gaps to close:
(1) `Root2d` should subclass `Object2d` and gain getters, `Translation2d` overload, `get_object2d_range`, `get_angle`
(AKit uses these in `generate3dMechanism`); (2) make `Object2d` abstract and a `TelemetryLoggable`; (3) add locking (or
document single-thread contract) to line up with AKit's `synchronized`. Remaining gaps are tracked as **P1-9**; the move
leftovers were closed under P0-4. Not yet verified: wire-format equality of the logged keys
(`.type`, `dims`, `backgroundColor`, `x`/`y`, `angle`, `length`, `color`, `weight`) against AKit — add a golden-key test.

---

## 3. AdvantageKit changes since `v26.0.2` (87 commits) and applicability to pykit

### 3.1 Verified feature delta (`main` vs `v26.0.2`)

| AKit change | Commit(s) / location | pykit status | Applies to Python? | Effort |
|---|---|---|---|---|
| **`findReplayLog()` family** made public: env var `AKIT_LOG_PATH`, AdvantageScope-selected log, user prompt, `addPathSuffix` | `2baccba8`, `4521b734`; `LogFileUtil.java:60-132` | ❌ | Yes (stdin prompt differs; no Gradle) | S |
| **Replay rejected on a real robot** | `f588d2ef`, `Logger.java` | ✅ **done (P0-3)**: `Logger.set_replay_source` ignores the request with a `RuntimeWarning` unless `RobotBase.is_simulation()` and the Logger is not running | Yes (safety) | — |
| **Replay requires HAL sim extensions disabled** | `ed3896e0` (branch `check-sim-extensions`) | ❌ | Partial: RobotPy sim-extension API must be checked | S |
| **Nanosecond-timestamp WPILOG replay fix** — AKit changed `record.getTimestamp() == timestamp` to `timestamp != null` | `d5ecbafe`, `WPILOGReader.java` | ✅ **fixed (P0-2)**: `wpilogreader.py` no longer compares `record.get_timestamp()`; regression test `test_update_table_nanosecond_record_timestamps_still_replay` | Yes — essential, 1-line class of fix | — |
| **WPILOGXZ** (`.wpilogxz`, XZ preset, `withXZCompressionPreset`, `WPILOGEncoder`, `QueuedOutputStream`); **default writer extension is `.wpilogxz` when no `.wpilog` path is given** | `45d2fd6d` (#303); `WPILOGWriter.java:62,94-155,255` | ❌ | Reader: Yes via stdlib `lzma` (S). Writer: optional (M); see §4 for threading | S / M |
| **Vendor log capture** — `Logger.setVendorLogDirectory(dir)` / `disableVendorLogCapture()`; background 200 ms tail of vendor files (CTRE hoot etc.) into the AKit log, `Logger/VendorLogMS` | `53b4383a` (#305); `VendorLogCapture.java` | ❌ | Partial/Yes — Phoenix-dependent; see §4 | M |
| **Built-in alerts** (Logger, console, WPILOGWriter raise alerts; fault getters `getConsoleFault`, `getReceiverQueueFault`) + native **alert capture/preprocessing in Conduit** (`WPI_GetAlerts`) of *WPILib* alerts → `/RealOutputs/Alerts` | `00ce6d00`, `8158f1f0`, `95e36a98` (default-group sort) | ❌ pykit logs only alerts published through its own `AlertLogger` | Needs native `WPI_GetAlerts`; **not exposed in RobotPy** (`wpiutil` has `Alert` but no get-alerts binding) → **cpy6107 candidate** | M |
| **Receiver-queue protection**: capacity 2000 (10 s @ 200 Hz), warning at 20 %, rise-time 3 s, alert min-time 30 s, `Logger/DataReceivers/QueuedCycles` and per-receiver `…MS`; **replay blocks instead of dropping** | `73b08b26`, `93ef5c6f`, `b9a6e242`, `d100dc49`, `9e4f02cf`; `Logger.java:43-76`, `ReceiverThread.java` | ❌ (no queue at all) | Yes once a receiver queue exists (§4) | M (with queue) |
| **Loop-overrun warning configurable**, default watchdog fixes | `565a41b`, `f3aa48d1`, `7eac1c24` | ✅ largely done via `TimedCommandRobot.set_watchdog_timeout` | Yes | — (verify default) |
| **`LoggedOpModeRobot`** | `4ac76fd1` (#283) | ❌ `LoggedRobot` extends `TimedCommandRobot` only | Needs RobotPy/cpy6107 OpMode lifecycle (cpy6107 already exposes `get_opmode[_id]`) | L |
| **System stats**: AKit + WPILib versions; IMU unit metadata; SystemCore fault/network/CAN/IMU schema; epoch-time-valid; first-cycle timing fix | `dad7620d`, `ecdb15ab`, `e64a9023`, `f6ede42d`, `440e4d02`, `b8f1605d`, `25d51d9f` | ❌ pykit still logs the FPGA-era set (`loggablesystemstats.py:186-266`) | Partial: depends on RobotPy 2027 HAL surface; version keys are XS | S–M |
| **Radio logging** without configured team number (Ethernet IP fallback) | `704fb92`, `943ceada`; `RadioLogger.java` | ❌ | Yes — pure Python thread + HTTP (see §4) | S |
| **`mutable` NT property** on publish | `7e18b9b8` | ❌ (`nt4Publisher.py` sets only unit props) | Yes | XS |
| **Match-log renaming** only with FMS attached; may repeat | `a53c23e6`, `eac1f9b` | 🟡 old logic (`wpilogwriter.py:228-256`) | Yes | XS–S |
| **USB drive prefix normalized to uppercase**; USB writing on SystemCore; directory `fsync` | `8b7989a6` (#304), `078c5faa`, `26250067` | 🟡 `default_path_rio = "/U/logs"` | Yes (path handling) | XS |
| **Default path rename** `defaultPathRio` → `defaultPathRobot` | `WPILOGWriter.java:50` | 🟡 cosmetic | Yes (keep alias) | XS |
| **`recordOutput(String, Measure)` → `recordOutputMeasure`** | `Logger.java` | N/A: pykit keeps `unit` as separate param | Keep design | — |
| **Console capture on SystemCore** via `journalctl -f` thread; stderr restore fix | `ef85647b`, `6e101b0a`, `65257754` | 🟡 sys.stdout/sys.stderr wrapping only | Partial (see §4) | S–M |
| `LoggedPowerDistribution` direct-CAN-frame code removed | `5cc542cb` | ✅ already HAL-only | — | — |
| Windows ARM64 / signed binaries / Java 21 / CI / docs / templates | various | N/A | No | — |
| Protobuf/Record warnings removed | `5d678ece` | N/A | No | — |

### 3.2 Branch status (verified against `main`)

| Branch | Verdict on 2026-12-04 | Notes |
|---|---|---|
| `wpilogxz` / `vendor-log-capture` / `vendor-log-capture-improvement` | **Landed on `main`** as #303 (`45d2fd6d`) and #305 (`53b4383a`). The branches' remaining "unique" commits are pre-squash history plus a few follow-ups (`2f4abac9` error handling, `e0fd7427` vendor-log rename fix, `384bbdcf`). The `-improvement` branch additionally carries the standalone `WPILOGEncoder`/`QueuedOutputStream` refactor (+1125/−267) | Re-diff before porting: `git diff main...origin/vendor-log-capture-improvement` shows only follow-up fixes worth cherry-picking mentally |
| `normalize-usb-prefix` | **Landed** (#304, `8b7989a6`) | uppercase `/U` match |
| `output-multithreading` | **Still unmerged** (`74365602`, +480/−140: `LogTable`, `Logger`, `ThreadingTest`). `drainAsyncQueue` does not exist on `main` | Background-thread `recordOutput` queue drained each cycle; `processInputs` stays main-thread only. Directly relevant to pykit (§4, item T-2) |
| `2027-templates` | **Unmerged** (3 commits; Spark swerve refresh, vendordeps: removes `URCL.json`, `WPILibNewCommands.json`; adds `CommandsV3.json`, `ReduxLib.json`) | Confirms URCL is going away; no library API impact |
| `loggedopmoderobot`, `wpilog-flush-fix`, `unit-metadata`, `check-sim-extensions` | Landed (#283, #286, unit metadata, `ed3896e0`) | |
| `pbtest` | Experimental native protobuf conduit logger; stale | Ignore |
| `ns-dev*` | Northstar vision | Not AdvantageKit core |

### 3.3 Public `Logger` API delta (Java, `v26.0.2` → `main`)

Added: `getConsoleFault()`, `setVendorLogDirectory(String)`, `disableVendorLogCapture()`. Renamed: `recordOutput(String, Measure)`
→ `recordOutputMeasure`. **Removed: `registerURCL(...)`**. Unchanged (and still missing in pykit): `runEveryN`,
`disableRobotBaseCheck`, `setConsoleSource`, `invokePeriodicBefore/AfterUser`, `getReceiverQueueFault`, 14
`Enum`/`Record`/`Struct`/`Proto` `recordOutput` overloads.

---

## 4. Threads and native code in AdvantageKit — what can pykit / cpy6107 do?

### 4.1 Inventory of AKit concurrency and native components (`main`)

| # | AKit component | Where | Mechanism | Why it is threaded/native |
|---|---|---|---|---|
| 1 | **Receiver thread** | `Logger.java:43-76,268-302`, `ReceiverThread.java:17-112` | Daemon `AdvantageKit_LogReceiver`; `ArrayBlockingQueue<LogTable>(2000)`; serial `putTable` for **all** receivers (WPILOG, NT4, RLOG); per-receiver timing swap buffers; drain-then-join on `end()` | Moves file/NT/compression work off the 20 ms loop |
| 2 | **Conduit** (native C++ + JNI + FlatBuffers) | `akit/src/main/native/cc/{wpilibio,ds_reader,pdp_reader,system_reader,alert_reader}.cc` (~1,064 C++ lines), `jni_interface.cc`, `native.gradle`; Java `ConduitApi` | One synchronous `captureData()` per cycle fills a direct `ByteBuffer`; reads DS/joysticks, PDP/PDH, system stats (battery, CAN, network, IMU), and `WPI_GetAlerts` | Avoid hundreds of JNI calls/allocations per cycle; reach C-only HAL/`WPI_*` APIs |
| 3 | **Console capture** | `ConsoleSource.java:98-177` | Daemon thread runs `journalctl -f`, `ArrayBlockingQueue<String>(100)`, drained by main loop; blocks on full; raises a console-fault alert | Systemd journal is only reachable via a subprocess |
| 4 | **Vendor log capture** | `VendorLogCapture.java:37-69,100-253,390` | WPILib `Notifier` (200 ms) tails files; per-log `ConcurrentLinkedQueue<byte[]>` + `AtomicInteger queuedBytes` (10 MB cap); main thread drains each cycle; disabled in replay | Slow file I/O must not block the loop |
| 5 | **RadioLogger** | `RadioLogger.java:37-90` | `Notifier` `AdvantageKit_RadioLogger` polls `http://10.TE.AM.1/status` (HTTP) | Blocking network I/O |
| 6 | **RLOG server** | `rlog/RLOGServer.java:78-212` | Accept thread + 20 ms broadcast thread, `ArrayBlockingQueue<byte[]>(500)` | Sockets |
| 7 | **WPILOGWriter** | `wpilog/WPILOGWriter.java`, `QueuedOutputStream`, `WPILOGEncoder` | **No own thread**: runs on receiver thread; 250 ms flush (now by *log* timestamp); XZ encode on that thread | Receiver thread provides the isolation |
| 8 | **NT4Publisher** | `networktables/NT4Publisher.java` | Runs on receiver thread (NT networking itself is WPILib native) | — |
| 9 | **Robot loop** | `LoggedRobot.java`, `LoggedOpModeRobot.java` | HAL notifier + watchdog on main thread | Deterministic 20 ms timing |
| 10 | **Not threaded**: `LoggedSystemStats`, `LoggedDriverStation`, `LoggedPowerDistribution`, `AlertLogger`, autolog processor | — | Synchronous in the robot loop | — |
| 11 | **Unmerged** `output-multithreading` | `Logger.java`, `LogTable.java` | Off-thread `recordOutput` → async queue drained on main thread | Safe logging from vision/odometry threads |

Changed since `v26.0.2`: Conduit gained `alert_reader`, `systemcore_structs`, expanded `system_reader`; PDP/REV
direct-CAN utilities (`pdp_util`, `PDHFrames`, `HALUtil`) were deleted; `ConsoleSource.Systemcore`, the receiver
diagnostics/alerts, `QueuedOutputStream`, `VendorLogCapture`, `RadioLogger` rework are new or reworked.

### 4.2 Python constraint that shapes every decision

pykit runs on CPython 3.14 (GIL build in the RobotPy wheels; verify before assuming free-threading). A Python worker
thread helps only while it is **blocked in I/O or in a C extension that releases the GIL** (`socket`, `subprocess`
pipes, file reads, `lzma`, nanobind code with `gil_scoped_release`). Pure-Python work on a second thread (e.g.
serializing `LogTable` → bytes) **competes with the robot loop for the GIL** and can make a 20 ms loop worse. So the
rule used below: *I/O-bound ⇒ Python thread is fine; CPU/serialization-bound or HAL-polling ⇒ consider cpy6107.*

**Confirmed assumption (2026-12-04): GIL build, no free-threading.** Vendor modules may not support free-threaded
CPython, so the interpreter must keep the GIL. Consequences for the plan:

- A pure-Python receiver thread (P2-1) gives **no CPU parallelism**; it only hides blocking I/O. Treat it as a latency
  decoupler, not a throughput win, and gate it on the C-0 benchmark.
- Work that must scale (serialization, delta detection, per-cycle HAL polling) belongs in **cpy6107 with the GIL
  released** (C-2/C-3). That raises the relative value of the C++ items versus the earlier draft.
- Any Python thread must do its blocking call with the GIL released and hand results to the robot thread through
  `queue.SimpleQueue` (the pattern already in `Logger._console_queue`); never touch `LogTable` off-thread.
- cpy6107 worker threads must hold the GIL only around Python callbacks (already its rule).

`cpy6107` constraints (from its `AGENTS.md`/docs): C++23, nanobind bindings only in `bindings/module.cpp` (no
`nanobind.h`/`Python.h` in `include/` or `src/`), zero-warning policy, Doxygen on public APIs, Linux x86_64 (glibc ≥ 2.41
for a8) with SystemCore ARM64 planned and Windows/macOS unsupported; `start_competition` already releases the GIL and
every Python callback re-acquires it; **no thread pool, queue, logger, or DataLog code exists yet** (`PLAN-2` step 9a
and `TODO.md:108-115` leave a bounded handoff queue unimplemented); CMake already discovers WPILib `datalog`,
`ntcore`, `telemetry`.

### 4.3 Feasibility matrix

| AKit item | In pykit (pure Python)? | In cpy6107 (C++)? | Recommendation |
|---|---|---|---|
| **1. Receiver thread + bounded queue** | **Possible but limited.** `queue.Queue(2000)` + `threading.Thread` is trivial, but `LogTable.clone()` and `put_table()` serialization are pure Python → GIL contention. Gain is real only if receivers block in native I/O (WPILOG writer already offloaded; `NT4Publisher` publishes through native NT calls) | **Best fit for a true off-GIL receiver**: C++ `jthread` + bounded queue + `wpi::log::DataLog` writer and `ntcore` publisher, fed with compact typed batches. Python still pays one conversion per entry on the robot thread unless batching/delta detection moves into C++ | **Two-stage.** (a) Python receiver thread + queue + alerts + replay-block semantics (M); measure with `Logger/*MS` on SystemCore. (b) Only if measurements show Python serialization dominating, move the *per-cycle delta + serialize + write* into a cpy6107 `LogReceiverQueue` (L–XL). Matches previous items 14/15 "gated on Systemcore benchmark" |
| **2. Conduit (batched native capture)** | Yes, but each field is a separate nanobind/HAL call + Python object (hundreds/cycle for 6 joysticks × axes/buttons/POV). `LoggedDriverStation`/`LoggedSystemStats` already throttle (`save_pass % 199/499`) | **Strong candidate**: a single C++ `capture()` that releases nothing but returns one packed buffer/dict (DS, joysticks, system, PDP) — same reason AKit did it (avoid per-call overhead). Also the **only way** to get WPILib alerts (`WPI_GetAlerts` is C-only and not bound in RobotPy) | **cpy6107 `Conduit`-style module, phased**: (1) alert capture (`WPI_GetAlerts`) — new capability, M; (2) joystick/DS batch — only if profiling shows DS cost, M; (3) system-stats/IMU/CAN/network batch for the SystemCore schema, M–L |
| **3. Console capture (`journalctl -f`)** | **Yes.** `subprocess.Popen(["journalctl","-f",…])` + reader thread blocks in a pipe read (GIL released) → `queue.SimpleQueue` (pattern already used by `_ConsoleRecorder`). Also add fd-level capture (`os.dup2` to a pipe) so C++/HAL prints that bypass `sys.stdout` are captured | Not needed | **pykit only (S–M).** Add a console fault flag + built-in alert like AKit |
| **4. Vendor log capture** | **Yes (I/O-bound).** `threading.Thread` tailing files (`open().read()` releases the GIL), per-log `collections.deque`/`queue` of bytes with a byte-cap counter, drained in `periodic_after_user`; rename with match log. Python also lacks a Phoenix hook, so staging dir convention (`/U/logs/...`) must match `SignalLogger.set_path` | Optional: C++ file tail would avoid GIL for the copy loop, but copy volume is small | **pykit first (M).** Revisit if GIL contention shows up. Disabled in replay |
| **5. RadioLogger** | **Yes, trivially**: `threading.Thread` + `urllib.request` against `http://10.TE.AM.1/status` (and Ethernet-IP fallback) every N s; store JSON; main thread logs `RadioStatus/Connected`, `Status` (`json` type) | Not needed | **pykit only (S).** Real robot only |
| **6. RLOG server** | Yes (`socketserver`/threads) | Not needed | **Defer (L).** WPILOG + NT4 cover AdvantageScope; RLOG is the lowest value of the "gap" items |
| **7. WPILOGWriter on its own thread / XZ encoding** | Writer already uses native `DataLogBackgroundWriter`. For `.wpilogxz`, Python's `lzma` releases the GIL during compression, so a Python writer thread is viable. But `DataLogBackgroundWriter` writes to a *file*, not a stream, so XZ needs either post-hoc compression of closed segments or a custom DataLog sink | C++ can run `liblzma` on its own thread and write via a custom `wpi::log::DataLog` sink | **Reader first (S, `lzma`).** Writer: start with "compress on `end()`/on rotate" (S–M, no robot-thread cost); in-flight streaming XZ only if needed (L) |
| **8. NT4Publisher on receiver thread** | NT writes are native/non-blocking already; main cost is Python delta detection (`nt4Publisher.py`) | Same as #1(b) | Covered by #1 |
| **9. Robot loop (HAL notifier, watchdog)** | — | ✅ **Already done** (`TimedCommandRobot`) | Extend: `LoggedOpModeRobot` analog; expose receiver-queue/overrun diagnostics through `LoopTiming` |
| **11. Thread-safe `record_output`** (unmerged AKit branch) | **Yes — pure Python.** pykit already has the pattern twice: `Logger._console_queue` and `BufferedPykitBackend`. Add a main-thread-id check: off-thread `record_output` enqueues to a `SimpleQueue`, drained next cycle; `process_inputs` off-thread → no-op + warning (AKit's rule) | Not needed | **pykit only (S–M).** High value for vision/odometry worker threads; also makes the receiver-thread work safer |
| `runEveryN`, lazy `record_output` | Yes (pure Python) | No | pykit only (S) |

### 4.4 What cpy6107 should *not* do

- No Python objects on C++ worker threads without `gil_scoped_acquire`; workers consume only primitive/`std::string`/byte
  buffers.
- Do not re-implement `LogTable`/`LogValue` in C++ until profiling proves the Python cost; it would fork the data model
  and break `LogReplaySource` compatibility.
- Do not add RLOG, radio HTTP, or journalctl handling in C++ — Python threads are adequate for those.

### 4.5 Suggested cpy6107 roadmap (in dependency order)

| Phase | Deliverable (C++ in `include/cpy6107/...`, `src/...`, one binding block in `bindings/module.cpp`) | Why | Effort |
|---|---|---|---|
| C-0 | ✅ **Pi CM5 run done (Appendix B)**, Windows 11 run historical (Appendix C); SystemCore re-run still needed (paced-loop mode now exists, Appendix B.5). Microbenchmark harness on SystemCore/roboRIO-class hardware: time `LogTable.clone`, `put_table` per receiver, `LoggedDriverStation.save_to_log`, `LoggedSystemStats` per cycle, GIL hold time | Decide whether C-2/C-3 are needed; the existing `Logger/*MS` keys give the baseline | S |
| C-1 | `cpy6107.alerts.get_alerts()` wrapping `WPI_GetAlerts` (grouped/sorted like AKit `alert_reader.cc`, generation counter to skip unchanged cycles) | Only way to log WPILib built-in alerts; no RobotPy equivalent | M |
| C-2 | `LogReceiverQueue`: bounded (default 2000) MPSC queue of typed entry batches + `std::jthread` + sinks (`DataLogSink` via `wpi::log::DataLog`, `NtSink`); drop-oldest for NT, lossless + `Logger/Dropped` for WPILOG, **block in replay**; warning/fault state getters; drain+join in `end()`; per-sink timing | C++ analogue of AKit `ReceiverThread` without GIL cost | L–XL |
| C-3 | `Conduit`-style `capture()` (DS/joysticks → packed buffer; system stats; PDP), feeding existing `LoggedDriverStation`/`LoggedSystemStats` | Cuts per-cycle Python/HAL call count | M–L |
| C-4 | Optional `VendorLogTail` (C++ file tail with byte-capped queue) | Only if Python thread shows GIL pressure | M |
| C-5 | `LoggedOpModeRobot` base (needs OpMode lifecycle in `TimedCommandRobot`) | Mirrors AKit `LoggedOpModeRobot` | L |

**Packaging decision needed:** pykit currently **hard-depends** on `cpy6107 >= 2027.0.0a8.post14`
(`pyproject.toml`) and imports it unconditionally in `loggedrobot.py`. cpy6107's own docs prescribe an *optional* import
with pure-Python fallback; cpy6107 is Linux-only today (README/AGENTS), so a hard dependency blocks unit-testing on
Windows/macOS dev machines. Decide: keep hard dependency (simplest) vs. optional extra + fallback loop (S–M).

---

## 5. Consolidated backlog

Priority: **P0** blocking/correctness, **P1** parity with AKit `main` that users will hit, **P2** valuable, **P3**
optional/defer. "Where": **Py** pykit only, **C++** cpy6107 involvement, **Both**.

| # | Item | Baseline | Pri | Where | Effort |
|---|---|---|---|---|---|
| P0-1 | ✅ **Done 2026-12-04** — Re-baselined the test suite: 470 passed / 0 failed (was 99 failed + 262 errors + 4 import errors); restored the rotted legacy shim (see §2.3) | internal | P0 | Py | M |
| P0-2 | ✅ **Done** — nanosecond-timestamp replay fix in `wpilogreader.py` + regression test | AKit `d5ecbafe` | P0 | Py | XS |
| P0-3 | ✅ **Done** — `Logger.set_replay_source` rejects replay on a real robot or once running (RuntimeWarning); 4 tests | AKit `f588d2ef` | P0 | Py | XS |
| P0-4 | ✅ **Done** — `mechanism/` move finished: docstring import, Sphinx (`pykit.mechanism.rst`), `__init__` re-exports, old-path module aliases, tests | internal | P0 | Py | XS |
| P0-5 | ✅ **Done** — **Commit & CI hygiene**: work committed; upstream `check.yml`/`package.yml` replaced by `ci.yml` (pytest + branch coverage + HTML artifact + `--cov-fail-under=65`, build job); `AGENTS.md` refreshed. Follow-ups: raise ratchet to 90; adapt `release.yml` (still Python 3.13/upstream); add ruff `code-quality.yml` (existing findings now fixed: `ruff check src tests` is clean; test-idiom rules ignored via `per-file-ignores`) | internal | P0 | Py | S |
| P1-10 | ✅ **Done** — **Coverage uplift** (Appendix A): 72.8% → 97.7% line, 59.2% → 93.5% branch; 697 tests | internal | P1 | Py | L |
| P1-11 | ✅ **Done** — **`NT4Publisher` hygiene**: per-instance `last_table`/`publishers`/`units` now created in `__init__` (regression test added); debug `print` removed | internal | P1 | Py | XS |
| P1-13 | **New (from C-0)**: reduce `LogTable.put` / `LogValue` build cost (~2 µs/key on PC, ~4.5 µs/key on Pi); optional `put_many`; bench with `benchmarks/c0_gil_benchmark.py` | Appendix B | P1 | Py | S–M |
| P1-12 | ✅ **Done** — **Legacy API decision**: added `Logger` (14 names) and `LoggedRobot` (3 names) camelCase aliases with parametrized tests; AGENTS.md updated. `warn_deprecated` remains a deliberate no-op | internal | P1 | Py | S |
| P1-9 | ✅ **Done** — **Mechanism2d parity**: `Root2d` now subclasses `Object2d` (inherits `append`/`update`/`close`/`generate3d_mechanism`), adds `get_position`/`get_x`/`get_y`, `set_position(Translation2d)`, `get_object2d_range`/`get_angle` (0), optional-seed `generate3d_mechanism`; `Object2d` is abstract (`get_object2d_range`/`get_angle`) and a `TelemetryLoggable` (`log_to`); `RLock` on `Object2d`/`Root2d`. **Wire-key fix:** AKit logs root `position` as `double[2]`; pykit now logs `position` and keeps `x`/`y` for older readers. Not done: locking in `Ligament2d` setters; `Distance`/`Angle` unit overloads | AKit `mechanism/*` | P1 | Py | S |
| P1-1 | ✅ **Done** — `pykit.logfileutil`: `add_path_suffix`, `find_replay_log` (+ `_env_var` / `_advantage_scope` / `_user`), `AKIT_LOG_PATH`; tests `tests/test_logfileutil.py`. Not done: wiring `_sim` suffix into `WPILOGWriter` | AKit `2baccba8`, `ed3896e0` | P1 | Py | S |
| P1-2 | ✅ **Done** — Thread-safe `record_output`: off-thread calls are queued (bounded, `Logger.OFF_THREAD_QUEUE_MAX`=10 000, overflow dropped and counted in `Logger/OffThreadOutputsDropped`) and applied on the robot thread in `periodic_after_user` (`Logger.drain_output_queue`); `process_inputs` off-thread warns and does nothing; "main" thread = the one that called `start()`. Tests: `tests/test_logger_threading.py` (12). Not covered (by design): other `Logger`/`LogTable` APIs remain robot-thread-only | AKit `output-multithreading` | P1 | Py | S–M |
| P1-3 | ✅ **Partly done** — `WPILOGReader` reads `.wpilogxz` (`lzma`, in-memory); tests `test_wpilogreader_xz.py`. Writer side remains P3-2 | AKit #303 | P1 | Py | S |
| P1-4 | ✅ **Partly done** — `pykit.version`; `Versions/PyKit` and `Versions/WPILib` logged by `LoggedSystemStats`. Schema-version marker **dropped** (AKit has no such marker in source). Not done: moving OS keys under `Versions/` | AKit `dad7620d` | P1 | Py | XS–S |
| P1-5 | ✅ **Mostly done** — match rename only when `FMSAttached`, repeatable, event text, fixed time-valid key (`SystemStats/EpochTimeValid`); `wpilog/usbdriveutil.py` (`/U`–`/Z` prefix normalize, real robot only). Not done: `default_path_robot` alias | AKit `eac1f9b`, `8b7989a6`, `a53c23e6` | P1 | Py | S |
| P1-6 | ✅ **Done** — new NT topics and the timestamp topic get `mutable=false` (via `set_property`, not `generic_publish_ex`) | AKit `7e18b9b8` | P1 | Py | XS |
| P1-7 | ✅ **Done** — `LogTable.put`: Enum → name, Enum list → string array, 2D lists → `key/length` + `key/<i>`; getters `get_enum`, `get_enum_array`, `get_2d_array`. **Behavior change:** `IntEnum`/str-enums are now logged by name instead of value | AKit `v26.0.2` | P1 | Py | M |
| P1-8 | ✅ **Done** — `_faultalert.FaultAlert` (`wpiutil.Alert`); `Logger.get_console_fault()` / `get_output_queue_fault()` (AKit's receiver-queue fault mapped to the output queue, as pykit has no receiver queue) with alerts; `WPILOGWriter.get_failed_fault()` + alert. Tests `test_logger_faults.py` | AKit `00ce6d00` | P1 | Py | S–M |
| P2-1 | Receiver queue + receiver thread (Python): bounded queue, warning/fault alerts, `Logger/DataReceivers/QueuedCycles` + per-receiver MS, replay-blocks, drain/join in `end()`. ****C-0 results (Appendices B, C): inline receivers cost ~0.9 µs/key (Windows) to ~1.6 µs/key (Pi); a 2nd Python thread hurt on Windows but, in the paced-loop test on the Pi (B.5), recovered the receiver cost for ~700–1500-key tables — build opt-in with drop-with-alert; useless below ~500 keys and lossy above capacity.** Under the GIL this only decouples blocking I/O (NT publish, file writes); it does not parallelise serialization** — build only after C-0 shows inline receivers hurt loop time, and prefer C-2 if CPU-bound | AKit `93ef5c6f`, `d100dc49` | P2 (gated on C-0 benchmark) | Py | M–L |
| P2-2 | WPILib built-in alert capture via cpy6107 `get_alerts()` (C-1) + `/RealOutputs/Alerts` merge | AKit `8158f1f0` | P2 | **C++ + Py** | M (+S pykit glue) |
| P2-3 | Lazy `record_output` (supplier) and `run_every_n` | AKit `v26.0.2` | P2 | Py | S |
| P2-4 | Radio logger (thread + HTTP, Ethernet-IP fallback) | AKit `704fb92` | P2 | Py | S |
| P2-5 | Console capture on SystemCore (`journalctl -f` thread) + fd-level capture | AKit `ef85647b` | P2 | Py | S–M |
| P2-6 | SystemCore `LoggedSystemStats` schema (faults, network, CAN, IMU) | AKit `e64a9023` et al. | P2 (blocked on RobotPy 2027 HAL surface; Conduit C-3 may supply it) | Both | M–L |
| P2-7 | Vendor log capture (thread tailing hoot/etc., byte-capped queue, rename with match log, `Logger/VendorLogMS`) | AKit #305 | P2 | Py (C++ optional) | M |
| P2-8 | Decide hard vs optional `cpy6107` dependency (+ pure-Python fallback loop) | internal | P2 | Both | S–M |
| P3-1 | **C-0 done (Appendix B, Pi): table build (~4.5 µs/key) dominates; full logging is ~79 % of the loop at 2000 keys; decide after P1-13 and a SystemCore re-run.** Receiver/Conduit moved into cpy6107 (C-2, C-3) — **raised in importance by the GIL-only assumption**: it is the only route to real parallelism; decide right after C-0 | AKit Conduit/ReceiverThread | P3→P2 if C-0 shows CPU-bound receivers | C++ | L–XL |
| P3-2 | WPILOGXZ **writer** (compress on rotate/end first; streaming only if needed) | AKit #303 | P3 | Py/C++ | S–M / L |
| P3-3 | `LoggedOpModeRobot` analog (needs OpMode lifecycle in cpy6107) | AKit #283 | P3 (beta-dependent) | Both | L |
| P3-4 | RLOG server | AKit `rlog` | P3 | Py | L |
| P3-5 | `Logger.AdvancedHooks`/`disable_robot_base_check`, `set_console_source` | AKit | P3 | Py | S |
| P3-6 | ✅ **Partly done** — "Record" logging: `LogTable.put` logs dataclass instances field-by-field (`key/<field>`, nested, Enum → name). Protobuf logging still not implemented (low value) | AKit | P3 | Py | M |
| — | ~~`register_urcl`~~ | removed upstream | **Dropped** | — | — |
| — | ~~`add_data_reciever` typo, PEP 8 rename, `bus_id`/CAN port~~ | done | ✅ | — | — |

### 5.1 Rough totals

| Bucket | Items | Estimate |
|---|---|---|
| P0 done | P0-1…5 | ✅ delivered |
| P1 done | P1-1…P1-12 (P1-3/4/5 with small leftovers noted in the rows) | ✅ delivered |
| P1 leftovers | ✅ closed: `default_path_robot` (legacy `default_path_rio` honoured), `_sim` suffix wired in templates via `add_path_suffix` (an AKit template idiom), `Ligament2d` locking; schema marker dropped (not in AKit). Remaining: writer-side xz (P3-2) | ✅ delivered |
| P2 (threads, native alerts, radio/console/vendor) | P2-1…8 | ~16–28 d |
| P3 (large / gated / optional) | P3-1…6 | ~25–45 d |

Suggested order: `release.yml` / `code-quality.yml` → P1-13 (table-build cost) → on-robot C-0 re-run → P2-2/P2-1 or C-2 per Appendix B → remainder. Every item lands with tests (≥ 90 % on touched
modules; see Appendix A).

---

## 6. Risks, assumptions and open questions

1. **Benchmark first.** No evidence yet that Python serialization on a receiver thread is cheaper than inline; with the
   confirmed GIL-only constraint it almost certainly is not for CPU-bound work, so the C-0 benchmark must also record GIL
   hold time. (Resolved: free-threaded CPython is *not* an option because of vendor modules.)
2. **`DataLogBackgroundWriter` back-pressure**: `BufferFull()` pauses logging until `resume()` (see
   `WPILOG-Background-Writer.md`); AKit's replay-blocks/lossless behavior needs an explicit design on the pykit side.
3. **`WPI_GetAlerts` exposure** was inferred from `wpiutil` having `Alert` but no get-alerts binding in the installed
   2027 a8 wheels; confirm against `mostrobotpy` before committing to C-1.
4. **XZ + `DataLogReader`**: verify whether `wpilog.DataLogReader` accepts a buffer/stream; otherwise decompress to a
   temp file before replay.
5. **Phoenix log staging**: vendor capture needs Phoenix `SignalLogger` configured to the staging directory *after*
   pykit starts; today team code disables `SignalLogger`.
6. **cpy6107 platform scope** (Linux x86_64 / future SystemCore ARM64): any C++ item here inherits that limit.
7. **AKit churn**: `main` is alpha (`v27.0.0-alpha-7`); the 2027 beta may rename items. Re-run this comparison at beta.

---

## Appendix A — Code and branch coverage tracker

**Current: 2026-12-04 (after P1 leftovers), 770 tests, ~98% combined line+branch, Windows host, Python 3.14.4, `pytest-cov` with branch measurement.**
Command: `uv run python -m pytest --cov=pykit --cov-branch --cov-report=html:htmlcov --cov-report=term`
(HTML report: `htmlcov/index.html`, git-ignored; open it in a browser for per-line/per-branch drill-down).

| Metric | Covered / total | % |
|---|---|---|
| Lines | 1,847 / 1,891 | **97.7** |
| Branches | 544 / 582 | **93.5** |
| Combined (coverage.py "total") | | **96.7** |

Targets: CI ratchet is `--cov-fail-under=65` in `ci.yml`; **raise to 90**. New code from backlog items must land with
≥ 90 % line and branch coverage of the touched module. Note: 100 % here is *executed* coverage using fakes/mocks for
HAL, DriverStation, NT and `LoggedRobot`'s native base; it does not prove wire-format parity with AdvantageKit.

| Module | Stmts | Miss | Line % | Branches | Br. missed | Branch % | Combined % |
|---|---:|---:|---:|---:|---:|---:|---:|
| `LoggedNetworkButton.py` | 6 | 0 | 100 | 0 | 0 | – | 100 |
| `__init__.py` | 1 | 0 | 100 | 0 | 0 | – | 100 |
| `_compat.py` | 67 | 6 | 91 | 14 | 1 | 93 | 91 |
| `_legacy.py` | 22 | 0 | 100 | 2 | 0 | 100 | 100 |
| `alertlogger.py` | 42 | 0 | 100 | 12 | 0 | 100 | 100 |
| `autolog.py` | 135 | 12 | 91 | 66 | 14 | 79 | 87 |
| `inputs/loggableds.py` | 79 | 0 | 100 | 12 | 0 | 100 | 100 |
| `inputs/loggablepowerdistribution.py` | 32 | 0 | 100 | 4 | 0 | 100 | 100 |
| `inputs/loggablesystemstats.py` | 45 | 0 | 100 | 12 | 0 | 100 | 100 |
| `logdatareceiver.py` | 7 | 0 | 100 | 0 | 0 | – | 100 |
| `logdatareciever.py` (legacy shim) | 5 | 0 | 100 | 0 | 0 | – | 100 |
| `loggedrobot.py` | 74 | 0 | 100 | 4 | 0 | 100 | 100 |
| `logger.py` | 270 | 8 | 97 | 82 | 6 | 93 | 96 |
| `logreplaysource.py` | 9 | 0 | 100 | 0 | 0 | – | 100 |
| `logtable.py` | 134 | 0 | 100 | 50 | 0 | 100 | 100 |
| `logtracer.py` | 45 | 0 | 100 | 8 | 0 | 100 | 100 |
| `logvalue.py` | 85 | 0 | 100 | 22 | 0 | 100 | 100 |
| `mechanism/LoggedMechanism2d.py` | 80 | 4 | 95 | 26 | 1 | 96 | 95 |
| `mechanism/LoggedMechanismLigament2d.py` | 93 | 5 | 95 | 32 | 5 | 84 | 92 |
| `mechanism/LoggedMechanismObject2d.py` | 49 | 0 | 100 | 12 | 0 | 100 | 100 |
| `mechanism/LoggedMechanismRoot2d.py` | 69 | 0 | 100 | 24 | 0 | 100 | 100 |
| `mechanism/__init__.py` | 5 | 0 | 100 | 0 | 0 | – | 100 |
| `networktables/loggeddashboardchooser.py` | 51 | 1 | 98 | 10 | 2 | 80 | 95 |
| `networktables/loggednetworkboolean.py` | 7 | 0 | 100 | 0 | 0 | – | 100 |
| `networktables/loggednetworkinput.py` | 10 | 0 | 100 | 2 | 0 | 100 | 100 |
| `networktables/loggednetworknumber.py` | 9 | 0 | 100 | 0 | 0 | – | 100 |
| `networktables/loggednetworkstring.py` | 7 | 0 | 100 | 0 | 0 | – | 100 |
| `networktables/loggednetworkvalue.py` | 38 | 0 | 100 | 2 | 0 | 100 | 100 |
| `networktables/nt4Publisher.py` | 64 | 5 | 92 | 32 | 6 | 81 | 89 |
| `telemetry_bridge.py` | 81 | 0 | 100 | 16 | 0 | 100 | 100 |
| `wpilog/wpilogconstants.py` | 3 | 0 | 100 | 0 | 0 | – | 100 |
| `wpilog/wpilogreader.py` | 91 | 1 | 99 | 50 | 1 | 98 | 99 |
| `wpilog/wpilogwriter.py` | 176 | 2 | 99 | 88 | 2 | 98 | 98 |
| **Total** | **1,891** | **44** | **97.7** | **582** | **38** | **93.5** | **96.7** |

**Remaining gaps:** `autolog` (14 missed branches), `logger` (8 lines / 6 branches), `_compat` (6 lines),
`nt4Publisher` (6 branches), `LoggedMechanismLigament2d`/`LoggedMechanism2d`, `loggeddashboardchooser`. Not measured:
Linux/real-robot-only paths and the actual cpy6107 native loop (`LoggedRobot` tests fake the base class).
Test caveat: constructing many native `LoggedRobot` objects in one process hung the suite, so `tests/test_loggedrobot.py`
shares a single instance; pytest also prints nanobind "leaked function" noise at interpreter exit (harmless, from
the native modules).

**History**

| Date | Tests | Line % | Branch % | Combined % | Note |
|---|---:|---:|---:|---:|---|
| 2026-12-04 (before) | 152 passed / 361 failing or erroring | n/a | n/a | n/a | not measurable: suite red |
| 2026-12-04 (after P0) | 470 passed | 72.8 | 59.2 | 69.6 | first green baseline |
| 2026-12-04 (after P1-10) | 697 passed | 97.7 | 93.5 | 96.7 | coverage uplift on writer, inputs, loggedrobot, logtable, tracer, bridge |
| 2026-12-04 (after P1-2) | 709 passed | 97.7 | ~94 | ~97 | `logger.py` now 312 stmts / 8 missed (all pre-existing lines); new threading code fully covered |
| 2026-12-04 (after P1-1, P3-6) | 723 passed | 97.8 | ~94 | ~97 | new `logfileutil.py` and `logtable.py` 100% |
| 2026-12-04 (after P1-3…P1-9) | 759 passed | 98.1 | 94.1 | 97.2 | new `version`, `_faultalert`, `usbdriveutil`; Mechanism2d root/object parity; lowest: `autolog` 87%, `nt4Publisher` 89%, `_compat` 91% |
| 2026-12-04 (after P1 leftovers) | 770 passed | ~98 (combined) | — | — | `autolog` 94%, `nt4Publisher` 99%, `wpilogwriter` 99%; lowest now `Ligament2d` 93%, `autolog` 94% |

## Appendix B — C-0 GIL benchmark on Raspberry Pi CM5 (run 2026-12-06)

**Harness:** `benchmarks/c0_gil_benchmark.py --cycles 200`, same workload as Appendix C (N keys, mixed types, 50 % changing).
**Host:** Raspberry Pi Compute Module 5 (`pivision`), 4× Cortex-A76, 4 GB, Raspberry Pi OS (Linux 6.18, aarch64),
CPU governor `ondemand` (1.8 GHz idle reading; see B.6 for the `performance` comparison), CPython 3.14.9 **with the GIL** (pyenv), `uv sync --group dev`,
RobotPy 2027.0.0a8, sources from commit `d2f2d1e`. Not SystemCore (also a Pi CM5-class SoC, so the closest proxy so far,
but running a desktop OS image and without the robot's real-time tuning). Raw data: `docs/c0_pi_gil.json` (local only, see below).

**Raw data and re-run procedure (for the SystemCore comparison).** `docs/c0_pi_gil.json` holds the full Pi results
(python version, `gil_enabled`, cycles, per-size mean/p50/p99/max for each step, and the GIL-interaction numbers). It is
deliberately **not committed**: it is excluded through the local `.git/info/exclude` (`docs/c0_*.json`), so it exists
only on this machine and must be copied manually if the checkout is moved. To compare against a SystemCore:

1. Copy the repo (e.g. `git archive HEAD`) to the target, `uv sync --group dev` with the GIL build of CPython 3.14.
2. Run `PYTHONPATH=src uv run --no-sync python benchmarks/c0_gil_benchmark.py --cycles 200 --json c0_systemcore_gil.json`
   (same harness commit `d2f2d1e` or later, same `--cycles`; note the CPU governor and any load).
3. Save it as `docs/c0_systemcore_gil.json` (also local-only via the same exclude pattern) and diff the `sizes.<N>.<step>.mean_ms`
   and `gil.<N>` values against `c0_pi_gil.json`; add the table as a new appendix.

### B.1 Per-cycle cost (mean ms; Windows 11 from Appendix C in brackets)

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

### B.2 GIL interaction (pure-Python "robot" work of ~3.7 ms per cycle)

| Keys | Work alone | Work + receiver inline | Main thread with receiver in 2nd thread | Total wall (threaded) |
|---|---|---|---|---|
| 100 | 3.72 | 3.89 | 3.75 | 3.90 |
| 500 | 3.72 | 4.54 | 3.72 | 4.51 |
| 2000 | 3.72 | 7.07 | 3.73 | 7.05 |

Unlike Windows, on Linux the main thread was **not slowed** by the receiver thread, but the receiver made progress only
when the main thread released the GIL, so total wall time equals the inline total. The benchmark's main thread never
sleeps, which a real 20 ms loop does. In a real loop that idle time would be available to a receiver thread, so
this result does *not* rule out a latency benefit from P2-1 on Linux; it must be re-measured with a paced loop
(sleep to a 20 ms period) before deciding.

### B.3 Free-threaded CPython (3.14t) — what could and could not be measured

- `3.14.9t` is installed (pyenv), but **pykit cannot run on it today**: `pyntcore==2027.0.0a8` ships no `cp314t` wheel
  (and no sdist), so `uv sync` fails. Other RobotPy packages likely have the same gap. This reinforces the GIL-only assumption.
- Stdlib-only thread-scaling probe on the Pi (pure-Python arithmetic, N threads each doing the same work):

| Build | 1 thread | 2 threads | 4 threads |
|---|---|---|---|
| 3.14.9 (GIL) | 73 ms | 146 ms | 292 ms (serialised, no scaling) |
| 3.14.9t (free-threaded) | 91 ms | 91 ms | 92 ms (full 4-core scaling) |

  Free-threading costs ~25 % single-thread speed here but would give true parallelism, so a receiver thread would
  genuinely help *if* the RobotPy stack and vendor libraries supported it. Revisit when `cp314t` wheels exist.

### B.4 Comparison with Windows 11 (Appendix C)

- The Pi is ~1.5–2.1× slower per key across every step; the ratios between steps are the same (build ≈ 2.8× one receiver),
  so conclusions about *where* time goes transfer.
- Pi is far more repeatable (low jitter) than the desktop, which is good for a deterministic loop.
- Windows showed the receiver thread hurting the main thread; Linux did not. Do not generalise either result to the robot controller without a paced-loop test.

### B.5 Paced-loop test (added 2026-12-06)

**Method:** `c0_gil_benchmark.py --paced` (defaults: 20 ms period, 6 ms simulated user code, 10 s per run = 500 cycles). Each
cycle: user work → build an N-key table → either (**inline**) `NT4Publisher.put_table` + background `WPILOGWriter.put_table` on the
loop thread, or (**threaded**) put the table on a bounded queue (50, drop-on-full) drained by a receiver thread running the same two
receivers; then sleep to an absolute deadline. *Busy* = time the loop thread spent working per cycle; *overrun* = work finished after
its deadline. Raw data: `docs/c0_pi_paced.json` and `docs/c0_win_paced.json` (local only, same exclusion as above).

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
  gap (GIL released in `sleep`), which is exactly what the saturated benchmark in B.2 could not show. Gain ≈ the receiver cost
  (~3 ms at 1000 keys), not more; build cost stays on the loop thread.
- At 100–500 keys the benefit is small or nil (≤ 1.5 ms, no overruns either way).
- At **2000 keys the system is over capacity** (6 ms user + 9 ms build + 7 ms receivers ≈ 22 ms of GIL-held Python per 20 ms):
  inline overruns every cycle and falls steadily behind (the wake-late figures in the JSON are accumulated lag); threaded keeps
  the loop thread near its period (mean busy 16.4 ms, 12 % overruns) but the receiver thread cannot keep up, so the queue is full
  and **36 % of tables are dropped** from NT and the log. Threading trades a missed loop deadline for lost log data; it
  does not create capacity.
- The threaded result needs P2-1's safety parts (bounded queue, drop-count alert such as `Logger/DataReceivers/QueuedCycles` and an
  overflow fault) to be acceptable.

**Windows 11 desktop (for reference; not a reliable measurement):** 3–13 % overruns appeared at *every* size, even 100 keys with
~10 ms busy time, with p99 busy ≈ 24–31 ms — OS scheduling stalls on a non-real-time desktop, not logging cost. Threaded mode
was worse than inline (more overruns, receiver backlog up to 42 tables, wake-late p99 up to 99 ms), consistent with Appendix C. Raw data
is saved but should not be used for sizing.

**Conclusion for P2-1:** worthwhile **for mid-size tables on Linux-class targets** (≈ 700–1500 keys at ~6 ms of user code),
where it recovers about the receiver cost (~15–25 % of the period) from the loop thread; useless below ~500 keys and harmful
(drops data) above capacity, where only less Python work (P1-13) or native receivers (P3-1) help. Re-measure on SystemCore
with `--paced` and the team's real user-code time (`--work-ms`) before committing.

### B.6 CPU governor: `ondemand` vs `performance` (Pi CM5, rerun 2026-12-06)

All four cores were set to `performance` (2.4 GHz, `cpuinfo_max_freq`) with `sudo`, both the micro tests and the paced test
were rerun with the same harness and settings as above, and the governor was **restored to `ondemand`** afterwards (the
setting does not persist across a reboot anyway). Raw data: `docs/c0_pi_gil_perf.json`, `docs/c0_pi_paced_perf.json` (local only).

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
### B.7 Findings and recommendations

1. **Table size is the lever.** At ~500 keys logging costs ~19 % of the loop; at ~2000 keys it is ~79 % and
   leaves little room for user code on this class of hardware. Teams should be told this budget explicitly (docs/README).
2. **P1-13 (cheaper `LogTable.put` / `LogValue` build) is now the top performance item**: build is 57 % of the total at 2000
   keys and cannot be moved off-thread. Target ≥ 2× fewer µs/key.
3. **P2-1 (receiver thread) is now justified, scoped, and measured (B.5):** it recovers the receiver cost in the idle part of the
   period for ~700–1500-key tables. Build it with drop-with-alert semantics, make it **opt-in** (default inline), and keep the paced-loop mode as its regression benchmark.
4. **P3-1 / C-2 (native receivers in `cpy6107`)**: the data supports it for large tables (≥ ~1500 keys): receivers
   are 40 % of the cost and are the only part that could be both off the GIL and off the main thread. Native `put`
   (C-1/C-3) would address the other 57 %. Decide after P1-13 is measured.
5. **Operational guidance now**: keep `WPILOGWriter(background=True)`; log big objects at reduced rate; target < 1000 keys/cycle on this hardware class.
6. **Harness follow-ups**: run on SystemCore (`--paced` and the micro tests), governor set to `performance`, a `put_many` comparison after P1-13, and
   a paced mode that sweeps `--work-ms` (user-code time is the main unknown).

---

## Appendix C — C-0 GIL benchmark on Windows 11 (historical, run 2026-12-04)

**Harness:** `benchmarks/c0_gil_benchmark.py` (`uv run python benchmarks/c0_gil_benchmark.py --cycles 200`).
**Host:** Windows dev PC, CPython 3.14.4 with the GIL, in-process NT instance with no clients, `WPILOGWriter` to a temp folder.
**Caveat:** a desktop CPU is several times faster than a roboRIO/SystemCore, so treat absolute numbers as a
lower bound; ratios and the shape of the result are what carry over. Re-run on the robot controller before final sizing.
**Workload:** N keys, mixed types (40 % double, 15 % int, 10 % bool, 10 % str, 25 % double arrays), 50 % of values changing per cycle.

### C.1 Per-cycle cost (mean ms, 200 cycles; p99 in parentheses for 2000 keys)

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

### C.2 GIL interaction (robot-loop stand-in of ~1.8 ms of pure-Python work per cycle)

| Keys | Work alone | Work + receiver inline | Work with receiver in a 2nd Python thread (main thread) | Same, total wall |
|---|---|---|---|---|
| 100 | 1.99 | 1.88 | 3.86 | 3.97 |
| 500 | 1.78 | 2.26 | 2.75 | 3.39 |
| 2000 | 1.72 | 3.42 | 2.88 | 4.67 |

With the receiver on a second thread the main thread gets *slower* than the work alone (+0.5–1.9 ms/cycle), and total
wall time is worse than doing the work inline. `NT4Publisher.put_table` and `WPILOGWriter.put_table` are dominated
by Python-side iteration, value conversion and dict/LogValue handling, which holds the GIL; only the final native
call (`DataLog` append / NT `set_*`) can release it, and that is a small fraction.

### C.3 Findings

1. **The `WPILOGWriter` background mode is already off-GIL for disk I/O** (`DataLogBackgroundWriter` is native), so
   its `put_table` cost is just serialization; there is no blocking I/O left to hide, and foreground vs background
   differ by < 15 %.
2. **The largest single cost is building the table, not receiving it** (about 2.5× one receiver). That work is
   caller-side and cannot be moved to a receiver thread. Reducing it means fewer or cheaper `put` calls (cached
   key prefixes, avoiding per-cycle `LogValue` re-wrapping, a batched or native `put_many`), not threading.
3. **A pure-Python receiver thread (P2-1) does not improve loop time under the GIL**: it adds contention and
   (C.2) was slower than inline. Its only justification is isolating *blocking* I/O (e.g. a stalled NT write or
   a USB-stick `DataLogWriter` in foreground mode) and AKit-style `QueuedCycles` / overflow alerts.
4. Real parallelism requires the work to leave Python: either the receiver (serialization + NT/WPILOG calls) in
   `cpy6107` (C-2), or the table build itself (a native `put` path, C-1/C-3). The per-key numbers above are the
   budget a native path would have to beat.

### C.4 Recommendations

| Action | Decision |
|---|---|
| **P2-1 (Python receiver thread)** | **Downgrade** to P2-late / optional. Build only the safety parts (bounded queue, drop-with-alert) if a blocking foreground writer is observed; do not expect throughput gain. |
| **New P1-13: reduce table-build cost** | Profile `LogTable.put` / `LogValue` construction; target ≥ 2× fewer µs/key (precomputed type dispatch, avoiding the per-put prefix concatenation, optional `put_many`). Pure Python, benefits every user, bench via this harness. ~2–4 d. |
| **P3-1 / C-2 (native receivers in cpy6107)** | Keep as the only parallelism route, but **gate on an on-robot re-run**: proceed if full-cycle logging (build + receivers) exceeds ~25 % of the loop budget for the team's real table size (typically 500–2000 keys). |
| **Operational guidance (now)** | Use `WPILOGWriter(background=True)` (default); keep `NT4Publisher` on for dashboards but trim large per-cycle tables; log expensive objects at a lower rate. |
| **Harness** | Re-run on SystemCore/roboRIO with `--json` and append results here; add a CI smoke run only if it stays stable (timing is noisy, p99 can be 2× mean). |---

## 7. References

- AdvantageKit local clone `D:\Source\repos\github\AdvantageKit` — `main` @ `4521b734`; tags `v26.0.2`, `v27.0.0-alpha-4…7`.
  Key files: `Logger.java`, `ReceiverThread.java`, `VendorLogCapture.java`, `RadioLogger.java`, `ConsoleSource.java`,
  `LogFileUtil.java`, `wpilog/WPILOGWriter.java`, `wpilog/WPILOGReader.java`, `akit/src/main/native/cc/*`.
- Docs inside AKit: `docs/docs/getting-started/replay-configuration.md`, `traditional-replay.md`, `replay-watch.md`.
- `D:\Source\repos\github\cpy6107` — `README.md`, `AGENTS.md`, `docs/PLAN.md`, `PLAN-2.md`, `TODO.md`,
  `LIB_6107_INTEGRATION.md`, `bindings/module.cpp`, `src/framework/timed_command_robot.cpp`.
- This repo: `docs/pykit-akit/2026-akit-v-pykit-deltas.md`, `2027-akit-v-pykit-deltas.md`, `akit-changes-to-date.md`,
  `docs/WPILOG-Background-Writer.md`, `docs/Telemetry.md`, `docs/lib_6107-api-work-todo.md` (superseded).
