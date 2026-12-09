# Local Mac handoff: build the iOS 27 kernel/payload

This is the shortest path to a payload-carrying `boot.img` on a macOS host, given the state of the
repo at the commit that adds this file. It exists because GitHub Actions refused to allocate the
macOS runner:

```
The job was not started because recent account payments have failed or your spending limit needs to
be increased.
```

Nothing here flashes the phone. The last step is `fastboot boot`, RAM only; a power cycle returns to
Android.

## What is proved, and what is not

Proved:

- The fuxi firmware + a kernel-less `boot.img` build in CI and reach the UniXNU menu on hardware.
- With the **fuxi fork** (`OddlyLabs/UniXNU`, branch `fuxi`), the iOS 27 kernel **compiles and links**:
  the fork's `ArmCpu` 93a5030 predates `arm64_platform_sleep_hook`, so the upstream 5f3702 hook is not
  referenced. The CC link step is solved.
- The prelink then requests `--fileset-reference`/`--allow-missing`; the profile and the board's iOS
  archive override carry them (see below). This last change has not run yet because no macOS runner
  was available.

Not proved:

- The prelink completes with the fileset reference and writes a kernel candidate.
- The payload, firmware and boot image build for the iOS 27 profile.
- The kernel reaches `bsd_init` or the root-device wait on the phone.

The four `[root]` window fields (OS/SystemOS image digests and volume UUIDs) are still `REQUIRED`.
For this first kernel they are deliberately left empty: `CONFIG_XNU_OWNER_*` is off, the kernel is
storage-disabled, and `[adt.defaults.u32] vmm-present = 1` is the AMFI route. Decrypting the AEA
windows needs macOS `/usr/bin/aea`; that is the later storage gate, not this one.

## Host

- macOS 26.x, Xcode 26.6, Python 3.14, LLVM/LLD, `dtc`, `mtools`, `openssl@3`, `unifdef`.
- The per-unit platform seed (`UNIXNU_UNIQUE_CHIP_ID`) stays in `local.toml`, which is not committed.
- Disk: ~60 GB free; the fileset reference adds a release build.

## Option: this Mac as a self-hosted GitHub runner

The `build` job accepts `runner=self-hosted`; it then targets `runs-on: [self-hosted, fuxi-mac]`.
Self-hosted runner minutes are not billed as GitHub Actions minutes — the Mac is the cost.

On the Mac:

```sh
# 1. Register the runner (the token is short-lived; the Settings page has the exact commands).
gh api -X POST repos/mpcnature/unixnu-fuxi/actions/runners/registration-token --jq .token
mkdir -p ~/actions-runner && cd ~/actions-runner
# download actions-runner-osx-arm64-*.tar.gz from the same Settings page, then:
./config.sh --url https://github.com/mpcnature/unixnu-fuxi --token <TOKEN> --labels fuxi-mac
./run.sh
```

The Mac needs Xcode 26.6 at `/Applications/Xcode_26.6.app` and Homebrew; the workflow installs
`llvm`, `lld`, `mtools`, `dtc`, `openssl@3` and `unifdef` itself. Keep ~60 GB free.

Dispatch the build on it:

```sh
gh workflow run build.yml \
  -f profile=ios27 -f run_27_build=true -f build_baseline=false -f run_boot_chain=false \
  -f unixnu_repository=OddlyLabs/UniXNU -f unixnu_ref=fuxi \
  -f runner=self-hosted -f upload_image=true
```

The job uploads `fuxi-27-build-logs-*` and, when it reaches the boot image,
`fuxi-27-boot-image-*`; the self-hosted runner does not consume the account's macOS minutes.

## Checkouts, side by side

```sh
git clone -b fuxi https://github.com/OddlyLabs/UniXNU.git UniXNU
git clone https://github.com/mpcnature/unixnu-fuxi.git UniXNU-fuxi
git clone -b fuxi https://github.com/OddlyLabs/uefi-fuxi.git uefi-fuxi
```

- Use the **fork**, not upstream `UniXNU/UniXNU`. The fork has `FuxiFtsTouch`, the
  `text_offset`/`payload = "image"` boot-image options, and the older `ArmCpu` that links.
- Pin the fork to the commit you actually test; the branch is not pinned yet (G11).
- `uefi-fuxi` is the firmware pin `c5793bc2c60a2e2f5d9fbaad8717ed3f2736bfd2` used by the boot chain.

`UniXNU/local.toml`:

```toml
[build]
device = "../UniXNU-fuxi-build"
uefi = "../uefi-fuxi"
unique_chip_id = "<this phone's platform seed>"
```

## Make the build copy

The committed board keeps `example = true`; do not edit that flag in place.

```sh
cp -R UniXNU-fuxi UniXNU-fuxi-build
sed -i '' 's/^example = true$/example = false/' UniXNU-fuxi-build/board.toml

# Install the staged iOS 27 profile into the fork.
cp -R UniXNU-fuxi/docs/G1-PROFILE/ios-27.0.1-24A446 UniXNU/profiles/os/

# Storage-disabled first kernel: CONFIG_XNU_OWNER_* is off, but the builder still passes the
# profile's [root] UUIDs as env UUIDs when they are non-empty. Empty them in the build tree.
sed -i '' 's/^os_volume_uuid = .*/os_volume_uuid = ""/; s/^systemos_volume_uuid = .*/systemos_volume_uuid = ""/' \
  UniXNU/profiles/os/ios-27.0.1-24A446/profile.toml
```

