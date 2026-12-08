# Status: what is proven, where

Three records, three different claims. This repository's own claim is narrow: the boot chain was built
in CI and ran on the phone to the UniXNU menu, and the 12 GB unit's memory map was captured from the
phone, so `firmware` and `memory` are `device-verified`; the other 15 areas are still `planned`. No
kernel payload has run.

Reading the levels as the record format defines them:

| Level | Means |
| --- | --- |
| `planned` | inputs and next action are written down; no implementation |
| `implemented` | source exists and its scope is recorded; nobody ran it |
| `host-verified` | a host command with a full revision, a result and a log |
| `device-verified` | a device command, a result and a log naming device, firmware and image |

`implemented` is the level that is easiest to misread as "works". It does not mean that.

## Area by area

| Area | This repository (fuxi, 27) | `OddlyLabs/unixnu-fuxi` @ `78f30b6` (fuxi, iPadOS 17) | `UniXNU-sheng` @ `c8f92b2` (sheng, iPadOS 27 / macOS 27) |
| --- | --- | --- | --- |
| Configuration | planned | implemented | implemented |
| Firmware and boot | **device-verified** (menu on the panel, 2026-12-07; CI run 47344215703 produced the firmware + kernel-less image) | **host-verified** (6 evidence entries) | implemented |
| CPU and interrupts | planned | implemented | implemented |
| Memory and DMA | **device-verified** (12 GB hardware map: 9.00 GiB span / 8.663 GiB usable; uefi-fuxi `ADD_BELOW` caps the firmware view at 5 GiB) | implemented | implemented |
| Storage and root | planned | implemented | implemented |
| Display | planned | planned | implemented |
| Input | planned | implemented (19 entries) | implemented |
| Keyboard | n/a (no cover) | n/a | **device-verified** |
| GPU | planned | planned | implemented |
| Network | planned | planned | implemented |
| Bluetooth | planned | n/a | **device-verified** |
| USB | planned | n/a | **device-verified** |
| Cellular | planned | n/a | n/a (tablet) |
| Audio | planned | planned | implemented |
| Power | planned | implemented | implemented |
| Packaging | planned | **device-verified** | implemented |
| Diagnostics | planned | implemented | implemented |
| arm64e OS | planned | n/a (arm64) | **planned** |
| Video | n/a | n/a | implemented |

## What that table actually says

- **The device-verified fuxi facts are the boot chain (this repository's 2026-12-07 menu run and the
  17-generation port), the 12 GB unit's memory map, input and packaging on the arm64 generation.**
  That is where the ABL quirks, the memory rows, the touch chip id and the SMP/IPI argument set come
  from. They are real and they are for this phone model.
- **The only device-verified sheng facts are keyboard, Bluetooth and USB.** Storage, display, GPU,
  network, audio and power are `implemented` on the macOS board, not device-verified.
- **arm64e is not closed anywhere.** sheng's own `arm64e-os` area is `planned`, and `docs/porting/arm64e`
  lists sheng as "in development". A fuxi arm64e port would not be following a finished recipe; it would
  be the second board on an unfinished one.
- **Cellular has no working reference on either board.** `QcomBaseband`'s only worked example is SC7180
  on iPadOS 17 (see [`BASEBAND-FUXI.md`](BASEBAND-FUXI.md)).
- **Nothing above transfers across boards.** A device-verified result on sheng proves the SoC class, the
  component and the approach; it does not prove a fuxi register offset, window or partition.

## What this repository would need to change its own column

One line per area, in the order of [`GAPS.md`](GAPS.md): arm64e checks on the device (G3), the
DarwinBoot hand-off window on the measured memory map (G2), the reconciled tree (G11), the runtime
archive sources (G6), then a host build with a log (moves an area to `host-verified`), then
`fastboot boot` with a captured result (moves it to `device-verified`).

The host build runs on GitHub's macOS runners ([`CI.md`](CI.md)) instead of a local Mac. Run
47344215703's `boot-chain` job produced the firmware and the kernel-less image, and the 2026-12-07
device run reached the UniXNU menu. That moves `firmware` to `device-verified`; a green `build` job for
the 27 kernel would still say only that the image was produced — the `device` column still needs the
phone.
