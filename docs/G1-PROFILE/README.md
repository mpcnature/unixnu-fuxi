# iOS 27 profile draft (staging copy)

This directory is a **staging copy** of `profiles/os/ios-27.0.1-24A446/` for UniXNU. The board build
does not load it from here. To use it, copy the `ios-27.0.1-24A446/` directory into a UniXNU checkout
at the pinned commit (or a fork) and run:

```sh
./unixnu status --json --os ios-27.0.1-24A446
```

The profile was scaffolded from the iPhone 17 (`iPhone18,3`) iOS 27.0.1 `24A446` IPSW. The IPSW URL,
size and SHA-256 are in [`../G1-IPSW.md`](../G1-IPSW.md); only the profile text is committed here,
never the IPSW.

## Measured or derived values

| Field | Value | Source |
| --- | --- | --- |
| `[os] xnu_version` / `xnu_revision` | `12377.121.6` / `ac9718fb…` | pinned `ipados-27.0.1-24A446` reference (same OS build) |
| `[ipsw] product` / `version` / `build` | `iPhone18,3` / `27.0.1` / `24A446` | BuildManifest |
| `[ipsw] chip_id` / `board_id` | 33104 / 8 | BuildManifest |
| `[ipsw] device_class` | `v57ap` | BuildManifest `Info.DeviceClass` |
| `[ipsw.sha256]` | `594bb83a…` | SHA-256 of the raw `kernelcache.release.v57` member |
| `[kernel.prelink] kernelcache_sha256` | `349c4692…` | SHA-256 of the decoded arm64e `MH_FILESET` (78,135,296 bytes) |
| `[kernel.prelink] slide` | `-0x1000000` | same-build iPadOS 27 reference; both filesets share `__TEXT` base `0xfffffe0007004000` |
| `[kernel.prelink] early_security_init` | `com.apple.driver.AppleMobileFileIntegrity=0xfffffe00092329cc` | iPad reference `+0xe7ec` in AMFI `__TEXT_EXEC`, carried to the iPhone kext's segment |
| `[adt.root.string]` | `model iPhone18,3`, `target-type V57`, `target-sub-type V57AP`, `compatible V57AP` | decoded DeviceTree |
| `[adt.chosen.*]` | copied from the reference profile | verify against the DeviceTree |
| `[kernel.prelink] extra_args` | `--fileset-reference build/xnu/fileset-reference/mach.release.bcm2837.unstripped.noctf`, `--allow-missing` | copied from `ipados-27.0.1-24A446`; `build-fileset-release-reference.py --lto` produces the reference and `fileset-unmapped-call.patch` provides the reporting stub |
| `[kernel.prelink] roots` | 31 iPadOS 27 bundle ids | all 31 occur in the decoded iPhone kernelcache; the prelink closure is not proven |

## Resolution check (2026-12-08)

With the pinned UniXNU snapshot and the pinned SM8550 common source, this resolves:

```sh
python3 unixnu status --json --os ios-27.0.1-24A446 -D ~/unixnu-fuxi \
  --local-module soc:sm8550=<UniXNU-sm8550-common-2dc650c>
```

It exits 0 and merges the profile values above. The board carries
`[os_overrides."ios-27.0.1-24A446".kernel]` so the kernel uses `os:configs/ios.config` instead of the
base `os:configs/ipados.config`. The status work list is the unfetched source modules (`ShengUfs`,
`xnu`, `edk2`, `libdispatch`, `libplatform`, `libpthread`, `AvailabilityVersions`, `IOStorageFamily`,
`corecrypto-2023`), not a profile error.

## Still REQUIRED

`[root]` only:

- `os_image_sha256`
- `os_volume_uuid`
- `systemos_image_sha256`
- `systemos_volume_uuid`

These need the decrypted OS/SystemOS windows. The `.root_hash` members are APFS root hashes, not these
digests; the AEA windows need macOS `/usr/bin/aea` and the WKMS key. See `docs/G1-IPSW.md` for the
cross-check and the blocker.

## Files

- `profile.toml` — the draft.
- `configs/ios.config` — copied from `ipados-27.0.1-24A446`, same OS build; review for iOS.
- `patches/xnu/series` — the four Darwin 26 patches; copied from the same profile.

Do not add Apple disk images, firmware, keys or the per-unit platform seed to this directory.
