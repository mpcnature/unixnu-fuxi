# Source storage on fuxi

`CONFIG_XNU_SOURCE_STORAGE=y` is what both 27 profiles use to authorize the mounted root. On this port
it is G6, and G6 was written as "fuxi has no signed policies yet". Reading the actual tooling changes
that: **the signed policies are OS-build artifacts, not board artifacts**, and the board's share of the
work is smaller and different from what the gap said. This page records what was measured.

Sources: `UniXNU/UniXNU` @ `8542980` (`scripts/build-sheng-source-storage.py`,
`scripts/make-root-policies.py`), `UniXNU/UniXNU-sheng` @ `c8f92b2` (`scripts/policies/`, both 27
defconfigs), and the two 27 profiles.

## 1. Two layers that are easy to conflate

| Layer | What it is | Who owns it |
| --- | --- | --- |
| Policy | A 544-byte signed header per window, plus a 395-byte owner anchor and a hash table over every block of that window | the **OS profile**, because it signs the window images the profile defines |
| Runtime | A kernel archive that implements `IOBlockStorageDevice` over the UFS windows and checks each block against the policy | the **board**, because it maps the board's UFS LUN, partitions and DMA |

## 2. The policy layer is already solved for these two profiles

`sheng/scripts/policies/<profile>/<window>/` holds `manifest.header.bin` (544 B), `trusted-key.bin`
(395 B) and `verification.json`. Measured against the profiles' `[root]` tables:

| Profile | Window | Image bytes | Volume UUID | `image_sha256` matches profile |
| --- | --- | --- | --- | --- |
| `ipados-27.0.1-24A446` | OS | 9,613,344,768 | `2F8E6EED-…` | yes |
| `ipados-27.0.1-24A446` | SystemOS | 6,016,729,088 | `F914C62A-…` | yes |
| `macos-27.3-26C5035r` | OS | 14,493,417,472 | `84581E99-…` | yes |
| `macos-27.3-26C5035r` | SystemOS | 2,917,138,432 | `6678E466-…` | yes |
| `macos-27.3-26C5035r` | App | 54,525,952 | `F2AEA010-…` | yes |

The macOS windows sum to 17,465,081,856 bytes (16.26 GiB), which is the "16.4 GiB root set" the macOS
guide uses to size `data_gib`. The numbers above are that sentence, with the arithmetic shown.

Two consequences:

- **A fuxi build does not need new policies** if it boots the same profile builds. The digests and
  UUIDs are the profile's, and any board carrying those window images verifies against those headers.
  The cost is that the kernel then embeds sheng's owner anchor (`verified_root_key[395]`, copied from
  `trusted-key.bin`), so fuxi's storage chain trusts the same public key as sheng's.
- **If fuxi wants its own anchor**, it regenerates: `make-root-policies.py --tree TREE --output POLICIES
  --window OS=IMAGE:UUID --window SystemOS=… [--window App=…]`. That signs each window with a newly
  generated owner key pair (`build/verified-root-host/keys`, 0600, never committed), builds a host
  verifier with OpenSSL 3, verifies every block, and writes the same three files plus
  `build/verified-root-<window>/hashes.bin`. It needs the window images and a macOS host with
  `brew install openssl@3`.

The bundle the payload carries is `VROOTB01`: magic, version, window count, total size, then one
`(offset, length)` pair per header followed by the 544-byte headers
(`build-sheng-source-storage.py:157-163`). With
`CONFIG_XNU_SOURCE_STORAGE_TABLES="userdata"` only the headers ride in the boot image and each window's
hash table becomes the userdata object `<window>.vroot`.

Honesty note carried from the same directory: every shipped `verification.json` says
`boot_root_authenticated: false`, `hardware_tested: false`, `host_only: true`. So the policy path is
host-verified on sheng, not boot-authenticated. Do not inherit the claim that it is proven on hardware.

## 3. The runtime layer: what the board archive links

`build-sheng-source-storage.py` is shared in UniXNU but it resolves **board package sources** through
`device_source(...)`. A fuxi port must provide these in `package/` (or `kits/fuxi/` in the assembled
tree):

