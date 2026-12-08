# G1: the iPhone iOS 27 IPSW and profile

G1 needs an iPhone `ios-27` profile, because the only 27-generation profile in UniXNU is
`ipados-27.0.1-24A446` (iPad17,3). This page records the IPSW chosen for that profile and the exact
steps that turn it into a profile draft. It records a decision and a download pin; it is not evidence
that the profile exists or builds.

## Choice

| | |
| --- | --- |
| Product | iPhone 17, `iPhone18,3`, boardconfig `V57AP`, platform `t8150`, cpid 33104 |
| Version / build | iOS 27.0.1 / `24A446` |
| Why this model | 1206×2622, 120 Hz ProMotion, closest aspect ratio to fuxi's 1080×2400 panel; the same model the published K90 port used for its 120 Hz identity |
| Why this build | It is the **same OS build** as the existing `ipados-27.0.1-24A446` profile, so the XNU series, Darwin 26 patches and root-window behaviour have a direct reference; it does not add a second version variable |
| Signed | No. Apple no longer signs 27.0.1; that blocks `restore`, not downloading or extracting the IPSW |

## IPSW pin

| | |
| --- | --- |
| File | `iPhone18,3_27.0.1_24A446_Restore.ipsw` |
| Size | 12,757,157,743 bytes |
| SHA-256 | `de6125885921f609bb2e80f85576e03fa5a400ba55d02b8ddaec88a53270316a` |
| URL | `https://updates.cdn-apple.com/2026FallFCS/052dd27b-a831-4746-b00a-2e6a7f5a5586/iPhone18,3_27.0.1_24A446_Restore.ipsw` |
| Source of the metadata | `https://api.ipsw.me/v4/device/iPhone18,3?type=ipsw`, queried 2026-12-07 |

The IPSW is an input, not a repository artifact. Only the URL and SHA-256 belong in the profile's
`[ipsw]` section; do not commit the file (AGENTS.md rule 11).

## Reference profile

The pinned UniXNU profile used as `--reference` is
`profiles/os/ipados-27.0.1-24A446/profile.toml` at UniXNU `8542980d02b4d2cc5c32ee3542de1760b2562aac`
(the same pin as `porting.toml`). A local copy is enough for the scaffold:

```sh
mkdir -p ipsw/reference-ipados-27.0.1-24A446
curl -fsSL -o ipsw/reference-ipados-27.0.1-24A446/profile.toml \
  https://raw.githubusercontent.com/UniXNU/UniXNU/8542980d02b4d2cc5c32ee3542de1760b2562aac/profiles/os/ipados-27.0.1-24A446/profile.toml
```

## Steps

1. Verify the download:

   ```sh
   sha256sum iPhone18,3_27.0.1_24A446_Restore.ipsw
   # expect de6125885921f609bb2e80f85576e03fa5a400ba55d02b8ddaec88a53270316a
   ```

2. Print what the IPSW can prove before writing anything:

   ```sh
   python3 scripts/new-os-profile.py --ipsw iPhone18,3_27.0.1_24A446_Restore.ipsw --inspect
   ```

   Check `variant`, `product_type`, `product_version`, `build`, `chip_id`, `board_id`,
   `kernelcache`, `kernelcache_sha256` and the member paths.

3. Scaffold the profile:

   ```sh
   python3 scripts/new-os-profile.py \
     --ipsw iPhone18,3_27.0.1_24A446_Restore.ipsw \
     --product iPhone18,3 \
     --reference ipsw/reference-ipados-27.0.1-24A446/profile.toml \
     --url https://updates.cdn-apple.com/2026FallFCS/052dd27b-a831-4746-b00a-2e6a7f5a5586/iPhone18,3_27.0.1_24A446_Restore.ipsw \
     --out profiles/os/ios-27.0.1-24A446
   ```

4. Fill the fields the scaffold deliberately leaves `REQUIRED`:

   - `[adt.root.string] target-type` and `compatible`: read them from this IPSW's DeviceTree. Do not
     copy `J820`/`J820AP` from the iPad profile; they are device identity.
   - `[kernel.prelink] slide`, `roots` and `early_security_init`: properties of this kernelcache. The
     slide is not the build number's; re-derive it from the prelink.
   - `[root] os_image_sha256`, `os_volume_uuid`, `systemos_image_sha256`, `systemos_volume_uuid`:
     from the OS and SystemOS windows this IPSW carries.
   - `configs/ios.config` and `patches/xnu/series`: start from the iPadOS 27 profile (same OS build)
     and review; the Darwin 26 patch series paths are shared under `patches/xnu-12377/`.
   - `abi/original-classes.json`: iPhone kernelcache-specific; the iPad one is not transferable.

