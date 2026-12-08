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

The tool's raw output is:

```
window: 0x8C0000000 + 0x23FE00000 = 9.00 GiB
```

That is an upper bound: the same System RAM line has reserved children at its top. The first is
`aea700000-af87fffff`, followed by small `af88...`/`af89...` ranges and `af89bc000-affffefff`, so the
largest **usable** hole-free run is `0x8C0000000 .. 0xAEA700000 = 8.663 GiB`. A 6 GiB window ends at
`0xA40000000`; the iPadOS 4.75 GiB window ends at `0x9F0000000`.

## Reserved-memory check

Every `/proc/device-tree/reserved-memory` node with a `reg` was read. The device-tree carveouts are
all below `0x100000000` (`0x80000000`–`0xf7c00000`) or in the `0x9b...`/`0xd...` low windows, so no
DTS node overlaps `0x8C0000000 .. 0xB00000000`. The iomem **reserved children** do: the 0.337 GiB tail
from `0xAEA700000` to `0xAFFFFF000`. `dts/fuxi.dts` adds a conservative `high_reserved` node for it.

## Firmware check (uefi-fuxi @ c5793bc)

`FuxiBootMemoryDxe.c` adds unclaimed DRAM to the GCD only below `ADD_BELOW SIZE_4GB`
(`ADD_LIMIT SIZE_1GB`, `MIN_PIECE_SIZE SIZE_16MB`; all marked UNVERIFIED(fuxi)/sheng values). The
9 GiB high row is above 4 GiB, so this path does not add it. The high row the firmware sees is what
the previous stage already installed — the 17 port recorded 5 GiB. A 6 GiB macOS window therefore
needs a firmware change (raise `ADD_BELOW`/add the high row) or a different previous-stage map; the
Android hardware map alone does not give XNU the high row.

## What this changes

The iPadOS 17 record's 5 GiB row is **explained** by the firmware cap, not contradicted for
firmware-usable memory: the hardware map is 3 GiB + 6 GiB contiguous (9.00 GiB System RAM, 8.663 GiB
usable in hardware), but the current firmware only exposes what the previous stage installed. The
DarwinBoot hand-off page remains the authority.

This does **not** prove a 6 GiB DarwinBoot window: Android's `/proc/iomem` is not the UEFI firmware
memory map, and the firmware's `ADD_BELOW` cap is exactly why the full high row is out of reach. The
next measurement is the DarwinBoot hand-off page from the boot-chain image (kernel pa, window, video
base, EL1, PARange). Until that page reports a window, `[payload.adt] owned_memory_size` for macOS
stays `REQUIRED`; the iPadOS 4.75 GiB window fits inside either reading.