| Source | Generic or board | Note |
| --- | --- | --- |
| `SourceStorage.cpp`, `SourceRootPolicies.cpp`, `SourceRootBinding.cpp` | generic | the verified block device, policy handoff and root binding; copy from sheng, keep unmodified |
| `BootLog.c`, `BootReset.c` | generic | log and reset plumbing |
| `BootProcessProbe.c`, `BootUiTraceProbe.c`, `BootProcessWorker.c`, `BootWatchdogPolicy.c`, `BootDiagExport.c` | generic, **27 only** | pulled in when `UNIXNU_IOS_VERSION >= 27`; they reuse the BootProgress worker |
| `WifiFirmware.c`, `BluetoothFirmware.c` | generic, **27 only** | firmware blobs placed in `__DATA,__firmware` |
| `BootLatencyTrace.c` | optional | linked only when present |
| `NativeUfs.cpp` (drivers/ShengUfs) | board-adjacent | UFS host/LUN mapping; fuxi's LUN and clocks are the board inputs |
| `NativeRamBlock.cpp`, `VerifiedRoot` kit | generic | unchanged |

Environment contract (the script errors without it):
`UNIXNU_IPSW_BUILD` (the profile build), `UNIXNU_XNU_ARCH=arm64e`, `UNIXNU_IOS_VERSION >= 26`, and
`UNIXNU_ROOT_{OS,SYSTEMOS,APP}_{SHA256,UUID}` from the profile's `[root]`. Policies must share one
anchor; `verification.json` must show `real_c_signature_and_block_verification: true` and match the
profile digest and UUID, or the build stops (`:135-156`).

### The macOS trap worth writing down

For `UNIXNU_XNU_TARGET=macosx` the script generates `macos-target.h` with `TARGET_OS_OSX 1` and
`-include`s it (`:194-202`). Reason, in the script's own words: the macOS `IOStorageFamily` has three
more members than the iOS one (`doLockUnlockMedia`, `reportLockability`, `reportPollRequirements`), and
without them *every later `IOBlockStorageDevice` vtable slot sits 3 slots early and the original
`IOBlockStorageDriver` fails PAC on its calls*. A macOS port that skips this compiles cleanly and fails
at run time with a PAC fault that looks like a pointer-authentication problem, not a header problem.

## 4. What fuxi must supply

| Input | Status |
| --- | --- |
| userdata `first_lba`, `last_lba`, `lba_bytes` | measured 2026-12-08: `3110976`, `124331002`, `4096` (462.4 GiB; [`../evidence/2026-12-08-fuxi-storage.md`](../evidence/2026-12-08-fuxi-storage.md)) |
| `data_gib` for the persistent store | set to 400 GiB; 400 + 16.26 GiB root set fits in 462.4 GiB with ~46 GiB margin; the dry-run is pending (G8) |
| UFS LUN, host/PHY registers, clocks, resets, regulator, SMMU stream | missing (storage area inputs) |
| `<window>.vroot` objects written into userdata | missing — produced by `make-root-policies.py` or reused from a sheng userdata image |
| policy directory under `scripts/policies/<profile>/` | reusable as-is, or regenerate with a fuxi anchor |

## 5. Task list

| id | Task | Exit criterion |
| --- | --- | --- |
| S1 | Copy the generic package sources from sheng and verify they build against the 27 compile records | `--check-inputs` prints `Source storage inputs - N policies - M sources - PASS` |
| S2 | Record fuxi's UFS LUN and window placement; set `[userdata]` in `board.toml` | no `REQUIRED` left in the storage inputs |
| S3 | Decide the anchor: reuse the profile policies or regenerate with a fuxi key; write the decision here | a policy directory with matching digests and a recorded anchor choice |
| S4 | Build userdata with the three windows and their `.vroot` objects; dry-run capacity | `build userdata --dry-run` passes against `data_gib` |
| S5 | Boot iPadOS 27 with source storage and reach launchd | root mounts, launchd starts |
| S6 | Boot macOS 27 with the `macos-target.h` include and reach the login window | WindowServer presents; the PAC fault described above does not appear |

S1 and S2 are host work and can start now. S5 and S6 need the device.
