# Package sources for the source-storage path

`CONFIG_XNU_SOURCE_STORAGE=y` is what both 27 profiles use to authorize the mounted root. The recipe
that builds the archive, `UniXNU/scripts/build-sheng-source-storage.py`, resolves a fixed list of files
through `device_source(...)` — so the board must carry them. This page records what was imported, what
was verified, and what is still unproven.

## What is in `package/`

28 files, 474,202 bytes, copied byte-for-byte from `UniXNU/UniXNU-sheng` @ `c8f92b2` (`package/`) by
[`scripts/import-generic-sources.py`](../scripts/import-generic-sources.py). Hashes are pinned in that
script and listed in [`package/PROVENANCE.md`](../package/PROVENANCE.md).

| Group | Files |
| --- | --- |
| Source-storage runtime | `SourceStorage.cpp`, `SourceRootPolicies.cpp`, `SourceRootBinding.cpp` |
| Boot log and reset | `BootLog.c`, `BootReset.c`, `BootTime.h`, `BootResetCore.h`, `BootPower.h` |
| Boot progress and workers (27 only) | `BootProcessProbe.c`, `BootProcessWorker.c`, `BootUiTraceProbe.c`, `BootWatchdogPolicy.c`, `BootDiagExport.c` and their headers |
| Boot latency | `BootLatencyTrace.c` and four headers |
| Firmware in `__DATA,__firmware` (27 only) | `WifiFirmware.c/.h`, `BluetoothFirmware.c/.h` |
| Diagnostic ABI headers the above include | `ShengAudioAbi.h`, `Wn8030.h`, `TouchTrace.h` |

The two includes that leave this set, `verified_root.h` and `VerifiedBlockPolicy.h`, come from the
VerifiedRoot kit that the recipe adds with `-I kits/VerifiedRoot/include`. They are not board files.

## What was verified, and how

```sh
scripts/import-generic-sources.py --source ../UniXNU-sheng --check
# 28 files, 474202 bytes, all SHA-256 match pin c8f92b20; includes closed (13 sources, 15 headers, kit includes excluded)
```

That is three real checks, not a claim:

1. **Identity**: every file's SHA-256 equals the value pinned in the script, so an import is
   reproducible and a rebase shows exactly which files moved.
2. **Include closure**: every quoted include of the 13 sources resolves inside the 28-file set or to the
   kit. This is what makes the set complete on its own.
3. **Self-check from the repository**: `--source .` on this repository re-verifies the copies on disk,
   so a hand edit is caught.

## Portability audit: how much of sheng leaked into them

The concern with copying another board's package is hidden coupling. Measured, per file, as `extern`
declarations of board-named symbols (`sheng_*`, `native_*`, `wn8030_*`):

| File | weak imports | strong imports |
| --- | --- | --- |
| `BootLog.c` | 304 | 0 |
| `BootDiagExport.c` | 25 | 0 |
| `BootLatencyTrace.c` | 5 | 0 |
| `BootUiTraceProbe.c` | 1 | 0 |
| `BootProcessProbe.c`, `BootProcessWorker.c`, `BootWatchdogPolicy.c`, `BootReset.c` | 0 | 0 |
| `SourceStorage.cpp` | 8 | 6 |
| `SourceRootPolicies.cpp` | 0 | 1 |
| `SourceRootBinding.cpp` | 0 | 3 |
| `WifiFirmware.c`, `BluetoothFirmware.c` | 0 | 1 each |

Two conclusions:

- **The four boot/log sources are cleanly portable.** Every board-specific symbol they touch is
  `__attribute__((weak_import))` and null-tested (`if (&sheng_sleep_stats && sheng_sleep_stats[0])`), so
  on a board that lacks them they report nothing instead of failing to link.
- **The strong imports are the archive's own internal API**, not sheng hardware:
  `native_ufs_source_create`, `native_source_root_policies_load`, `native_ufs_root_step`,
  `native_ufs_root_failure`, `native_source_storage_parent`, `native_source_storage_start`,
  `native_verified_block_*`. Those resolve inside the same archive or in `ShengUfs`'s `NativeUfs.cpp`.

## The one symbol with no provider

`WifiFirmware.c` and `BluetoothFirmware.c` both take a **strong** dependency on
`volatile int native_gpu_addon_stage` (and gate their reads on `stage < 1`). That symbol is not defined
in the UniXNU tree, in the sheng tree, or in this package — all seven occurrences are references. It
belongs to the GPU-addon staging path that `gpu-addon=1` builds.

Consequence for fuxi: the first link that includes these two files will fail on that symbol unless the
board carries the stager or defines the variable. This is recorded as the expected first error in
[`GAPS.md`](GAPS.md) G6, and it is cheap to resolve either way — but it must be resolved deliberately,
not by deleting the firmware sources (the Bluetooth and Wi-Fi firmware placement is what those files
exist for).

## What is not verified

- **Nothing was compiled.** No Xcode, no kernel tree on this host. The `report.json` the recipe writes
  (`runtime_qualified: false`) is the place to record the first real build.
- **The 27 kernel's compile records and headers are untested against these sources.** The recipe reuses
  `IOPlatformExpert.cpo.json` and `startup.o.json` from the built tree; a mismatch shows up as compile
  errors, not as a policy failure.
- **Policy inputs are per profile, not per board** — see [`STORAGE-FUXI.md`](STORAGE-FUXI.md). Importing
  these sources does not change that.

## Rebasing

When sheng moves, re-run the importer against the new checkout; it fails on every hash that changed, and
each failure is a file whose diff has to be read before the pin is updated:

```sh
scripts/import-generic-sources.py --source ../UniXNU-sheng --check   # lists mismatches
# read the diffs, then update PIN and MANIFEST in the script, then
scripts/import-generic-sources.py --source ../UniXNU-sheng --dest package
```

Keep the copies unmodified. A fuxi-specific change belongs in a separate file that overrides the symbol,
not in an edited copy of sheng's.

`.github/workflows/sources.yml` runs both checks on every change under `package/`: it fetches the pinned
origin by SHA and re-verifies the copies in this repository, so a silent edit fails CI rather than the
first build.
