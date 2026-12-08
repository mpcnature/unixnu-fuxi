# 2026-12-08 — the 12 GB fuxi unit's userdata GPT

Measured on the phone itself (Android 16, KernelSU root). Read-only: `blockdev`, `dd` and `getprop`
only; nothing was written.

## Device

`fuxi` / `2211133G`, Android 16 `OS3.0.310.0.WMCCNXM`, kernel
`5.15.194-android13-8-00019-gf4321180a397-ab15212794`.

## Commands

```sh
su -c 'blockdev --getss /dev/block/sda'                     # 4096
su -c 'blockdev --getsize64 /dev/block/by-name/userdata'    # 496517230592
su -c 'dd if=/dev/block/sda bs=4096 count=34' > gpt4k.bin   # GPT header at LBA 1 (offset 4096)
```

## GPT (logical LBA 4096, header at offset 4096)

The protective MBR is not at 512; UFS LUN 0 is 4 KiB logical sectors. The GPT header and entries were
parsed from the 4 KiB read:

| Partition | # | first LBA | last LBA | bytes |
| --- | --- | --- | --- | --- |
| `metadata` | 17 | 16,384 | 32,767 | 67,108,864 (64 MiB) |
| `super` | 31 | 751,680 | 3,110,975 | 9,663,676,416 (9 GiB) |
| `userdata` | 32 | 3,110,976 | 124,331,002 | 496,517,230,592 (462.4 GiB) |

`last_usable = 124,331,002`; `userdata` is the last partition and reaches the last usable LBA.
`blockdev --getsize64` matches `(last - first + 1) * 4096` exactly.

## Sizing decision

The macOS root set (OS + SystemOS + App) is 17,465,081,856 bytes = 16.26 GiB. `userdata` has
462.4 GiB. `data_gib` is set to **400 GiB** in the board's macOS runtime, leaving ~46 GiB for the
16.26 GiB root set and margin. The `unixnu build userdata --dry-run` capacity check is still required
before the value is trusted (G8).

## Boot state and PAC flags

```sh
grep -m1 '^Features' /proc/cpuinfo   # ... paca pacg ...
getprop ro.boot.verifiedbootstate    # green
getprop ro.boot.flash.locked         # 1
getprop ro.boot.veritymode           # enforcing
```

`paca`/`pacg` advertise pointer authentication, but this is not the G3 test: Gunyah may mask the ID
registers and the requirement is the five key-register writes and PACIA/AUTIA at EL1/EL0. The lock
state also conflicts with the 2026-12-07 boot-chain evidence, which used `fastboot boot` on an
unlocked bootloader; `fastboot getvar unlocked` from the bootloader is the authoritative read.
