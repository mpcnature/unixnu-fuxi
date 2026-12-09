# Handoff: what to do with a Mac and this phone

For the current iOS 27 fork + fileset-prelink build — the one that solves the
`arm64_platform_sleep_hook` link and the prelink `--allow-missing` gate — start with
[`LOCAL-MAC-HANDOFF.md`](LOCAL-MAC-HANDOFF.md). This page is the broader path from the older state.

This workspace has no build and no device run behind it. Everything below is unexecuted. The order is
chosen so that the cheapest decisions come first and the expensive work is not started on a false premise.

Each step has one acceptance criterion. If a step fails its criterion, stop — the next step assumes it.

## Step 0 — reconcile the trees (host, ~1 h)

Apply the two patches to upstream, pin the result, and run the regression.

```sh
cd ../UniXNU
git am /path/to/patches/upstream/0001-bootimg-text-offset-and-payload-in-image.patch
git am /path/to/patches/upstream/0002-catalog-fuxi-fts-touch.patch
```

**Acceptance:** `./unixnu status --json --os 27` and `--os macos-27` both resolve from this one checkout,
**and** the 17-generation fuxi image still builds (that build is the regression test for 0001).
**Expected snag:** the 27 profiles need `soc:patches/xnu-12377/series` from `UniXNU-sm8550-common`; if
`feeds.toml`'s pin resolves to a tree without it, the patch order is the first error.

## Step 1 — decide whether arm64e is possible on this board (device, ~30 min)

Run the four checks in `docs/porting/arm64e`: `ID_AA64ISAR1_EL1`/`ID_AA64ISAR2_EL1`, the five key-register
writes at EL1, PACIA/AUTIA on every core, and `HCR_EL2.APK/API`.

**Acceptance:** the values are in `porting.toml`'s `arm64e-os` area.
**Expected snag:** nothing else in this repository matters if this fails; do not spend the next step's
time first.

## Step 2 — capture the memory map (device, ~15 min)

```sh
adb shell su -c 'cat /proc/iomem'
scripts/window-candidates.py iomem.txt --base 80000000 --expect-gib 12 --min-gib 4
```

**Acceptance:** `dts/fuxi.dts` has the unit's real `/memory` (done for the 12 GB unit: an 8.663 GiB
hardware usable run; the current uefi-fuxi `ADD_BELOW SIZE_4GB` exposes only 5 GiB to the firmware),
and the macOS `owned_memory_size` is the window the **firmware hand-off page** reports, not just the
Android map ([`MEMORY-FUXI.md`](MEMORY-FUXI.md)).
**Expected snag:** an 8 GB unit gives a much smaller high row; record which unit the map came from.

## Step 3 — make the package sources compile (host, ~2 h)

```sh
scripts/import-generic-sources.py --source ../UniXNU-sheng --check
```

then compile the archive through the recipe and resolve the two known holes: the `macos-target.h`
include for macOS, and `native_gpu_addon_stage` ([`PACKAGE-SOURCES.md`](PACKAGE-SOURCES.md)).

**Acceptance:** `build-sheng-source-storage.py --check-inputs` passes with the 27 records, then the real
archive links.
**Expected snag:** if the 27 kernel's compile records moved, the recipe's `record_for()` raises "Expected
one … compile record" — that is a version mismatch, not a source bug.

## Step 4 — decide the owner anchor (host, ~1 h)

Reuse the profile's policy directories, or regenerate with `make-root-policies.py` and a fuxi key.

**Acceptance:** the decision and its reason are in [`STORAGE-FUXI.md`](STORAGE-FUXI.md) S3, and the chosen
policy directory's digests match the profile.

## Step 5 — first 27 image and the 60-minute checklist (device)

Follow [`BRINGUP-CHECKLIST.md`](BRINGUP-CHECKLIST.md): stages F, L, K, R, U, stopping at the first failure
and recording it as one `device` evidence entry.

**Acceptance:** each passed stage is an entry that `scripts/check-evidence.py --device .` accepts, and the
area status in `porting.toml` moves with it.
**Expected snags, in order of likelihood:** the AMP patch not applying to `xnu-12377` (G3); the AMFI route
(PMGR bridge vs `vmm-present`); the display step's board driver not existing yet (G7/D4).

## Step 6 — after userland: subsystems, then baseband

GPU/Wi-Fi/Bluetooth/USB follow [`GPU-DISPLAY-FUXI.md`](GPU-DISPLAY-FUXI.md) (D1-D6); DSP/audio/power last
of the drivers; baseband after that, because CommCenter is a userland daemon — but its checkpoints 1-4
(modem boot, QRTR, QMI, IPA INIT) can be developed earlier and need no launchd
([`BASEBAND-FUXI.md`](BASEBAND-FUXI.md) T1-T8).

## What to send back

For every run: image SHA-256, the revisions from `package.manifest.json`, the boot arguments, the last
completed stage, and the log or photograph. That is exactly the evidence shape the record needs, and the
only thing that can move an area off `planned`.

## What not to do

- Do not flash `boot`, `vbmeta` or any bootloader partition to "see if it helps". The image's whole design
  is `fastboot boot`; a power cycle is the undo.
- Do not copy sheng's numbers (`0x180000000`, `chip_id 6050`, `data_gib 210`) into fuxi's files. Three of
  them are already known to be wrong for this board (window, and the two that depend on its partition
  layout).
- Do not mark an area `host-verified` from a command that failed. A failing build is a `planned` area with
  a better `next_action`.
