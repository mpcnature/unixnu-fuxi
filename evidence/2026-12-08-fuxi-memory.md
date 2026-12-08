# 2026-12-08 — the 12 GB fuxi unit's memory map

Measured on the phone itself, running Android 16 with KernelSU root. Read-only: `cat` and `od` only;
nothing was written to the device.

## Device and firmware

| | |
| --- | --- |
| Device | `fuxi` / `2211133G` (Xiaomi 13), platform `kalama` |
| Android | 16, build `OS3.0.310.0.WMCCNXM`, fingerprint `Xiaomi/fuxi/fuxi:16/BP2A.250605.031.A3/OS3.0.310.0.WMCCNXM:user/release-keys` |
| Kernel | `5.15.194-android13-8-00019-gf4321180a397-ab15212794` |
| RAM | `MemTotal: 11458996 kB` (12 GB unit) |

## Commands

```sh
su -c 'cat /proc/iomem'                       # evidence/2026-12-08-fuxi-memory-iomem.txt
su -c 'od -An -tx1 /proc/device-tree/memory/reg'
su -c 'ls /proc/device-tree/reserved-memory'
```

## Stock device-tree `/memory` (address-cells 2, size-cells 2)

| # | start | size | note |
| --- | --- | --- | --- |
| 1 | `0x0000000080000000` | `0x0000000000e00000` | 14 MiB |
| 2 | `0x00000000811d0000` | `0x0000000056e30000` | ~1.36 GiB |
| 3 | `0x00000000d8140000` | `0x0000000000020000` | 128 KiB |
| 4 | `0x00000000d8800000` | `0x0000000000000000` | zero-size entry |
| 5 | `0x00000000e7cb0000` | `0x0000000018350000` | ~388 MiB |
| 6 | `0x0000000880000000` | `0x0000000039d00000` | 0.90 GiB (8 GB unit's high row) |
| 7 | `0x00000008c0000000` | `0x00000000c0000000` | 3 GiB |
| 8 | `0x0000000980000000` | `0x0000000180000000` | 6 GiB, contiguous with #7 |
| 9 | `0x00000008b9f00000` | `0x0000000001e00000` | 30 MiB |

Rows 7 and 8 are contiguous: `0x8C0000000 .. 0xB00000000` = **9 GiB**. `/proc/iomem` reports the same
run as one System RAM line, `8c0000000-affffefff`.

## Window tool

```sh
scripts/window-candidates.py evidence/2026-12-08-fuxi-memory-iomem.txt \
  --base 80000000 --expect-gib 12 --min-gib 4
```

Largest hole-free run:

```
window: 0x8C0000000 + 0x23FE00000 = 9.00 GiB
```

## Reserved-memory check

Every `/proc/device-tree/reserved-memory` node with a `reg` was read. The carveouts in the high
region are absent: the listed regions are below `0x100000000` (`0x80000000`–`0xf7c00000`) or in the
`0x9b...`/`0xd...` low windows. No node overlaps `0x8C0000000 .. 0xB00000000`.

## What this changes

The iPadOS 17 record and this repository said the 12 GB unit's high row was
`0x8C0000000 + 0x140000000` (5 GiB) and that a 6 GiB macOS window had nowhere to sit. The stock
Android device tree and `/proc/iomem` on this unit show **3 GiB + 6 GiB contiguous**, and the window
tool reports 9 GiB hole-free. The 5 GiB figure is contradicted by this measurement and needs the
firmware map to explain it.

This does **not** yet prove a 6 GiB DarwinBoot window: Android's `/proc/iomem` is not the UEFI
firmware memory map, and the firmware may reserve part of the high run that Android does not show.
The next measurement is the DarwinBoot hand-off page from the boot-chain image (kernel pa, window,
video base, EL1, PARange). Until that page reports a window, `[payload.adt] owned_memory_size` for
macOS stays `REQUIRED`; the iPadOS 4.75 GiB window fits inside either reading.
