# Prior work on this phone and this SoC

The target here is fixed and has been from the start: **the 27 generation**
(`ipados-27.0.1-24A446`, arm64e — see G1 for why that profile and not an iPhone one). None of the
records below targets 27, so the question this page answers is narrower: **which parts of their results
survive the move to 27, and which do not.**

| Layer | Carried over from the 17/26 records? |
| --- | --- |
| ABL container and text-offset quirks, payload placement | **yes** — the bootloader does not know which OS boots |
| UEFI firmware build, FD base/size, panel, hand-off page | **yes** — OS-independent |
| Memory map, DTS labels, SoC addresses | **yes**, with fuxi's own values |
| Kernel entry, `bsd_init`, early faults (AMP patch, panic region, AMFI) | **partly** — the causes repeat, the patches are for `xnu-10063` and must be ported to `xnu-12377` |
| Storage and root | **no** — 27 uses owner-signed source storage; 17 used native UFS + RAM block |
| arm64e | **only the 26 record speaks to it**, and only up to "DarwinBoot accepts the capability bits" |
| Drivers (touch/GPU/HID/USB/BT) | **no** — each needs its 27 ABI binding |

With that frame, the three published records:


| Record | Board | Target | What it actually shows |
| --- | --- | --- | --- |
| `OddlyLabs/unixnu-fuxi` @ `78f30b6` | fuxi | iPadOS 17.7.11 (arm64) | **device-verified boot chain**: ABL accepts the v0 image, DEBUG firmware on the panel, DarwinBoot band and hand-off, kernel to `bsd_init`, touch probe reads chip id `36 40` and stage-4 contacts |
| `kkkpc/UniXNU-fuxi` @ `4def745` | fuxi | iPadOS 17.7.11 | **host-verified only**: firmware builds on Linux (FD exactly `0x300000` at `FD_BASE 0xA7100000`), boot image built with a **v3** header and stock fuxi DTB, empty ramdisk; its own first `fastboot boot` is still pending |
| `matejkoo217/UniXNU-fuxi` @ `b76a167` | **sheng** (the repo name is misleading) | iPadOS 26.5.2 23F84 (arm64e) | DEBUG firmware + 219,283,456-byte boot image for a *minimal arm64e kernel*; **"DarwinBoot accepts arm64e capability bits"**, all 103,192 fixups walked; `fastboot` returned OKAY, but "kernel and userspace execution remain unobserved" |

## The disagreement: v0 or v3?

- `kkkpc` argues fuxi's ABL profile is **v3** (from the uefi config audit), warns against forcing v0
  "without bootloader evidence", and found that the *fork's* layered `bootimg` verifier parses only v0.
- `OddlyLabs` has the bootloader evidence: on hardware the ABL **accepted a v0 image** (`fastboot boot`
  answered OKAY twice) and rejected a v4 one (`Invalid Parameter`).

Both can be true: the ABL accepts v0, and the stock Xiaomi image uses v3. What matters for this repository
is which one has device evidence — **v0**, which is why `board.toml` keeps
`header_version = 0, text_offset = 0`.

One correction that follows: upstream UniXNU's `verify()` handles v0 **and** v3/v4 layouts; the fork's
older verifier is v0-only. Our [`patches/upstream/`](../patches/upstream/README.md) sits on upstream, so a
v3 experiment later is not blocked by the verifier.

## arm64e evidence, as of these records

- an arm64e kernel **built and linked**, and the loader **accepted its capability bits** (matejkoo217,
  sheng);
- macOS 27.3 **booted to the admin login** on sheng (sheng's own record, `arm64e-os`), i.e. an arm64e
  userland ran;
- sheng's stated limit: "only the boot core has a recorded PAC check; the other seven cores are
  unmeasured".

So the remaining arm64e work on fuxi is per-core measurement, not a feasibility question.

## SM8550 values other fuxi work can reuse

From sheng's record, these are SoC-level and apply to fuxi unchanged (still worth confirming against
fuxi's DTS):

| Item | Value |
| --- | --- |
| GIC distributor | `0x17100000` |
| GIC redistributors | `0x17180000`, stride `0x40000` |
| Generic timer | 19.2 MHz |
| UFS host / PHY | `0x01d84000` (`0x3000`) / `0x01d80000` (`0x2000`) |
| GCC base | `0x00100000` |
| Apps SMMU | `0x15000000`, UFS stream `0x60` |
| Hand-off DRAM | `0x80000000` + `0x80000000` (sheng's DTS; fuxi's own map differs, see [`MEMORY-FUXI.md`](MEMORY-FUXI.md)) |
| splash reservation | `0xb8000000` + `0x2b00000` |

## Two firmware details worth copying

- `UniXNURamDiskDxe` (shared) reads the Mu-Silicium entry-argument HOB and the FDT initrd range to publish
  the payload block device; the board's own memory DXE (sheng: `ShengBootMemoryDxe`, fuxi:
  `FuxiBootMemoryDxe`) owns the memory expansion. A menu entry needs a payload FAT containing
  `EFI/UniXNU/unixnu.toml`.
- `kkkpc` got the firmware to build on **Linux** with EDK2 `CLANGPDB`, which is what
  [`BOOT-CHAIN.md`](BOOT-CHAIN.md) assumes; no macOS is needed for the loader stage.

## What this changes in this repository

Nothing structural: `board.toml` keeps the device-verified v0 path, G3 keeps `planned` until fuxi's own
per-core numbers exist, and the SM8550 values above are candidates to check, not facts to paste. It does
shorten the reading list for anyone starting the driver work: the three records above, in that order.
