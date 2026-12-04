# Which tree each profile needs

One board repository is supposed to serve both profiles. Today it cannot: the two profiles live in
different trees, and neither tree has everything. This page records the measured difference so the
reconciliation can be planned instead of discovered during a build.

Checked by cloning both trees and diffing the files, not from memory:

| | `UniXNU/UniXNU` @ `8542980` (upstream) | `OddlyLabs/UniXNU` @ `6ae4c25` (branch `fuxi`) |
| --- | --- | --- |
| `profiles/os/` | `ipados-17.7.11-21H461`, `ipados-26.5.2-23F84`, `ipados-27.0.1-24A446`, `macos-27.3-26C5035r` | the three iPadOS profiles, **no macOS profile** |
| catalog | 28 components, including `QcomBaseband`, `QcomDwc3`, `QcaBluetooth` | 26 components, including `FuxiFtsTouch`; **none of the three above** |
| `scripts/unixnu/bootimg.py` | refactored onto `boot_template.py` + `ramdisk`; no `text_offset`, no `payload = "image"` | adds `text_offset` (shim advertises a load offset) and `[bootimg] payload = "image"` (payload appended after the firmware volume); 63 insertions / 96 deletions against upstream |
| fuxi boot-image needs | not expressible | met |

So:

| Profile | Builds from upstream | Builds from the fork |
| --- | --- | --- |
| `ipados-27.0.1-24A446` | no — no `FuxiFtsTouch`, no `payload = "image"`/`text_offset` | yes, this is what the 17-era port used |
| `macos-27.3-26C5035r` | yes for the profile and the components | no — the profile is absent |

`board.toml` in this repository uses both fork-only keys (`[bootimg] payload = "image"`,
`[bootimg.image] text_offset = 0`) and the macOS profile, so **as written it cannot resolve against
either tree**. That is the honest state, and it is why `example = true` is still set.

## Option A — carry the fuxi changes onto upstream (recommended)

Upstream is where the macOS profile, `QcaBluetooth`, `QcomDwc3` and `QcomBaseband` live, and where the
27 work is maintained. The fuxi changes are small in count, large in one place — and they now exist as
two reviewable patches in [`patches/upstream/`](../patches/upstream/README.md):

| Patch | Content | Verified |
| --- | --- | --- |
| `0001-bootimg-text-offset-and-payload-in-image.patch` | `text_offset` in `compile_shim` + `[bootimg] payload = "image"` in `build()`, written against upstream's `boot_template.py` era | `git apply --check` OK; `py_compile` OK |
| `0002-catalog-fuxi-fts-touch.patch` | the `FuxiFtsTouch` catalog entry | `git apply --check` OK; `tomllib` parses 29 components |

Exit criteria: both patches apply without fuzz, `./unixnu status --json --os 27` and `--os macos-27`
resolve from one checkout, and the iPadOS 17 image still builds (it is the regression test for 0001 —
the refactor is why this is a re-implementation rather than a cherry-pick).

## Option B — add the macOS profile to the fork (fallback)

Copy `profiles/os/macos-27.3-26C5035r` and the three catalog entries into the fork, then check whether
the fork's payload/runtime code has the features that profile needs: `gpu_addon`, `boot_shims`,
`text_fixups`, the Data seed tool and the macOS kernel arguments. If any of those lives only in
upstream's runtime code, Option B grows into Option A done backwards.

Use Option B only if change 2 in Option A turns out to break the 17 image and cannot be stabilised
quickly, and record that decision here.

## Why this is not in `GAPS.md` as a normal item

It is not a porting gap but a repository-topology gap: it blocks the *contract* of one board serving two
profiles, before any driver work starts. It is tracked as G11, together with the missing source pins.
