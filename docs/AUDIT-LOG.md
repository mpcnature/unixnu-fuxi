# Audit log: what this workspace claimed, what measurement changed

Eight rounds produced this repository. Several of the earlier claims were wrong, and the corrections are
the most useful part of it. This page keeps them with the evidence that overturned them, so nobody
inherits a corrected sentence without knowing why it changed.

| Round | Claim that was made | What measurement showed | Where it was fixed |
| --- | --- | --- | --- |
| 1 | G6 is "the largest single item": fuxi needs signed root policies, made with `make-root-policies.py` | The signed policies are per **OS profile**, not per board: the seven shipped `verification.json` files match both profiles' `[root]` digests and UUIDs exactly. The real gap is the runtime archive's board sources and an owner-anchor decision | [`STORAGE-FUXI.md`](STORAGE-FUXI.md), GAPS G6, both defconfig comments |
| 1 | "Five board GPU recipes are sheng's" | Of the twelve 27 script commands, **six are shared** (UniXNU) and six are board. `fetch-adreno-inputs.py` and `build-adreno740-accelerator.py` are shared, not board | [`GPU-DISPLAY-FUXI.md`](GPU-DISPLAY-FUXI.md), GAPS G4/G7 |
| 1 | The 27 display step needs "the display wrapper script" | `build-gop-legacy-display-27.py` is 61 KB and compiles 16 board sources (USB, Ethernet, sleep, HID, keyboard cover, video, ADSP, Bluetooth, `Wn8030.c`) — it is the board build driver, not a display script | same page, GAPS G7 |
| 3 | G6's first task is "write the policy tooling" | The recipe resolves 28 board sources through `device_source(...)`; those were imported byte-for-byte with SHA-256 pins and a closed include set, which is the actual first task | [`PACKAGE-SOURCES.md`](PACKAGE-SOURCES.md), `package/` |
| 3 | The imported sources are portable as-is | The four boot/log sources reference board symbols only through `weak_import` + null tests (304/25/5/1, zero strong), but `WifiFirmware.c`/`BluetoothFirmware.c` take a **strong** dependency on `native_gpu_addon_stage`, which nothing in the three trees defines | GAPS G6, `porting.toml` storage findings |
| 2 | (implicit) one checkout can serve both profiles | The fuxi fork has the 27 iPadOS profile, `FuxiFtsTouch` and the boot-image options but **no macOS profile**; upstream has the macOS profile and the baseband/USB/BT components but neither of the fuxi pieces | [`TREES.md`](TREES.md), GAPS G11 |
| 5 | sheng's macOS window (`0x180000000`, 6 GiB) is the value to adapt | The largest hole-free run in fuxi's measured rows is **5.00 GiB**; 6 GiB has nowhere to sit. The 4.75 GiB iPadOS window does fit | [`MEMORY-FUXI.md`](MEMORY-FUXI.md), GAPS G2, `board.toml` |
| 6 | A record entry is trustworthy because someone wrote it | Nothing checked the evidence schema. Now `scripts/check-evidence.py` rejects a host/device entry without a command or a 40-character revision, or with an unresolvable reference, and self-tests that rejection | `scripts/check-evidence.py`, `evidence.yml` |
| 7 | The fork's two boot-image behaviours could be cherry-picked | Upstream refactored to `boot_template.py` + `kernel_compression` after the fork was cut, so they had to be re-implemented; the first diff was 27 KB of whole-file churn from CRLF before normalising to 5 hunks | [`patches/upstream/`](../patches/upstream/README.md) |
| 8 | The 12 GB unit's high row is 5.00 GiB because that is what the hardware has | The stock `/proc/iomem` and `/proc/device-tree/memory` show `0x8C0000000+0xC0000000` and `0x980000000+0x180000000`, contiguous to `0xB00000000`: a 9.00 GiB System RAM span, **8.663 GiB usable in hardware** after the reserved tail. But `uefi-fuxi`'s `FuxiBootMemoryDxe` adds unclaimed DRAM only below `ADD_BELOW SIZE_4GB`, so the firmware-visible high row remains the 17 port's 5.00 GiB. The 5 GiB ceiling is firmware-imposed, not hardware; a 6 GiB macOS window needs a firmware change | [`MEMORY-FUXI.md`](MEMORY-FUXI.md), GAPS G2, `porting.toml` memory, [`../evidence/2026-12-08-fuxi-memory.md`](../evidence/2026-12-08-fuxi-memory.md) |

## What never changed

- The guard and the measurement rules held: `board.toml` keeps `example = true`, nothing is flashed,
  and unknown values stay `REQUIRED`. What moved is in the evidence record: `firmware` is
  `device-verified` after the 2026-12-07 menu run, and `configuration` now records the iPhone 17
  `ios-27.0.1-24A446` profile draft, and `memory` is `device-verified` from the 2026-12-08 map. The
  other 15 areas remain `planned`.
- `board.toml` keeps `example = true`, so the build driver refuses to produce an image.
- Nothing in this repository flashes anything; the only device step is `fastboot boot`.
- No fuxi register value, partition geometry or GPU OPP number is invented. Where a number is unknown the
  file says `REQUIRED` and the page says how to measure it.

## Why the log exists

A porting record that only lists conclusions is unfalsifiable. The corrections above each changed where
work went: G6's ownership and G4's shared/board split stopped forks of shared scripts, the 5 GiB ceiling
stopped a 6 GiB window that the firmware map did not support, and round 8 showed the ceiling is
firmware-imposed (8.663 GiB hardware, 5 GiB firmware) rather than a hardware limit. That is the return
on measuring before writing — including measuring the firmware.
