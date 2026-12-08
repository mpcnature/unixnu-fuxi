# 2026-12-08 — EL0 ID-register read on fuxi

A read-only EL0 program run on the phone itself (Android 16, KernelSU root not required). It only
executes `mrs`; a trapped register is caught with a SIGILL handler and reported, and nothing traps.

## Build and run

```c
/* ~/tools/idreg/idreg.c */
__asm__ __volatile__("mrs %0, ID_AA64ISAR1_EL1" : "=r"(v));
```

```sh
clang -O1 -o idreg idreg.c
./idreg
```

## Values

| Register | Value |
| --- | --- |
| `ID_AA64ISAR1_EL1` | `0x0010101101211052` |
| `ID_AA64ISAR2_EL1` | `0x0000000000000000` |
| `ID_AA64PFR0_EL1` | `0x0001000000110011` |
| `ID_AA64MMFR0_EL1` | `0x00000111ff000000` |
| `ID_AA64MMFR1_EL1` | `0x0000000000000000` |
| `CTR_EL0` | `0x000000049444c004` |

Decoded from `ID_AA64ISAR1_EL1`:

| Field | Value |
| --- | --- |
| APA (bits 3:0) | `0x2` |
| API (bits 7:4) | `0x5` |
| GPI (bits 19:16) | `0x1` |
| GPA (bits 23:20) | `0x2` |

All four PAC fields are non-zero, which is consistent with `FEAT_PAuth` address and generic keys.
`ID_AA64ISAR2_EL1` is zero, so the APA3/GPA3 encodings are not advertised.

## What this proves, and what it does not

This reads the **guest's EL0 view** on this boot. It shows the PAC fields are exposed, and it matches
`/proc/cpuinfo`'s `paca pacg`. It is not the G3 test:

- the five key registers must be **written** at EL1, which EL0 cannot do;
- `PACIA`/`AUTIA` must not trap at EL1 or EL0;
- `HCR_EL2.APK/API` must leave PAC usable;
- the AMP/`MAX_CPU_CLUSTERS` patch must apply to `xnu-12377`.

The view is also sanitized: `ID_AA64PFR0_EL1` reports EL2/EL3 as 0 and `ID_AA64MMFR0_EL1` reports
PARange 0 (32-bit) while the 17 port's DarwinBoot hand-off page reported PARange 2 (40-bit). Gunyah's
`HCR_EL2.TID3` masking is why the repo treats ID registers as a hint, not the verdict. The full check
is the UniXNU payload probe (`package/El1Probe.c`, docs/P1-ARM64E-PROBE.md).