5. Only after `./unixnu status --json --os ios-27` resolves, move G1 in `docs/GAPS.md` and record the
   command and revision in `porting.toml`.

## Result: the 24A446 scan (2026-12-07)

`--inspect` on the downloaded IPSW produced:

| | |
| --- | --- |
| Product | `iPhone18,3` (iOS 27.0.1) |
| Build | `24A446` |
| chip_id | 33104 (`0x8150`) |
| board_id | 8 (`0x08`) |
| DeviceClass | `v57ap` |
| KernelCache | `kernelcache.release.v57` |
| KernelCache raw member SHA-256 | `594bb83a240f165b2f7494e442287c4957ac60b45034588cbffaf8bc7b88ae8f` |
| KernelCache payload | thin arm64e `MH_FILESET`, 78,135,296 bytes |
| KernelCache payload SHA-256 | `349c4692a6a85df0d396681f28d2d48dc04b95c6d60df0f94d84501e3d0c57e3` |
| DeviceTree | `Firmware/all_flash/DeviceTree.v57ap.im4p` |
| DeviceTree identity | `target-type V57`, `target-sub-type V57AP`, `compatible V57AP`, `model iPhone18,3` |
| Fetch members | KernelCache, DeviceTree, StaticTrustCache, Cryptex1,SystemTrustCache, Cryptex1,AppTrustCache, OS |

The scaffold wrote a draft under `~/ipsw/ios-27.0.1-24A446/` (not committed; the profile belongs
in UniXNU): `profile.toml`, `configs/ios.config` and `patches/xnu/series`. The DeviceTree and the
kernelcache were decoded locally with the Apple open-source decoder from `github.com/lzfse/lzfse`;
both IM4P payloads are LZFSE (`bvx2`). The DeviceTree gives `target-type V57`, `target-sub-type
V57AP`, `compatible V57AP`, `model iPhone18,3`.

The kernelcache payload is a thin arm64e Mach-O (`MH_FILESET`, 78,135,296 bytes) whose SHA-256 is
`349c4692a6a85df0d396681f28d2d48dc04b95c6d60df0f94d84501e3d0c57e3`. That fills
`[kernel.prelink].kernelcache_sha256`; the raw IM4P member hash stays in `[ipsw.sha256]`. They are
not interchangeable: `docs/concepts/prelink.md` says the prelink pins the arm64 slice of the LZFSE
payload.

The decode is reproducible with the repository's extractor and the Apple open-source decoder:

```sh
python3 scripts/ipsw-payload.py --ipsw iPhone18,3_27.0.1_24A446_Restore.ipsw \
  --member kernelcache.release.v57 --out kernelcache.lzfse
lzfse -decode -i kernelcache.lzfse -o kernelcache.bin
sha256sum kernelcache.bin
```

Still `REQUIRED` in the draft: `[kernel.prelink] slide` and `early_security_init`, and the four
`[root]` window digests/UUIDs. `roots` carries the 31-entry iPadOS 27 list as a starting point:
all 31 bundle identifiers occur in the decoded iPhone kernelcache, so the list is valid as
identifiers, though the prelink closure itself is not proven. The kernelcache is a stripped
`MH_FILESET` with no `LC_SYMTAB`, so `early_security_init` cannot be read from symbols and still
needs disassembly of the AMFI kext.

The scaffold also writes an `[ipsw.sha256]` table with the kernelcache member pin. The pinned
iPadOS 27 profile does not carry that table (it pins the kernelcache only under
`[kernel.prelink].kernelcache_sha256`), so confirm the loader accepts it before relying on it.

The BuildManifest `Digest` for `OS` and `Cryptex1,SystemOS` is 48 bytes (SHA-384), not the 32-byte
SHA-256 the `[root]` fields hold; those four fields still require the decrypted window images.

## What this does not prove

A generated profile proves only that the scaffold read the IPSW's BuildManifest and hashed its
kernelcache. It does not prove the kernelcache is covered by the pinned XNU source, that the prelink
roots are complete, that the ADT identity is accepted, or that the userland boots. The version-boundary
audit (AGENTS.md rule 3) and the device runs in `docs/HANDOFF.md` are still required.
