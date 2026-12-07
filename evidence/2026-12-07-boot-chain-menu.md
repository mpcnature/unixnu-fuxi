# 2026-12-07 — first device observation: the boot chain reaches the menu

Owner's Xiaomi 13 (`fuxi`, SM8550), bootloader unlocked. RAM only: the image was started with
`fastboot boot`; nothing was written to any partition.

## Image

| | |
| --- | --- |
| File | `boot.img`, 1,929,216 bytes |
| SHA-256 | `2ea7764ceba2006e5105b26bf4e3a923b95f9e2af5ea60116bb3fbbc5ef225a6` |
| Header | Android v0, `kernel_size` 1,922,488, `kernel_addr` `0x8000`, `tags` `0x1e00000`, page 4096, ramdisk 0, text offset 0 |
| Firmware volume | `SILICIUM_UEFI.fd`, SHA-256 `b7d66bf956674c9b465b573a1701df0370db12a2bee32592d659c47a3c6e88da` |
| Device tree | stock fuxi DTB, SHA-256 `64ec3f8394f75e111b019efc7a3d7a21abcc746a034573b762ec237c208f9911` |
| Built by | CI run [47344215703](https://github.com/mpcnature/unixnu-fuxi/actions/runs/47344215703) at `c6f3339b25456959cc6f10f098e5bbe30f8d3c7a` (job `boot-chain`) |

## What happened

1. First attempt, from **fastbootd**: `Sending 'boot.img' (1884 KB) OKAY` then
   `Booting FAILED (remote: 'Unrecognized command boot')`. fastbootd does not implement `boot`; the
   bootloader does. No image was loaded in that attempt.
2. After `fastboot reboot bootloader`, `fastboot boot boot.img` loaded and started the image.
3. **The UniXNU boot menu is drawn on the panel.**

## What this proves, and what it does not

Proved on hardware: the ABL accepts this v0 image and starts it; BootShim hands over to the UEFI firmware;
the firmware initialises the panel, the memory map and the input path far enough to draw and run the menu.

Not yet observed: selecting an entry, the DarwinBoot band, the hand-off page (kernel pa, window, video base,
EL1, PARange), the kernel (this image has no payload). Those are the remaining rows of gate 1 in
[`../docs/ROADMAP.md`](../docs/ROADMAP.md).

## What the menu does without a payload

Selecting any entry reports **"no operating system found"**, and the firmware log shows
`setupkeypad: failed to locate STI device path! status = not found`.

Both are consistent with an image that carries no payload:

- the menu's entries need a payload FAT volume containing `EFI/UniXNU/unixnu.toml`; this image was built with
  `--no-payload` (`payload_carrier = ramdisk`, `payload_bytes = 0`), so there is nothing for an entry to load
  and the manager reports that it found no OS;
- `setupkeypad` is the firmware's keypad/keyboard path asking EFI for a Simple Text Input device path; the
  phone's keys still drive the menu, so this is a device-path warning on an input class the board does not
  populate, not a failure of the menu itself.

So the kernel-less image proves the chain up to and including the menu, and stops there by construction. The
DarwinBoot band and the hand-off page need an image **with** a payload.

## Still missing for a complete record

- the device's `fastboot getvar product` string (to name the unit in future entries);
- a panel photograph;
- the entry selection result with a payload-carrying image (the menu's "no operating system found" is the
  payload-less behaviour, not an entry failure).
