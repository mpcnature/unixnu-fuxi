# UniXNU-fuxi — Xiaomi 13 on the arm64e generation

**当前状态（中文）**：这是一个移植工作区，不是可启动成品。引导链已在 CI 构建，并在真机上用 `fastboot boot` 跑到 UniXNU 菜单（未写任何分区、镜像无内核 payload）；`firmware` 和 `memory` 区因此是 `device-verified`，其余 15 个领域仍为 `planned`。
`board.toml` 保持 `example = true`，构建驱动会拒绝出镜像；11 项阻塞在 [`docs/GAPS.md`](docs/GAPS.md)（G1 现在有 iPhone 17 / iOS 27.0.1 24A446 的 profile 草稿，只剩 4 个 root 窗口字段，见 [`docs/G1-IPSW.md`](docs/G1-IPSW.md)；G2 已测 12 GB 硬件内存图（8.663 GiB 可用；固件 `ADD_BELOW` 后可见 5 GiB，固件窗口待 hand-off）；G3 已读 EL0 ID 寄存器（PAC 字段非零），EL1 key/PACIA 待跑）。
施工顺序在 [`docs/PORT-PLAN.md`](docs/PORT-PLAN.md)（含基带专章），上机与「不写 flash、只用 `fastboot boot`」的流程在 [`docs/RUNBOOK.md`](docs/RUNBOOK.md)。

Port workspace for the Xiaomi 13 (`fuxi`, SM8550 v2, `soc_id` 519) against UniXNU's two arm64e
profiles:

| Target | Profile | Product |
| --- | --- | --- |
| iOS 27 generation | `ipados-27.0.1-24A446` (current) / `ios-27.0.1-24A446` (draft) | iPad17,3 / iPhone18,3 |
| macOS 27 | `macos-27.3-26C5035r` | Mac17,11 |