The profile already carries:

- `[kernel.prelink] kernelcache_sha256 = 349c4692…` (decoded iPhone 17 24A446 arm64e fileset)
- `slide = "-0x1000000"`, `early_security_init = …=0xfffffe00092329cc`
- `extra_args = ["--fileset-reference", "build/xnu/fileset-reference/mach.release.bcm2837.unstripped.noctf", "--allow-missing"]`
- `[adt.root.string] model iPhone18,3, target-type V57, target-sub-type V57AP, compatible V57AP`
- 31 iPadOS 27 roots (all present in the decoded iPhone kernelcache)

The board's iOS override selects `configs/fuxi_ios27_defconfig`,
`os:configs/ios.config`, the component set `ArmDTPlatform, ArmCpu, XnuPrelink, DarwinBoot`, and the
archives `build-corecrypto-14.py`, `--namespace`, `ArmDTPlatform`, `ArmCpu`,
`build-fileset-release-reference.py --lto`, `build-libpthread-kernel.py`. It also drops
`CONFIG_XNU_NATIVE_ADRENO`, `CONFIG_XNU_NATIVE_LEGACY_DISPLAY` and `CONFIG_XNU_SHENG_PMGR`, sets
`CONFIG_XNU_EXTRA_LD_ARCHIVES=""`, and adds `[adt.defaults.u32] vmm-present = 1`.

## Build

From the `UniXNU` fork checkout:

```sh
./unixnu defconfig fuxi_ios27_defconfig -D ../UniXNU-fuxi-build --os ios-27.0.1-24A446
./unixnu status --json --os ios-27.0.1-24A446
./unixnu build kernel --device ../UniXNU-fuxi-build --os ios-27.0.1-24A446
```

The kernel build runs the fileset-reference build (`build-fileset-release-reference.py --lto`) and
then `emit_prelink.py` with the profile's `extra_args`. `--allow-missing` sends unmatched fileset
calls to the reporting stub of `fileset-unmapped-call.patch`; the candidate and a JSON report are
written even when the report lists the unresolved calls (1964 in the last CI run). A prelink that
stops with `Incomplete pairing` means the `extra_args` or the `build-fileset` archive is missing.

If the kernel builds:

```sh
./unixnu build payload --device ../UniXNU-fuxi-build --os ios-27.0.1-24A446 --uefi ../uefi-fuxi
./unixnu build firmware --device ../UniXNU-fuxi-build --os ios-27.0.1-24A446 --uefi ../uefi-fuxi --target DEBUG
./unixnu bootimg --device ../UniXNU-fuxi-build --os ios-27.0.1-24A446 --uefi ../uefi-fuxi --target DEBUG \
  --dtb ../uefi-fuxi/Platforms/Xiaomi/fuxiPkg/FdtBlob/sm8550-xiaomi-fuxi.dtb \
  -o boot.img
```

If `build payload` stops at the `[root]` image digests/UUIDs, that is the storage gate, not the
first-kernel gate: the kernel/payload can be tried without the installed OS, and the four fields
need the macOS `aea` decryption of the iPhone OS/SystemOS windows.

## Boot, RAM only

```sh
fastboot devices                 # bootloader, not fastbootd
fastboot boot boot.img           # this loads to RAM; nothing is written
```

Read, in order: DEBUG firmware log, UniXNU menu, DarwinBoot band and hand-off page, kernel text,
then the panic/root-device wait. The image has no installed OS; the menu entry is the payload,
not an installation.

- `Invalid Parameter` → the container is v4; fuxi needs v0.
- `Load Error` → nonzero text offset; fuxi needs `text_offset = 0`.
- Dark panel after the band → no kernel console; the display driver is off in this first defconfig.
  Use the panic screen/firmware framebuffer and USB/serial if available.
- Power cycle returns to Android; nothing was written.
- The phone's Android properties currently report `ro.boot.flash.locked=1`, `verifiedbootstate=green`,
  `verity=enforcing`, while the 2026-12-07 boot-chain evidence used `fastboot boot` on an unlocked
  bootloader. Read `fastboot getvar unlocked` in the bootloader before relying on the boot path.

## Record

For each run, capture: `boot.img` SHA-256, the revisions from `package.manifest.json`, the boot
arguments, the last completed stage, and the log/photo. Add a `device` evidence entry to
`porting.toml`; `scripts/check-evidence.py` enforces the command/revision/reference shape.

## Checks

```sh
python3 ../UniXNU/scripts/porting-record.py check --device .
python3 scripts/check-evidence.py --device . --self-test
python3 scripts/check-evidence.py --device .
python3 scripts/check-workflows.py
python3 scripts/check-dts.py dts/fuxi.dts --include ../UniXNU-sm8550-common/dts
```

The local `audit-references.py` against the base UniXNU and the pinned SM8550 common resolves all
83 references; run it with the same `--device`/`--unixnu`/`--soc` layout the CI uses.
