# The whole chain, top to bottom

One page for the question "how does a phone that boots Android end up running iOS 27". Everything below is
from the repositories this workspace reads, with the layers named as UniXNU names them.

```
 power on
   │
   ├─ ABL (Qualcomm bootloader, signed) ── verifies the boot image, jumps to it
   │
   ├─ BootShim ─────────────────────────── position independent; copies the firmware volume to FD_BASE
   │
   ├─ UEFI firmware (SILICIUM_UEFI.fd) ─── SM8550 platform init, panel, memory map, block I/O, FAT
   │     └─ UniXNU.efi ─────────────────── menu, entry selection, ADT assembly
   │     └─ DarwinBoot ─────────────────── copies kernel/ADT/trust cache/ramdisk, builds boot_args
   │
   ├─ XNU (kernel.macho) ───────────────── native drivers + the original kexts, prelinked together
   │     └─ bsd_init ───────────────────── mounts the root, execs launchd
   │
   └─ userland (OS / SystemOS / App) ───── launchd, Setup, SpringBoard or WindowServer
```

## 1. ABL and BootShim — the part that is not ours

The ABL loads the Android boot image at the addresses its header names, verifies it against the device's
keys, then jumps to the "kernel". Here that kernel is BootShim, which ignores the usual kernel role: it is
position independent, copies the firmware volume to the firmware base, and enters UEFI.

fuxi's ABL has two measured quirks (from the iPadOS 17 port's hardware runs):

- it refuses a header v4 image (`Invalid Parameter`) — the image must be the v0 container;
- it refuses an ARM64 header whose text offset points at the firmware address (`Load Error`) — the shim
  advertises text offset 0 and copies the volume itself;
- it keeps the boot image's ramdisk in `vendor_boot`, so a payload cannot ride there; it is appended after
  the firmware volume instead and published by `FuxiBootMemoryDxe` (`[bootimg] payload = "image"`).

## 2. UEFI firmware — `uefi-fuxi`

A Mu-Silicium tree (`uefi-sheng` plus the fuxi platform, `fuxiPkg`). It owns everything that must work
before an OS exists: display, input, interrupts, the memory map, block devices, FAT. Its modules:

| Module | Role |
| --- | --- |
| `SimpleFbDxe` | framebuffer on the panel; the only visible console before the kernel |
| `UniXNUDxe` / `UniXNUPkg` | the menu, entry selection, driver loading, ADT assembly |
| `DarwinBoot` | the XNU loader (next layer) |
| `DiskIoDxe`, `PartitionDxe`, FAT | lets the loader read files from the ESP-like volume |
| `FuxiBootMemoryDxe` | publishes the appended payload volume the shim hands over |

The firmware is where the board's memory map becomes law: DarwinBoot may hand XNU only a contiguous run,
which is why a wrong DDR map is a firmware problem, not a kernel one.

## 3. UniXNU and DarwinBoot — the hand-off

`UniXNU.efi` reads the entry's configuration (kernel arguments, payload location, device tree), builds the
**ADT** (Apple Device Tree — the machine description XNU matches drivers against) and calls DarwinBoot.
DarwinBoot copies the kernel, ADT, trust caches and ramdisk to their load addresses, assembles `boot_args`,
calls `ExitBootServices`, and jumps to the kernel at EL1.

The "hand-off page" it draws is the first checkpoint with real numbers: kernel physical address, the
memory window XNU receives, the framebuffer base and geometry, the exception level, and the physical
address range. On fuxi's 17 port that page reported kernel pa `0x8C007C000`, window `0x130000000`, video
`0xB8000000` at 1080x2400, EL1, PARange 2.

## 4. XNU — one kernel, three shapes

Which kernel gets built is decided by the **OS profile**, not the board:

| Profile | Arch | Kernel input | Runtime |
| --- | --- | --- | --- |
| `ipados-17.7.11-21H461` | arm64 | XNU 10063-era + arm64 patches | iPadOS 17 userland |
| `ipados-27.0.1-24A446` | **arm64e** | XNU `12377.121.6` + Darwin 26 syscalls, fileset kernelcache, slide `-0x1000000` | iPadOS 27 userland |
| `macos-27.3-26C5035r` | **arm64e** | the same XNU built with `XNU_TARGET_OS_OSX`, macOS kext layouts | macOS 27 userland |

Three things happen in the kernel build:

1. **Configuration**: `arch:configs/common.config` + `soc:configs/sm8550.config` + `os:configs/*.config` +
   the board defconfig. SM8550 gets the non-SPTM pmap, 4 KiB pages, chained fixups, no Apple CPU counters.
2. **Patch series**: four ordered sets (`arch`, `soc`, `os`, `device`). The 26/27 work lives in
   `soc:patches/xnu-12377`.
