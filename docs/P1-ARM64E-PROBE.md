# The EL1 probe: wiring and what its failure means

`package/El1Probe.c` + `El1Probe.h` answer the four arm64e questions from [`P1-ARM64E.md`](P1-ARM64E.md)
in one kernel-side call. It prints nothing and allocates nothing; the caller formats, because a trapped
key write does not return.

## What it does, in order

| Step | Code | Reading of the result |
| --- | --- | --- |
| EL | `mrs CurrentEL` | `1` = the payload really is at EL1, which is what arm64e needs |
| ID registers | `id_aa64isar1_el1`, `id_aa64isar2_el1` → APA/API/GPA/GPI, APA3/GPA3 | **hint only**: Gunyah can mask these with `HCR_EL2.TID3` ([LKML](https://lkml.indiana.edu/hypermail/linux/kernel/2512.0/07950.html)) |
| SCTLR | set `EnIA/EnIB/EnDA/EnDB`, read back | PAC instructions are only defined once these are set |
| Key registers | write `APIAKey`, `APIBKey`, `APDAKey`, `APDBKey`, `APGAKey` | **the verdict**: a trap here is the hard stop, because EL1 cannot clear `HCR_EL2.APK` |
| PAC instructions | `paciza` then `autiza` on a pointer | `pacia_output != pacia_input` and `autia_ok` = the core signs and authenticates |

A trap on the key write or on `paciza` becomes a kernel fault. That is not a crash to debug — it **is**
the answer, and it is why the caller must publish a "before" row (core, step) first.

## Wiring it in (for whoever has the kernel tree)

1. Compile it as part of the board package, the way the touch probe's archive is built
   (`scripts/build-fuxi-touch.py` is the model): a board script that compiles `package/El1Probe.c` against
   the kernel's compile record and produces `build/fuxi-el1probe/libFuxiEl1Probe.a`.
2. Link it: add it to `CONFIG_XNU_EXTRA_LD_ARCHIVES` in `configs/fuxi_ipados27_defconfig` next to the touch
   archive.
3. Call it from the board's existing early probe path — the same place `native_touch_probe()` is called
   from `bsd_init` (`patches/xnu/fuxi-touch-probe.patch` in the 17 port). Print the struct as rows
   (`EL`, `ISAR1`, `ISAR2`, `keys`, `PACIA in/out`, `AUTIA`, `mpidr`) through the panic screen, exactly
   like the touch report, so the values survive with no console.

## Status

**Compiles.** Clang was found on this host inside Visual Studio 2022
(`VC\Tools\Llvm\x64\bin\clang.exe`, version 19.1.5), so the probe is cross-compiled for the kernel target:

```sh
clang --target=aarch64-none-elf -march=armv8.3-a -ffreestanding -nostdlib -fno-builtin \
      -mgeneral-regs-only -std=gnu11 -Wall -Wextra -Werror -I package -c package/El1Probe.c -o El1Probe.o
# exit 0, 1648 bytes
```

The disassembly confirms the instructions actually emitted (`llvm-objdump -d`):

```
msr APIAKeyLo_EL1 / APIAKeyHi_EL1      msr APIBKeyLo_EL1 / APIBKeyHi_EL1
msr APDAKeyLo_EL1 / APDAKeyHi_EL1      msr APDBKeyLo_EL1 / APDBKeyHi_EL1
msr APGAKeyLo_EL1 / APGAKeyHi_EL1      paciza x8      autiza x8
mrs  CurrentEL / MIDR_EL1 / ID_AA64ISAR1_EL1 / ID_AA64ISAR2_EL1 / SCTLR_EL1
```

Compiling caught a real bug that reading the source would not have: `s3_0_c2_c1_0` and `_1` are the **Lo
and Hi halves of one 128-bit key** (APIAKey), not two different keys. The first version wrote three keys
and labelled them five. It now writes all ten halves and sets one bit per complete key.

Still not verified, and only the device can:

- whether the writes **trap** (`HCR_EL2.APK`) — the actual verdict;
- whether `paciza`/`autiza` round-trip on each core;
- whether the payload really runs at EL1 under (or without) Gunyah.

Wiring caveat that remains: it must not run before the MMU/exception vectors are usable — a trap then
hangs silently instead of producing a readable panic. Call it where the touch probe is called.

## Why this order and not "read the ID registers first"

Because a zero in `ID_AA64ISAR1_EL1` is compatible with working PAC on a Gunyah-hosted system, and because
the failure that actually blocks arm64e is a trap, which only a write reveals. Reading the IDs is still
worth doing: if they are masked, that is itself a finding about the hypervisor and it belongs in the
record next to the trap test.
