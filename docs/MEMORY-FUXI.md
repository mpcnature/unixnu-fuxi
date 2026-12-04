# Memory window on fuxi

DarwinBoot hands XNU **one** contiguous window (`[payload.adt] owned_memory_size`). The macOS profile
additionally lists holes and firmware reservations (`owned_memory_excluded_ranges`,
`owned_memory_outside_ranges`, `owned_memory_outside_reserved`), but the window itself has to sit inside
a run of RAM with no gap in it.

This page works out what the measured fuxi rows allow, with a tool that repeats the arithmetic:
[`scripts/window-candidates.py`](../scripts/window-candidates.py).

## What is measured, and by whom

The fuxi iPadOS 17 port recorded two high DRAM rows after narrowing the firmware map for a 12 GB unit:

| Unit | Row | Size |
| --- | --- | --- |
| 8 GB | `0x880000000` + `0x39D00000` | 0.90 GiB |
| 12 GB | `0x8C0000000` + `0x140000000` | 5.00 GiB |

It also recorded that nothing from `0x8B9D00000` to `0x8C0000000` is listed as RAM, **not even the
28 MiB that is RAM on both units**, because that range borders holes that move with the DDR size. That
sentence is the reason the two rows cannot simply be merged: the firmware map's gaps are what DarwinBoot
has to respect.

## The arithmetic

```sh
scripts/window-candidates.py --demo
# interval 0: 0x880000000..0x8B9D00000 (0.90 GiB)  8 GB unit, high row
# interval 1: 0x8C0000000..0xA00000000 (5.00 GiB)  12 GB unit, high row
# window: 0x8C0000000 + 0x140000000 = 5.00 GiB
```

So, from the rows measured so far:

| Target | Needs | Fits in the measured rows? |
| --- | --- | --- |
| fuxi iPadOS window, as shipped by the 17 port | `0x130000000` = 4.75 GiB | **yes** (inside the 5.00 GiB row) |
| sheng's macOS window | `0x180000000` = 6.00 GiB | **no** — `--min-gib 6` reports no window |

That is the finding G2 needed: **copying sheng's `0x180000000` into a fuxi macOS override is guaranteed
to fail**, because the largest hole-free run in the measured high region is 5.00 GiB. The 6 GiB figure is
sheng's, for sheng's map.

## What this does not prove

The demo covers only the two high rows; the low RAM rows (`0x80000000` upward) are missing, and a window
could in principle be placed lower or span a run the high-row measurements do not cover. The tool's
output is therefore a lower bound, not a verdict on the phone. The verdict comes from the unit's own map:

```sh
adb shell su -c 'cat /proc/iomem'        # or the same from a root shell on Android
scripts/window-candidates.py iomem.txt --base 80000000 --expect-gib 12 --min-gib 4
```

`--expect-gib` compares the parsed RAM total with the installed RAM and warns beyond 20% — a map that
belongs to another variant, or one where the `reserved` lines were accidentally included, is caught
before its numbers are believed. The tool has no other knowledge of the hardware: it is a calculator
over the map it is given.

Also worth capturing once, because the firmware and the OS must agree:

- the stock DTS `/memory` and `/reserved-memory` nodes for the exact variant (8 GB and 12 GB units have
  different rows, and the 12 GB unit is the one the fuxi record used);
- `uefi-fuxi`'s `fuxiPkg` memory map (the same rows the firmware publishes), which is what DarwinBoot
  actually sees;
- the ADT DarwinBoot produced on the last successful boot (`/chosen/memory-map`), which is what XNU
  actually got.

## Decision table

| If the captured map shows | Then |
| --- | --- |
| a hole-free run ≥ 6.00 GiB above `0x80000000` | set the macOS `owned_memory_size` to that run and keep sheng's hole lists as the starting point |
| a maximum run between 4.75 and 6.00 GiB | write the run's size into the macOS override and treat "does macOS 27 boot in 5 GiB" as an experiment, not an assumption; record the answer |
| no run above 4.75 GiB | macOS on this phone model is storage/window-blocked at the memory layer; record it as a limit with the map attached and stop spending time on the desktop |

## Why the iPadOS side is not in question

The 17 port's 4.75 GiB window is inside the measured 5.00 GiB row and was used on hardware. The iPadOS
27 profile does not ask for more. Changing it is not required for the iOS-27-generation target and would
invalidate the only measured value this board has.

## Where the number goes

- `[payload.adt] owned_memory_size` — the iPadOS window, currently `0x130000000` (measured, keep).
- `[os_overrides."macos-27.3-26C5035r".payload.adt] owned_memory_size` — currently `REQUIRED`, and it
  stays `REQUIRED` until the map above exists. It is not sheng's 6 GiB, precisely because 6 GiB cannot
  fit inside the only measured hole-free row.
