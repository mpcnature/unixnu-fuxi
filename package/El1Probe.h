/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* EL1 probe for the arm64e question on fuxi (SM8550).
 *
 * What it answers, in the order that matters:
 *   1. which EL the kernel actually runs at (CurrentEL),
 *   2. what the ID registers say about PAuth (a hint: Gunyah can mask them with HCR_EL2.TID3),
 *   3. whether the five PAC key registers accept writes at EL1 (the verdict: a trap here is the hard
 *      stop, because EL1 cannot clear HCR_EL2.APK),
 *   4. whether PACIA/AUTIA round-trip a pointer on this core.
 *
 * No printing and no allocations: the caller formats. A trapped key write or PAC instruction does not
 * return, so the caller should publish a "before" row (stage, core) first and let the panic or the panel
 * be the record. Compile for the kernel target (see docs/P1-ARM64E-PROBE.md); nothing here is standard C
 * beyond <stdint.h>.
 */
#ifndef FUXI_EL1_PROBE_H
#define FUXI_EL1_PROBE_H
#include <stdint.h>

struct fuxi_el1_probe {
    uint32_t current_el;      /* 1 for EL1, 2 for EL2 */
    uint64_t mpidr;
    uint64_t isar1;           /* ID_AA64ISAR1_EL1 */
    uint64_t isar2;           /* ID_AA64ISAR2_EL1 */
    uint32_t apa, api, gpa, gpi;   /* ISAR1 fields: address/generic PAC, APA/API and GPA/GPI */
    uint32_t apa3, gpa3;           /* ISAR2 fields */
    uint32_t keys_ok;              /* bitmask, one bit per 128-bit key once both halves were written:
                                      1 APIA, 2 APIB, 4 APDA, 8 APDB, 16 APGA */
    uint32_t sctlr_before, sctlr_after;  /* EnIA/EnIB/EnDA/EnDB bits */
    uint64_t pacia_input;
    uint64_t pacia_output;         /* differs from the input when PACIA changed the pointer */
    uint32_t autia_ok;             /* AUTIA restored the original pointer */
    uint32_t ran;                  /* nonzero once the probe completed without trapping */
};

/* Runs the probe on the calling core and fills `out`. Returns 0 when everything executed, -1 when the
 * caller passed no buffer. A trap does not return. */
int fuxi_el1_probe_run(struct fuxi_el1_probe *out);

#endif
