# Runbook

The operational form of this page is [`BRINGUP-CHECKLIST.md`](BRINGUP-CHECKLIST.md): eight checkpoints,
each with a pass condition, a capture step and a failure action, meant to be run in order in about an
hour.

Two rules govern everything here:

1. **Nothing is flashed.** The only way an image reaches this phone is `fastboot boot`, which loads it
   into RAM. A power cycle returns the phone to Android. This is also the project's own rule for a
   device under bring-up (`AGENTS.md`: "Never flash the device. A test image is started with
   `fastboot boot` only").
2. **No image in this repository is ready to boot.** `board.example = true` stops the build driver, and
   the archive lists are incomplete by design (`docs/GAPS.md`). Treat the commands below as the shape
   of the work, not as a recipe that succeeds today.

## Host

The build needs a macOS host. This is not a preference: the kernel build uses Xcode's `ld64`, the macOS
SDK and `xcrun`, and the macOS profile's shims and recipes compile with `xcrun --sdk macosx`. A Windows
or Linux host can do the firmware-only part (LLVM 22 / LLD, EDK2 via `clang_bin`), and nothing else.

| Input | Version used by the reference SM8550 board |
| --- | --- |
| macOS | 26.x |
| Xcode | 26.6 |
| Python | 3.14 |
| LLVM/LLD for the UEFI firmware | 22 (`.cache/edk2-llvm22`) |
| Disk | ~60 GB free for one profile's tree, kernel objects and IPSW extraction; the macOS Data seed needs the root windows on top |

Checkouts, side by side:

```
UniXNU/                 the fork that has FuxiFtsTouch and the fuxi bootimg options
UniXNU-fuxi/            this repository
uefi-fuxi/              OddlyLabs/uefi-fuxi, branch fuxi
```

UniXNU's own `local.toml` (ignored by Git) carries the paths the packaging script cannot infer:

```toml
[build]
device = "../UniXNU-fuxi"
uefi = "../uefi-fuxi"
unique_chip_id = "<this phone's platform seed>"
```

The platform seed is per unit and is not in any repository. It is the same class of secret the
reference board keeps as `UNIXNU_UNIQUE_CHIP_ID`.

## Build, iPadOS 27 profile

```sh
./unixnu defconfig fuxi_ipados27_defconfig -D ../UniXNU-fuxi --os 27
./unixnu fetch --os 27
./unixnu status --json --os 27          # expect unresolved: FuxiFtsTouch, the 27 board scripts
./unixnu build kernel --os 27           # stops at the first missing archive today
```

The failures you should expect, in order, are the gaps themselves: `FuxiFtsTouch` not in the catalog
(G5), the 27 GPU/display recipes missing (G4, G7), the AMP patch not applying (G3).

## Build, macOS 27 profile

```sh
./unixnu defconfig fuxi_macos_defconfig -D ../UniXNU-fuxi --os macos-27
./unixnu fetch --os macos-27
./unixnu ipsw info --os macos-27        # 27.3 (26C5035r)
./unixnu build kernel payload --os macos-27
```

Before this can produce anything, two inputs must exist: `owned_memory_size` (G2) and `data_gib` (G8).
The Data seed is made once, as root, from the system volume:

```sh
sudo python3 scripts/make-macos-data-seed.py \
  "<OS image>" "<output>/runtime/data.dbr" --gib "<data_gib>" \
  --skip-setup --interactive-user --auto-login
```

Keep `runtime/data.dbr`: the kernel build binds its volume UUID, and a payload built with a different
seed stops and asks for a kernel rebuild.

## Boot (RAM only)

```sh
fastboot devices                        # the phone must be in the bootloader, not fastbootd
fastboot boot out/fuxi/macos-27.3-26C5035r/<config>/boot.img
```

Read, in this order: DEBUG firmware log on the panel, UniXNU menu, DarwinBoot band and hand-off page,
kernel text, then the target. The macOS argument list carries `autoreset=7200` and
`uefi-watchdog=1`, so a hung OS returns to the firmware after two hours instead of sitting dark;
`diag-export=7140` keeps the log before that deadline.

To get back to Android: hold power until the phone resets. Nothing was written.

## If something goes wrong

| Symptom | Meaning | Action |
| --- | --- | --- |
| `fastboot boot` answers `Invalid Parameter` | the image container is v4, the ABL wants v0 | fix `[bootimg.image] header_version`, rebuild, do not flash anything |
| `Load Error` | the shim advertises a nonzero text offset | `text_offset = 0` |
| Phone reboots a few seconds after the band | kernel fault before a console exists | entry-probe bisect (`docs/PORT-PLAN.md` stage 2), not a re-flash |
| Phone stays dark, no USB | firmware never reached the panel | check the firmware DTB and the memory-map rows for the unit's DDR size |
| Nothing enumerates on USB | expected at this stage | the panel and the panic screen are the log transports |

## The one write path, and why it comes last

The macOS profile eventually installs to `userdata` (three verified root windows plus a persistent Data
store). That is the only operation in this port that changes the phone, it erases Android's user data,
and it is gated on the storage path reading correct blocks first (G6). A dual-system layout keeps
Android and UniXNU in separate partitions; do not attempt it before the RAM-only boots reach the
storage stage, and do not lock the bootloader afterwards.

Recovery from a bad `userdata` write is a stock fastboot ROM restore. On this model the EDL path
normally needs an authorized account, so the practical rule is the one at the top: do not write until
the RAM-only boot proves the storage path.

## What to send back

For each boot, one block: image name and SHA-256, the source revisions in `package.manifest.json`, the
boot arguments, the last completed stage, and the log (panel photograph, USB capture, or
`diag-export` output). That is exactly what `porting.toml` needs to move an area off `planned`.