**Status: the boot chain reaches the UniXNU menu on hardware; no kernel payload has run.** CI run
[47344215703](https://github.com/mpcnature/unixnu-fuxi/actions/runs/47344215703) built `SILICIUM_UEFI.fd`
and a 1,929,216-byte kernel-less `boot.img` (v0 header, text offset 0, no ramdisk); the 2026-12-07
device run loaded that image with `fastboot boot` and drew the menu on the panel, with nothing written
to any partition. The `firmware` and `memory` areas are `device-verified`; the other 15 are `planned`. The 27
kernel job is opt-in (`run_27_build`) and still fails until GAPS G4/G5/G7 close. G1 now has an iPhone 17
(`iPhone18,3`) iOS 27.0.1 `24A446` profile draft with only the four root-window fields left `REQUIRED`
([`docs/G1-IPSW.md`](docs/G1-IPSW.md)). The eleven blocking items are in [`docs/GAPS.md`](docs/GAPS.md);
the order of work is in [`docs/PORT-PLAN.md`](docs/PORT-PLAN.md); the host, build and RAM-only boot
procedure is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

Read this first if you expected a working port: nothing beyond the boot chain has run. The state of
the art for this phone is an iPadOS 17 image that reaches `bsd_init` and the root-device wait, and for
this SoC an iPadOS 27 / macOS 27 port that works on the Xiaomi Pad 6S Pro (`sheng`). Those two results
belong to two different boards and this repository does not inherit either.

Where to go next: [`docs/HANDOFF.md`](docs/HANDOFF.md) is the ordered path for someone with a Mac and
the phone, with one acceptance criterion per step; [`docs/AUDIT-LOG.md`](docs/AUDIT-LOG.md) records the
claims that measurement overturned, which is the fastest way to see what this workspace actually knows.

## Why this board is not a copy of an existing fuxi repository

Eighteen fuxi repositories are listed on the project's device page, and one of them
(`OddlyLabs/unixnu-fuxi`) has device evidence. The ones whose records name a profile target the arm64
generation (iPadOS 17.7.11, iOS 16.7.16); none documents a 27 boot. The 27 generation is arm64e only,
uses a different XNU series (`xnu-12377`), a different prelink (fileset, slide `-0x1000000`) and a
different storage model (owner-signed root windows). That is a new port, not a version bump, which is
why this repository exists rather than a branch.

Two things make it tractable:

- SM8550 is already supported for both 27 profiles by `sheng`, the official board: same GPU (A740), same
  UFS generation, same WiFi/BT combo class, same cluster layout. Every SoC-level piece has a working
  reference one board away.
- fuxi's boot chain is measured, not guessed: the ABL's container and text-offset quirks, the payload
  placement, the DarwinBoot window, the SMP/IPI argument set and the PMIC/AMFI workaround all come from
  hardware runs on this exact phone model.

## Two trees, one board

The board file is written for one checkout serving both profiles, and that checkout does not exist yet:
the fuxi fork carries the iPadOS 27 profile, `FuxiFtsTouch` and the `text_offset`/`payload = "image"`
boot-image options but has **no macOS profile**; upstream carries the macOS profile and the
`QcomBaseband`/`QcomDwc3`/`QcaBluetooth` components but has **neither `FuxiFtsTouch` nor those boot-image
options**. The measured diff and the two ways to reconcile it are in [`docs/TREES.md`](docs/TREES.md).

## Layout

```
board.toml               board identity, both profiles, macOS overrides
feeds.toml               SM8550 source pin (the 26/27 series)
configs/                 fuxi_ipados27_defconfig, fuxi_macos_defconfig
dts/fuxi.dts             board tree (measured 12 GB memory map; firmware window pending - G2)
patches/xnu-12377/       board patch series (empty; the two 17-era patches must be ported - G3, G5)
patches/upstream/        the two upstream patches the port needs, apply-checked (see its README)
porting.toml             the record: 17 areas, firmware and memory device-verified, the rest planned, with inputs and next actions
proprietary-files.txt    firmware inputs still to extract (GPU, WiFi, BT, ADSP, modem)
package/                 28 board sources for the source-storage recipe, imported byte-for-byte
                         from UniXNU-sheng @ c8f92b2 with SHA-256 pins (see package/PROVENANCE.md)
docs/                    ROADMAP, GAPS, PORT-PLAN, TREES, BOOT-CHAIN, P1-ARM64E, MEMORY-FUXI,
                         STORAGE-FUXI, PACKAGE-SOURCES, GPU-DISPLAY-FUXI, BASEBAND-FUXI, STATUS,
                         BRINGUP-CHECKLIST, RUNBOOK, HANDOFF, LOCAL-MAC-HANDOFF, PRIOR-WORK,
                         TECH-CHAIN, AUDIT-LOG, CI
scripts/package.sh       the shared packaging script (unmodified; board values live in board.toml)
scripts/import-generic-sources.py  re-imports and verifies the package sources against their pin
scripts/audit-board-scripts.py     reports the shared/board split of the 27 build scripts
scripts/window-candidates.py       turns a memory map into the largest hole-free XNU window
scripts/check-evidence.py          validates every evidence entry in porting.toml
scripts/check-workflows.py         lints the GitHub Actions workflows
scripts/audit-references.py        resolves board.toml's arch:/soc:/os:/device: references
scripts/build-boot-chain.py        builds firmware + boot image with no kernel (docs/BOOT-CHAIN.md)
scripts/collect-device-facts.sh    read-only adb/fastboot fact collection (docs/P1-ARM64E.md)
scripts/new-os-profile.py          scaffolds a profiles/os entry from an IPSW (the iOS 27 route)
scripts/ipsw-payload.py            extracts the IM4P OCTET STRING from an IPSW member
scripts/preflight-build.py         checks a host before the first build (docs/BOOT-CHAIN.md)
scripts/publish-and-run.py         creates the GitHub repository and dispatches the first build
.github/workflows/build.yml        builds on GitHub's macOS runners (see docs/CI.md)
```

## Build

On a macOS host with Xcode, next to the `UniXNU` and `uefi-fuxi` checkouts:

```sh
./unixnu defconfig fuxi_ipados27_defconfig -D ../UniXNU-fuxi --os 27
./unixnu status --json --os 27
```

It will stop. The first stop is the work list: `FuxiFtsTouch` is not in the upstream catalog (G5), the 27
GPU and display recipes are sheng's (G4, G7), the AMP patch does not apply to `xnu-12377` (G3).

## Boot

```sh
fastboot boot out/fuxi/ipados-27.0.1-24A446/<config>/boot.img
```

RAM only. Nothing is written, a power cycle returns to Android. See `docs/RUNBOOK.md` for the readout
order and the recovery table.

## Sources this draft is built from

- UniXNU documentation: [porting](https://unixnu.com/porting/), [arm64e profiles](https://unixnu.com/porting/arm64e),
  [macOS profile](https://unixnu.com/porting/macos), [baseband](https://unixnu.com/porting/baseband),
  [records](https://unixnu.com/porting/records).
- `UniXNU/UniXNU-sheng` @ `c8f92b2`: the only SM8550 board with a working macOS 27 profile.
- `OddlyLabs/unixnu-fuxi` @ `78f30b6`: the only fuxi board with device evidence (iPadOS 17.7.11).
- `UniXNU/UniXNU` @ `8542980`: profiles, catalog, prelink and packaging behaviour.

Licence: BSD-2-Clause-Patent, as the device repositories it derives from.
