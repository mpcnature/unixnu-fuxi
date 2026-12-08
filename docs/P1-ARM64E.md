# P1: the arm64e question, before anything else

The 27 generation is arm64e only. If this phone cannot run arm64e, the rest of the port is wasted work —
so this comes before the build, before the drivers, before iOS 27 vs iPadOS 27.

Four checks, in increasing cost:

| # | Check | Where it runs | What it proves |
| --- | --- | --- | --- |
| 1 | `ID_AA64ISAR1_EL1` APA/API and GPA/GPI, or `ID_AA64ISAR2_EL1` APA3/GPA3 nonzero | EL1 (payload or kernel module) | the CPU implements pointer authentication with both key classes — **or** that the hypervisor masked the ID registers (see below) |
| 2 | write `APIAKey`, `APIBKey`, `APDAKey`, `APDBKey`, `APGAKey` at EL1 without trapping | EL1 | the hypervisor leaves the key registers usable — **this is the verdict** |
| 3 | `PACIA` changes a pointer, `AUTIA` restores it, on every core, at EL1 and EL0 | EL1/EL0 | PAC is not trapped and the algorithm is consistent |
| 4 | `HCR_EL2.APK` and `HCR_EL2.API` clear | EL2 view | the hypervisor does not disable PAC for EL1 |

Check 4 is read from the hypervisor side; on a retail phone that usually means the first UniXNU payload
reports it. Checks 1-3 can be done by a payload too, which is why they arrive together.

## What is already known, and what is not

sheng — the same SM8550 — settles the SoC-level question in its published record
(`UniXNU-sheng` @ `c8f92b2`, `arm64e-os` area):

- "SM8550 CPUs implement FEAT_PAuth; signatures are created on the device, so the PAC algorithm need not
  match Apple's."
- a PAC check is **recorded on the boot core**; its stated limit is "only the boot core has a recorded PAC
  check; the other seven cores are unmeasured".
- macOS 27.3 build `26C5035r` **booted and logged into the admin account**, i.e. an arm64e userland ran on
  this SoC.

So the open question is not "can SM8550 do PAC" — it can, and it has been done on the same SoC with the
same Qualcomm hypervisor stack. The open questions are narrower:

1. do **all eight** fuxi cores pass the key-write and PACIA/AUTIA test (sheng measured one);
2. does fuxi's `fastboot boot` path reach EL1 in the same state (sheng's record says the arm64e boot needs
   its own fileset prelink, which is a different problem);
3. fuxi's ABL quirks change the image, not the EL — but that still has to be shown, not assumed.

## The hypervisor caveat, and why it does not block this

SM8550 is built from Armv9 cores (Cortex-X3, A715, A710, A510), so pointer authentication exists in
silicon; "the CPU cannot do PAC" is not a realistic failure. The documented oddity is Qualcomm's
hypervisor. In December 2025 a Qualcomm engineer described it on LKML for QCS8300:

- under **Gunyah** (Qualcomm's type-1 hypervisor) Linux at EL1 sees PAuth **hidden via `HCR_EL2.TID3`**,
  i.e. the `ID_AA64ISAR*` registers read as if the feature were absent;
- the same chip reports PAuth on some cores and not others, which breaks Linux's late-CPU feature check;
- the workaround is the `arm64.nopauth` command line.

Source: [Alternative to arm64.nopauth cmdline for disabling Pointer Authentication](https://lkml.indiana.edu/hypermail/linux/kernel/2512.0/07950.html).

Three consequences for this port:

1. **A zero `ID_AA64ISAR1_EL1` on fuxi proves nothing.** The ID registers can be masked while the keys and
   the instructions still work. Check 1 is therefore a hint, not a verdict.
2. **The verdict is the trap test.** If writing `APIAKey` faults, the hypervisor traps key access
   (`HCR_EL2.APK`) and PAC is unusable at EL1 — no UniXNU workaround exists, because EL1 cannot clear
   EL2 bits. If the write succeeds and `PACIA`/`AUTIA` round-trip, arm64e can work even with the ID bits
   masked, since the enable bits (`SCTLR_EL1.EnIA`, …) and the instructions do not depend on the ID
   registers.
3. **The payload path may not run under Gunyah at all.** `fastboot boot` is not the normal Android boot;
   whether the hypervisor is resident depends on the ABL path. That is exactly what the first payload
   measures: the reported `CurrentEL` and the trap behaviour come from the same run.

So the experiment order is: write the keys (check 2) **before** believing check 1, and treat a trapped
write as the hard stop.

## What can be answered today, from Android, with no root

```sh
scripts/collect-device-facts.sh            # while booted in Android
scripts/collect-device-facts.sh --fastboot # while in the bootloader
```

It writes `device-facts.txt` and `device-facts-fastboot.txt`. What to read in them:

- `ro.boot.flash.locked` and `fastboot getvar unlocked` — the bootloader state. The owner says it is
  unlocked; this confirms which slot and whether verity is still enforcing.
- `Features` in `/proc/cpuinfo` — Linux sets `paca` and `pacg` when the CPU advertises address and generic
  PAC. **Presence is encouraging, absence is not proof**: Android kernels can mask the bit, so it is a
  cheap first signal, not check 1.
- `/proc/iomem` — G2's memory map. It needs root; without root, the fallback is the stock device tree from
  Xiaomi's kernel source for `fuxi` (see below).
- `/dev/block/by-name` — the partition table names, which the userdata and modem work needs.

## The memory map without root

Xiaomi publishes the kernel source for this device. The memory facts live in
`arch/arm64/boot/dts/vendor/qcom/fuxi.dts` and its `sm8550.dtsi` include: `/memory`,
`/reserved-memory` (including the modem, ADSP, IPA and splash regions) and the UFS node. Dropping that
tree into the workspace lets the same numbers be read without a rooted phone:

```sh
scripts/window-candidates.py <extracted-memory-lines> --base 80000000 --expect-gib 12 --min-gib 4
```

The `[root]`/`[payload.adt]` values that come out of this replace the placeholders in `board.toml` and
`dts/fuxi.dts` ([`MEMORY-FUXI.md`](MEMORY-FUXI.md)).

## What still needs a build

Checks 1-4 as EL1 code. The cheapest route is a UniXNU payload that runs before anything else and prints
the five `ID_AA64ISAR*`/key-register results on the panel or over USB. That payload is a normal `build`
output, so it needs either a macOS host or the CI job in [`CI.md`](CI.md) — which is why the order is
"collect facts, then build the probe", not the reverse.

## Recording it

The results go into `porting.toml`'s `arm64e-os` area, which stays `planned` until they exist. A pasted
log is not evidence until it is committed with the revision that produced it; that is what
`scripts/check-evidence.py` enforces.

## The 2026-12-08 EL0 read

A read-only EL0 program on the phone (Android 16 OS3.0.310.0.WMCCNXM) read the ID registers without
trapping: `ID_AA64ISAR1_EL1 = 0x0010101101211052` (APA 2, API 5, GPI 1, GPA 2) and
`ID_AA64ISAR2_EL1 = 0`. All four PAC fields are non-zero, matching `/proc/cpuinfo`'s `paca pacg`.

This is a **hint, not check 1**: the guest's view is sanitized (`PFR0` EL2/EL3 = 0, `MMFR0` PARange =
0 while DarwinBoot reported PARange 2), and the key-register writes and PACIA/AUTIA still need EL1.
Evidence: [`../evidence/2026-12-08-fuxi-el0-idregs.md`](../evidence/2026-12-08-fuxi-el0-idregs.md).
