# Device agent guide

This repository owns the Xiaomi 13 (`fuxi`, SM8550 v2) board: DTS, peripheral wiring, component
selection, firmware inputs, the board recipes and packaging. Shared SM8550 resources belong to
`UniXNU-sm8550-common`; the build driver, the component catalog and the documentation belong to
`UniXNU`.

It targets the arm64e profiles `ipados-27.0.1-24A446` and `macos-27.3-26C5035r`. It is a draft:
`board.toml` keeps `example = true` until every item in `docs/GAPS.md` is closed.

## Read first

| Task | Required reading |
| --- | --- |
| Every session, before any edit | this file, `README.md`, `docs/GAPS.md`, `docs/ROADMAP.md`, `docs/AUDIT-LOG.md`, and the `[[area]]` in `porting.toml` you will touch |
| The 27 generation and the version boundary | [arm64e profiles](https://unixnu.com/porting/arm64e), [macOS profile](https://unixnu.com/porting/macos), `docs/P1-ARM64E.md`, and the profile's own `dyld_shared_cache` (rule 3) |
| Hardware facts | `dts/fuxi.dts`, the selected SoC DTSI, this unit's stock DTS and firmware; `docs/MEMORY-FUXI.md`, `docs/STORAGE-FUXI.md`, `docs/GPU-DISPLAY-FUXI.md` as the subsystem demands |
| Drivers | [Adaptation sequence](https://unixnu.com/porting/drivers) and `docs/PORT-PLAN.md` |
| Baseband | [Baseband](https://unixnu.com/porting/baseband); never compile the Coachz IPA v4.2 adapter for this SoC |
| Images | [Prelink](https://unixnu.com/concepts/prelink), [payload](https://unixnu.com/concepts/payload), [UEFI](https://unixnu.com/porting/uefi-firmware) |
| Device work | `docs/BRINGUP-CHECKLIST.md`, `docs/RUNBOOK.md` |
| Before claiming progress | `docs/STATUS.md` and the evidence schema in `porting.toml` |

## Ground rules

These are hard. A change that breaks one is rejected even if the phone looks better afterwards.
They adapt the field record of the published five-week iOS 26.6.2 port to the Redmi K90
(`iola1999/hackios-redmi-k90-annibale`) and this workspace's own `docs/AUDIT-LOG.md`. The K90 results
are board-specific: they are lessons about method, never values for fuxi.

1. **The device is the source of truth.** A value enters a file only with its source written beside
   it, and that source is one of: this unit's stock DTS/firmware; a measurement on this unit; the
   pinned IPSW's own binaries (DeviceTree, kernelcache, `dyld_shared_cache`); the pinned XNU source.
   Another board's value — `sheng`, the 17-generation fuxi port, the K90 port — is a reference that
   must name its board, profile and revision, never a default. Unknown values are `REQUIRED` plus
   the measurement that fills them.

2. **Never make a result true by masking its cause.** Forbidden: swizzling a system view to change
   its appearance; returning a fixed-colour shader or pipeline when translation or compilation
   fails; hardcoding system properties, capacity, identity or capability; swallowing an error and
   reporting success; disabling a check or a service to stop a symptom; editing pinned sources in
   `package/` to avoid a re-import. Locate the underlying contract first — disassemble the shared
   cache, daemon or ABL, read the XNU source at the profile's pin, or instrument the kernel — and
   fix that. If the root cause is not found this session, record the gap and say so; a known gap is
   acceptable, a hidden one is not.

3. **Audit the version boundary before building on it.** The userland is fixed binary; the open XNU
   source lags. Scan the profile's SystemOS `dyld_shared_cache` for syscall stubs, Mach traps and
   MIG tables and diff them against the pinned `xnu-12377` tree. The K90 port measured iOS 26.6.2
   covered by `xnu-12377.121.6`, while iOS 27.0.1 added 8 undisclosed syscalls and a new
   process-property layout. This board targets `ipados-27.0.1-24A446`: run the same audit on that
   cache before G1 is considered answered, and record the diff in `porting.toml`.

4. **Measure before changing; one variable per boot.** A hypothesis is worth nothing until it has an
   observable. Use the cheapest transport that reaches the question: panic screen, `-v`/serial,
   `diag-export`, entry-probe bisect, then a kernel counter or frame capture. Change one thing per
   boot. A change that cannot be measured is not ready.

5. **Evidence before status.** `porting.toml` moves an area off `planned` only with the record
   format's evidence: a host entry with command, 40-character revision, result and log, or a device
   entry with command, image SHA-256, device, firmware and log. `implemented` means nobody ran it.
   A failing build is `planned` with a better `next_action`. Never promote a status from a
   screenshot, a self-report, or a green job that did not produce the claimed artifact.

6. **No borrowed constants.** The measured ceiling for a hole-free window on this board is 5.00 GiB;
   sheng's 6 GiB has nowhere to sit. `chip_id 6050`, `data_gib 210`, `0x180000000` and every other
   sheng value are wrong here until measured. When a number is unknown, the file says `REQUIRED` and
   the page says how to measure it.

7. **Every newly discovered constraint is written down in the same session.** Hardware fact, ABI
   contract, boot argument, firmware quirk, failed assumption: put it in the relevant `docs/` page,
   in `porting.toml`, or in this file before the session ends. The next agent starts with no memory
   of this conversation; only the repository survives. If a measurement overturns an earlier claim,
   append it to `docs/AUDIT-LOG.md` with the evidence.

8. **Keep boards, profiles and claim types separate.** Name the board, profile and revision with
   every result. A `sheng` result proves the SoC class; a 17-generation fuxi result proves the
   phone's boot chain; neither proves a 27 fuxi register, window or partition. Host results and
   device observations are separate entries. Do not merge them into a stronger claim than either
   supports.

9. **Never flash.** The only way an image reaches this phone is `fastboot boot`; a power cycle is
   the undo. The one eventual write path is the userdata install, gated on the storage path reading
   correct blocks (G6) and documented in `docs/RUNBOOK.md`. The K90 port's later flashed dual-slot
   stage is a different project at a later stage; it does not authorize writing anything here.

10. **Budget complexity.** New board code: one responsibility per file, and no file over 1200 lines —
    split before adding. `package/` sources are pinned byte-for-byte; change them by re-importing
    with provenance, never in place. No new global state without a recorded owner and lifetime.
    Delete dead workarounds instead of stacking a second patch on an unproven first one.

11. **Clean-room, licensing, secrets.** Do not copy GPL code (the Android `fts_spi` driver) into this
    repository; the touch driver is a clean implementation from the controller protocol. Do not
    commit Apple-derived images, firmware, keys or the per-unit platform seed; use the profile's
    fetch list and pins. Do not commit `local.toml`.

12. **Keep the guard on.** `board.toml` keeps `example = true` until every GAPS item closes. CI may
    flip the flag in a `$RUNNER_TEMP` copy only. Never edit the committed flag to make a build run,
    and never delete a GAPS id without the evidence that closes it.

13. **Multi-agent: one device, isolated trees, independent audit.** Exactly one agent owns the phone
    at a time and is the only one that runs `fastboot` or `adb`; everyone else works in a separate
    worktree and never touches USB. Use a strong model for root-cause analysis, disassembly
    interpretation and final review; use cheaper models for batch builds, documentation and
    mechanical ports. After a large batch, start a fresh session with no stake in the change and
    audit it against raw logs, captured frames and `git diff`; keep fixes whose mechanism is
    demonstrated, revert those justified only by a screenshot or a passing test. An agent's
    self-report is not evidence.

14. **Owner approval for actions outside this repository.** Do not push, open pull requests, publish
    releases, or write to the phone without the owner's explicit approval for that action. Approval
    for one action does not carry to the next.

## Build commands

From the UniXNU fork checkout, with this repository beside it:

```sh
./unixnu defconfig fuxi_ipados27_defconfig -D ../unixnu-fuxi --os 27
./unixnu status --json --os 27
./unixnu build kernel --os 27
```

For the macOS profile, substitute `fuxi_macos_defconfig` and `--os macos-27`. The kernel-less
boot-chain path is gate 1 in `docs/ROADMAP.md`. A test image is started with `fastboot boot` only;
nothing is flashed.

## Session protocol

### Before the first edit

1. Read the files in the table above; identify the `[[area]]` and the GAPS id you are working on.
2. Write the hypothesis in one sentence: "X causes Y; changing Z should make M observable."
3. Name the source of truth for every value you will touch and the measurement that will confirm or
   refute the change.
4. Name the rollback: a power cycle for a RAM boot; nothing else applies.
5. If the only path forward is a rule-2 workaround, stop and record why.

### While working

- Prefer probe → one fix → re-measure over several simultaneous changes.
- Capture for every run: image SHA-256, the revisions in `package.manifest.json`, boot arguments,
  the last completed stage, and the log or photograph.
- Do not edit pinned inputs to make a build pass. If a pin is wrong, re-import and record the new
  hash.
- Use the automation loop instead of manual checking: `scripts/build-boot-chain.py`,
  `scripts/collect-device-facts.sh`, `docs/BRINGUP-CHECKLIST.md`, and the CI `checks` job.

### After the change

- Update the area's `findings`, `limits`, `next_action` and `evidence` in `porting.toml`.
- Update `docs/GAPS.md`, `docs/STATUS.md` and `docs/ROADMAP.md` when a gate moves; append to
  `docs/AUDIT-LOG.md` when a prior claim was wrong.
- Add every new constraint to this file or the dedicated subsystem page.
- Run the repository checks before claiming a change is done:

```sh
python3 ../UniXNU/scripts/porting-record.py check --device .
python3 scripts/check-evidence.py --device . --self-test
python3 scripts/check-evidence.py --device .
python3 scripts/check-workflows.py
```

- Commit only when the owner asks. Never rewrite published evidence or force-push a shared branch.

## Red flags (reject on sight)

- A "temporary" hook that changes system behaviour.
- A magic number with no source beside it.
- A test that passes because it was weakened.
- A screenshot in place of a log.
- A status bumped without an evidence entry.
- `example = false` in the committed `board.toml`.
- A flash "just to check", or a write to a partition whose ownership is not recorded.
- A second workaround stacked on an unproven first one.
- "It works on sheng" used as an argument for a fuxi value.

## Reusable lessons from the K90 port

Verified on the Redmi K90, **not on fuxi**. Each row is a hypothesis to check, never a value to copy.

| K90 lesson | What to do on fuxi |
| --- | --- |
| An unattended loop (boot, unlock, fixed gestures, screenshots, kernel log, frame stats) was the regression base | Build the fuxi equivalent before long debug sessions; `scripts/collect-device-facts.sh` is the starting point |
| Diff the IPSW `dyld_shared_cache` (syscalls, Mach traps, MIG) against the XNU source before committing to a version | Run it on `ipados-27.0.1-24A446` as G1's first task |
| A 1200-line per-file limit kept agent edits reliable | Enforced by rule 10 for new board code |
| Swizzled colours, fixed shaders and hardcoded capacity produced convincing screenshots and real regressions | Rule 2; audit against raw logs and `git diff` |
| GPU hangs were traced to a missing SMMU stream (LPAC SID 1) | Audit every GPU engine SID (main, LPAC, GMU) in fuxi's SMMU map |
| Touch at 120 Hz needed a single reader and 2 ms absolute-deadline polling | Check when `FuxiFtsTouch` is ported to the 27 series |
| `rd=md0` made launchd enter restore mode; boot arguments are ABI, not cosmetics | Never keep `rd=md0`; keep `rootdev=md0` |
| Writing an unowned raw range corrupted Android's userdata | Record GPT/userdata first (G8); rule 9 |
| A writable APFS engine, Preboot Cryptex graft and CHRP NVRAM banks replaced a ramfs layer | Relevant to the storage/persistence gate; not a substitute for G6's verified windows |
| Firmware `ResetSystem` took 5m26s; PSCI `SYSTEM_RESET` took 34s | Candidate for the reset path once the 27 kernel runs |
| ABL `ValidateSlotGuids` and Boot LUN GUID sync caused dual-slot hangs | Only if a flashed dual-slot layout ever becomes a gate |
| Dirty-region copy sync and frequency duty-cycle bugs kept the phone at 74 °C | Check the equivalent paths before power tuning |

## What to send back

For every run: image SHA-256, the source revisions from `package.manifest.json`, the boot arguments,
the last completed stage, and the log or photograph. That is exactly the evidence shape
`porting.toml` needs, and the only thing that can move an area off `planned`.
