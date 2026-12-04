# Boot chain first

Before arm64e, before drivers, before iOS 27 vs iPadOS 27: the loader has to run on this phone. It is also
the only stage that needs **no kernel at all** — BootShim and DarwinBoot live inside the firmware volume,
so a `fastboot boot` can prove the ABL, the panel, the firmware menu and the hand-off page with zero XNU.

That ordering matters because the arm64e checks themselves are EL1 code: they arrive as a payload, and a
payload is pointless until the loader can hand off.

## What the chain is made of

| Artifact | Built from | Produced by |
| --- | --- | --- |
| `SILICIUM_UEFI.fd` | `uefi-fuxi` (Mu-Silicium + `fuxiPkg`), EDK2, BootShim | `./unixnu build firmware --uefi ../uefi-fuxi` |
| `boot.img` | BootShim + the FD + the firmware DTB, packed for the ABL | `./unixnu bootimg --dtb .../sm8550-xiaomi-fuxi.dtb` |
| payload volume | the kernel, kexts, ADT | `./unixnu build payload` — **not needed for the chain** |

The board's committed `[bootimg] payload = "image"` puts the payload after the firmware volume, so the
image cannot be packed without one. For a chain-only test the carrier is switched to `ramdisk` — in a
copy of the board, never in the repository (the same guard the CI job uses for `example = true`).

## Host

Either macOS or Linux; the firmware step is EDK2 and does not need Xcode. What it does need:

| Tool | Why | Where |
| --- | --- | --- |
| `python3` ≥ 3.11 | the driver | system |
| `clang`, `lld-link`, `llvm-lib`, `llvm-rc` | `CLANGPDB` EDK2 toolchain; the four must come from the **same** LLVM release | `clang_bin` in `unixnu.local.toml` |
| `dtc`, `fdtput` | packing and checking the appended DTB | `brew install dtc` / `apt install device-tree-compiler` |
| `Mu_Basecore` checkout | EDK2 base tree | `--edk2` or `UNIXNU_EDK2` |
| the fuxi firmware checkout | `uefi-fuxi` @ `c5793bc2` (the only tree with `fuxiPkg`) | `--uefi` |

macOS EDK2 toolchain, as the project documents it:

```sh
brew install llvm@22 lld@22
mkdir -p .cache/edk2-llvm22
for t in clang llvm-lib llvm-rc; do ln -sf "$(brew --prefix llvm@22)/bin/$t" ".cache/edk2-llvm22/$t"; done
ln -sf "$(brew --prefix lld@22)/bin/lld-link" .cache/edk2-llvm22/lld-link
```

On Linux the same four binaries come from the LLVM 22 packages; `scripts/linux/setup-toolchain.py` in the
UniXNU checkout installs the kernel-side tools, and `--clang-bin` points the firmware step at the EDK2 set.

## The two commands

```sh
# 1. the chain, as a script that prints every command first
scripts/build-boot-chain.py --unixnu ../UniXNU --uefi ../uefi-fuxi --device . --no-payload --dry-run
scripts/build-boot-chain.py --unixnu ../UniXNU --uefi ../uefi-fuxi --device . --no-payload

# 2. RAM only, nothing written
fastboot boot .boot-chain/boot.img
```

Or by hand, which is what the script runs:

```sh
cd ../UniXNU
./unixnu defconfig fuxi_ipados27_defconfig --device ../unixnu-fuxi --os 27
./unixnu build firmware --device ../unixnu-fuxi --os 27 --uefi ../uefi-fuxi --target DEBUG
./unixnu bootimg --device ../unixnu-fuxi --os 27 --uefi ../uefi-fuxi --target DEBUG \
  --dtb ../uefi-fuxi/Platforms/Xiaomi/fuxiPkg/FdtBlob/sm8550-xiaomi-fuxi.dtb -o /tmp/boot.img
```

Two fuxi ports disagree about the container, and the disagreement is settled by device evidence, not by the
config audit: `OddlyLabs` booted a **v0** image on hardware (the ABL answered OKAY; a v4 image was rejected
with `Invalid Parameter`), while `kkkpc` built a **v3** image from the stock profile and has not booted it
yet. `board.toml` therefore keeps v0, and upstream's `verify()` understands both — see
[`PRIOR-WORK.md`](PRIOR-WORK.md).

`DEBUG` is deliberate: the firmware prints its log on the panel, which is the only console before the
kernel exists.

## What each visible stage proves

| Stage | Observation | If it does not appear |
| --- | --- | --- |
| ABL accepts the image | `fastboot` answers `OKAY` twice | `Invalid Parameter` = header v4; `Load Error` = nonzero text offset (`[bootimg.image]`) |
| firmware runs | DEBUG text on the panel | FV wrong or panel driver not initialised |
| menu | UniXNU menu drawn | `UniXNUPkg` not in the FV |
| loader | DarwinBoot band | DarwinBoot not reached; check the FV contents and the entry |
| hand-off | the page with kernel pa / window / video / EL1 / PARange | expected without a payload: nothing to boot |

A payload-less chain is expected to stop at the last row. That is a success for this stage, not a failure.

## Status of these instructions

- The command sequence is taken from the published fuxi CI (which builds the same three steps) and from
  `docs/building.md`; the pins are the ones this repository records (`uefi-fuxi` @ `c5793bc2`,
  UniXNU @ `8542980` + [`patches/upstream/`](../patches/upstream/README.md)).
- `scripts/build-boot-chain.py` was dry-run on this host only: it printed the board edits and the three
  commands, and it correctly reported that **this** machine lacks `clang`, `dtc`, `fdtput` and the EDK2
  set. It has not built anything on a real host yet, and there is no shell-based alternative here because
  Git Bash cannot start under this sandbox.
- Nothing in this stage has been run on the phone.
