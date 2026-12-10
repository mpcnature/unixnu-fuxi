# Memory window on fuxi

DarwinBoot hands XNU **one** contiguous window (`[payload.adt] owned_memory_size`). The macOS profile
additionally lists holes and firmware reservations (`owned_memory_excluded_ranges`,
`owned_memory_outside_ranges`, `owned_memory_outside_reserved`), but the window itself has to sit inside
a run of RAM with no gap in it.

This page records the measured map and the window arithmetic, with a tool that repeats the arithmetic:
[`scripts/window-candidates.py`](../scripts/window-candidates.py).

## The 2026-12-08 measurement (this 12 GB unit)

Measured on the phone itself (fuxi / 2211133G, Android 16 OS3.0.310.0.WMCCNXM, kernel
5.15.194-android13) with root; read-only:

```sh
su -c 'cat /proc/iomem'
su -c 'od -An -tx1 /proc/device-tree/memory/reg'
scripts/window-candidates.py evidence/2026-12-08-fuxi-memory-iomem.txt \
  --base 80000000 --expect-gib 12 --min-gib 4
```

The stock `/memory` node has nine `(start, size)` pairs. The two high pairs are:

| Row | Start | Size | Ends |
| --- | --- | --- | --- |
| 7 | `0x8C0000000` | `0xC0000000` (3 GiB) | `0x980000000` |
| 8 | `0x980000000` | `0x180000000` (6 GiB) | `0xB00000000` |

They are contiguous, and `/proc/iomem` reports the whole thing as one System RAM line
`8c0000000-affffefff`. The tool reports 9.00 GiB, but that is an upper bound: the line has reserved
children at its top, starting at `0xAEA700000`. The largest **usable** hole-free run is therefore:

```
0x8C0000000 .. 0xAEA700000 = 8.663 GiB
```

A 6 GiB window ends at `0xA40000000`; the iPadOS 4.75 GiB window ends at `0x9F0000000`. The DTS
reserved-memory nodes do not overlap the high run, but the iomem reserved children do; `dts/fuxi.dts`
adds a conservative `high_reserved` node for the 0.337 GiB tail. Full evidence:
[`evidence/2026-12-08-fuxi-memory.md`](../evidence/2026-12-08-fuxi-memory.md) and the raw map
[`evidence/2026-12-08-fuxi-memory-iomem.txt`](../evidence/2026-12-08-fuxi-memory-iomem.txt).

## What the 17 port recorded, and why it said 5 GiB

The fuxi iPadOS 17 port recorded these high rows after narrowing the **firmware** map:

| Unit | Row | Size |
| --- | --- | --- |
| 8 GB | `0x880000000` + `0x39D00000` | 0.90 GiB |
| 12 GB | `0x8C0000000` + `0x140000000` | 5.00 GiB |

It also recorded that `0x8B9D00000..0x8C0000000` is not listed as RAM even though 28 MiB of it is RAM
on both units, because that range borders holes that move with the DDR size.

The 5 GiB row is **explained by the firmware**, not by a missing hole in the hardware map. The stock
Android tree and `/proc/iomem` show 3 GiB + 6 GiB contiguous, but `uefi-fuxi`'s
`FuxiBootMemoryDxe.c` adds unclaimed DRAM only below `ADD_BELOW SIZE_4GB` (with
`ADD_LIMIT SIZE_1GB`), so it does not add the 9 GiB high row. The firmware sees only what the previous
stage installed, which the 17 port recorded as 5 GiB. The firmware map remains the authority for the
DarwinBoot window.

## Arithmetic and decision

The Android map has an 8.663 GiB usable hole-free **hardware** run, but the current firmware's 4 GiB
`ADD_BELOW` cap means a 6 GiB macOS window is **not available without a firmware change** (raise
`ADD_BELOW`/install the high row) or a previous-stage map that already exposes it.

| If the DarwinBoot hand-off page reports | Then |
| --- | --- |
| a run ≥ 6.00 GiB | set the macOS `owned_memory_size` to 6 GiB (`0x180000000`) or the run's size, and keep sheng's hole lists as the starting point |
| a run between 4.75 and 6.00 GiB | write that size into the macOS override and treat "does macOS 27 boot in <6 GiB" as an experiment, not an assumption |
| no run above 4.75 GiB | macOS is memory-blocked at the firmware layer; record the map and stop spending time on the desktop |

## What is still missing

- the `uefi-fuxi` `fuxiPkg` memory map and the **DarwinBoot hand-off page** (kernel pa, window, video
  base, EL1, PARange), which is what the firmware actually publishes; the current
  `FuxiBootMemoryDxe` `ADD_BELOW SIZE_4GB` cap is the known reason the full high row is not exposed, so
  a firmware change (or a previous stage that installs it) is part of this item;
- the ADT `/chosen/memory-map` from that boot;
- the 8 GB unit's map (this measurement is the 12 GB unit);
- the remaining low `/reserved-memory` carveouts in `dts/fuxi.dts`; the high run has none.

## Where the number goes

- `dts/fuxi.dts` `/memory` — the ADT hand-off input, and it must be **one contiguous range**: the
  generator rejects anything else with `ADT handoff requires one contiguous DRAM range` (CI run
  48584491782). It carries the 17 port's device-verified 2 GiB at `0x80000000`, not the full 12 GB
  measurement; the full map above stays measurement data.
- `[payload.adt] owned_memory_size` — the iPadOS window, currently `0x130000000` (4.75 GiB, measured on
  the 17 port and inside either reading); keep it. The 17 port booted to bsd_init with this pair
  (2 GiB DTS node + 4.75 GiB owned size).
- `[os_overrides."macos-27.3-26C5035r".payload.adt] owned_memory_size` — still `REQUIRED` until the
  DarwinBoot hand-off page reports the firmware window. The Android map makes 6 GiB plausible, but the
  firmware map is what XNU receives.