3. **Prelink**: the original kexts from the target kernelcache are linked with the board's own drivers into
   `kernel.macho`. The arm64e iPadOS kernelcache is a stripped `MH_FILESET` whose kexts branch straight into
   the kernel; the macOS one keeps its symbols and stays at its link addresses.

## 5. Drivers — three questions per subsystem

Every driver in this port answers the same three questions, and the answer is what the porting record
stores:

| Question | Content | Where it lives |
| --- | --- | --- |
| Hardware | registers, clocks, resets, interrupts, DMA, power owner | SoC repository + board DTS/headers |
| OS | which IOKit class it publishes, how it matches, which OS ABI (selectors, vtables, completions) | the component or the board package |
| Build | sources, compile record, archive, link input, late class registration | `board.toml` archives + build scripts |

Two kinds coexist: plain C services started by the board (ArmCpu, ArmDTPlatform, RamBlock) and IOKit
subclasses whose vtable has to line up with the original kext (storage, GPU, HID). The second kind is why
ABI work — class layouts, metaclass registration, PAC-compatible calls — is a first-class task here.

## 6. Storage and root — where 17 and 27 diverge most

| | arm64 (17) | arm64e (26/27) |
| --- | --- | --- |
| Root device | native UFS + RAM block | source storage: `IOBlockStorageDevice` over the UFS windows |
| Authorization | none / mockfs | owner-signed policy per window |
| Root set | one OS image | OS + SystemOS (+ App on macOS) |
| Policy format | — | `VROOTB01`: 544-byte signed header per window, 395-byte owner anchor, hash table per block |

The policy directory ships per **OS profile** (`scripts/policies/<profile>/<window>/`), not per board: the
digests are the IPSW's window digests. The board's share is the runtime archive and the userdata
placement, plus the decision whether to reuse that anchor or sign with its own key.

## 7. Userland

The target IPSW's `OS` (and `SystemOS`, `App`) images are written into the device's userdata partition. On
boot the kernel mounts the root read-only, unions SystemOS over it, mounts the writable Data volume (from
the seed on macOS), applies the trust caches, and executes `launchd`. Everything visible — Setup
Assistant, SpringBoard, WindowServer — is the IPSW's own userland, not something this project writes.

## 8. The peripherals, one line each

- **Display**: firmware GOP framebuffer → kernel display driver → `IOMobileGraphicsFamily` → compositor.
  macOS additionally needs a direct-scanout pixel format, done with a signed-text fixup in the shared cache.
- **Touch**: GENI SPI controller + the controller's protocol → `IOHIDDevice` → HID events.
- **GPU**: Adreno 740 + GMU firmware + SMMU → `IOAccelerator` → Metal. On macOS the Metal plugin is a
  bundle the kernel writes to `/Library/GPUBundles`.
- **Wi-Fi**: WCN7850 over PCIe/MHI → `IONetworkingFamily` `en0` → userspace supplicant. macOS's TimeSync
  clock keys off `en0`, so the desktop waits for it.
- **Bluetooth**: UART/GENI → `/dev/cu.BLTH` → daemon + BlueTool.
- **USB**: DWC3 → `AppleUSBXDCI`/`XHCI`; also the cheapest kernel log transport before the panel works.
- **Audio**: ADSP firmware + GPR/GLINK → codec → HAL plug-in.
- **Power**: RPMh/PMGR. AMFI waits for an `ApplePMGRNub`, satisfied either by a board PMGR bridge or by
  declaring a virtual platform in the ADT.
- **Baseband**: modem firmware (MBA/MPSS) → QMI over GLINK/QRTR → the `QcomBaseband` bridge, which presents
  Apple's baseband classes → CommCenter → IPA/GSI → QMAP muxes → `pdp_ip0`.

## 9. arm64e, specifically

iOS/iPadOS 27 are arm64e only. That means the kernel boots with pointer authentication, links the original
arm64e kexts, and runs arm64e processes with JOP. The requirement is not "an Armv9 CPU" (SM8550 is) but
**usable PAC at EL1**: the five key registers writable, `PACIA`/`AUTIA` not trapped, `HCR_EL2.APK/API`
clear. Qualcomm's Gunyah hypervisor hides PAuth from EL1 via `HCR_EL2.TID3`, so the ID registers can read
zero while the hardware is capable — which is why the probe writes the keys first and reads the IDs second.

## 10. Where fuxi stands on this chain

| Layer | State |
| --- | --- |
| ABL / BootShim quirks | measured on hardware (17 port) |
| UEFI firmware | builds in the fork's CI; not built here |
| DarwinBoot hand-off | reached on hardware in the 17 port |
| XNU entry → `bsd_init` | reached in the 17 port; 27 never attempted |
| Storage / root | 17 stops at the root-device wait; 27 needs source storage |
| Userland | never reached on fuxi |
| arm64e | never measured; probe compiles, not run |
| Peripherals | touch has real evidence; display/GPU/net/audio/power/baseband do not |
| Cellular | no SM8550 adapter exists anywhere yet |
