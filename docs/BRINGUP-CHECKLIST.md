# Bring-up checklist: the first 60 minutes on the phone

This is the operational form of [`RUNBOOK.md`](RUNBOOK.md): eight checkpoints, each with one command,
one observation that proves it, what to capture, and what to do when it fails. It is written to be run
top to bottom in about an hour, and it is written to be stopped early — a stage that does not pass in
its box is a datum, not a setback.

Two rules, repeated because they are the whole safety model:

- **Nothing is flashed.** `fastboot boot` loads the image into RAM; a power cycle returns to Android.
- **A failed stage is recorded, not retried with a different image.** Change one variable at a time, and
  write down which.

## Before the phone is touched

| # | Check | Command / evidence |
| --- | --- | --- |
| 0.1 | Host has Xcode and the three checkouts side by side | `xcodebuild -version`, `ls ../UniXNU ../uefi-fuxi` |
| 0.2 | Branch understood: the iPadOS 27 profile needs the fuxi tree, macOS 27 needs the reconciled one | [`TREES.md`](TREES.md) |
| 0.3 | Platform seed available (`unique_chip_id`) | it is not in any repository; see [`RUNBOOK.md`](RUNBOOK.md) |
| 0.4 | Phone: bootloader unlocked, battery > 50%, USB data cable, `fastboot devices` lists it | `fastboot devices` |
| 0.5 | Nothing to write: no `fastboot flash`, no `fastboot oem`, no relock | this page has no flash step |

## Stage F — firmware and image build (host, ~20 min)

| # | Action | Passes when | If it fails |
| --- | --- | --- | --- |
| F.1 | `./unixnu build firmware --uefi ../uefi-fuxi --target DEBUG` | `SILICIUM_UEFI.fd` exists under `Build/fuxiPkg/DEBUG_CLANGPDB/FV/` | read the first missing file; it is usually an un-pinned submodule or `Binaries/` input |
| F.2 | `./unixnu bootimg` | `boot.img` produced, its ARM64 header text offset is 0 | container v4 or a nonzero text offset is what the fuxi ABL rejects — see [`board.toml`](../board.toml) `[bootimg]` |
| F.3 | `sha256sum boot.img` | hash recorded next to the source revisions | — |

Capture: image SHA-256, `package.manifest.json` revisions, firmware build target.

## Stage L — loader (device, ~20 min)

| # | Action | Passes when | If it fails |
| --- | --- | --- | --- |
| L.1 | `fastboot boot boot.img` | serial answers `OKAY` twice (sending, booting) | `Invalid Parameter` = container v4; `Load Error` = text offset |
| L.2 | watch the panel | DEBUG firmware text appears | no text = firmware never ran; check the FV and the panel init |
| L.3 | menu appears | UniXNU menu is drawn | menu missing = `UniXNUPkg` not in the FV |
| L.4 | select the entry | DarwinBoot paints its band | band missing = DarwinBoot not reached |

Capture: a photograph of each screen (L.2-L.4), the fastboot output verbatim, the firmware log if the
log exporter is in the FV.

These four are the only ones the fuxi iPadOS 17 port already proved on hardware, so a failure here is
more likely a build/host mistake than a board fact.

## Stage K — kernel entry to bsd_init (device, ~10 min)

| # | Action | Passes when | If it fails |
| --- | --- | --- | --- |
| K.1 | let the loader hand off | hand-off page: kernel pa, window, video base, EL1, PARange 2 | wrong window = [`MEMORY-FUXI.md`](MEMORY-FUXI.md); no page = loader argument set |
| K.2 | kernel starts | bands / `vc-text=1` console appears | reboots within seconds = an early fault; the three known fuxi causes are in [`PORT-PLAN.md`](PORT-PLAN.md) stage 2 |
| K.3 | `bsd_init` | console prints past `bsd_init` | assert before any console = the AMP patch (G3) |

Capture: panel photo; if the kernel panics, the panic screen text (it draws on the framebuffer DarwinBoot
passed, which is why `panic_screen = true`).

## Stage R — storage and root (device, ~10 min)

| # | Action | Passes when | If it fails |
| --- | --- | --- | --- |
| R.1 | root-device wait | kernel reports it is waiting for the root device, and stays alive | immediate panic = storage archive not linked (G6) |
| R.2 | window publish | `OS`, `SystemOS` (and `App` on macOS) appear | policy header mismatch = the window digest does not match the profile's `[root]` |
| R.3 | mount | root mounts, `launchd` starts | see [`STORAGE-FUXI.md`](STORAGE-FUXI.md) S5 |

Capture: panic text or console; if `diag-export` is enabled, the exported log before the deadline.

## Stage U — userland (device, open-ended)

| # | Action | Passes when |
| --- | --- | --- |
| U.1 | iPadOS 27 | Setup Assistant or home screen |
| U.2 | macOS 27 | login window or Setup Assistant, WindowServer presenting |

## Recording the result

Each passed checkpoint becomes one `device` evidence entry in [`porting.toml`](../porting.toml) and moves
its area's status. The entry needs a command, **the full 40-character source revision**, a result, and a
reference that is either an HTTPS URL or a file committed to this repository:

```toml
{ kind = "device", command = "fastboot boot out/fuxi/.../boot.img",
  revision = "<40 hex characters>", reference = "evidence/2026-11-22-stage-L.md",
  result = "ABL OKAY; DEBUG log on panel; UniXNU menu; DarwinBoot band" }
```

`scripts/check-evidence.py --device .` rejects an entry that is missing the revision, the command or a
resolvable reference, and `--self-test` proves the checker itself still works.

| Stage | Record area it moves | Level it reaches |
| --- | --- | --- |
| F | firmware, packaging | `host-verified` |
| L | firmware | `device-verified` |
| K | cpu, memory, diagnostics | `device-verified` |
| R | storage | `device-verified` |
| U | the subsystems enabled in the image | `device-verified` |

## Stop conditions

Stop and write the record, without trying another image, when:

- the phone reboots before the hand-off page (firmware-level fault, not a kernel one);
- two different images fail at the same checkpoint (the checkpoint is the fact, not the image);
- any stage needs something written to the phone to continue — that is the point where the read-only
  rule earns its keep.
