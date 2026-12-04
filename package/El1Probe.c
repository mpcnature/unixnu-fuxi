/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* See El1Probe.h. Freestanding: system registers and nothing else. */

#include "El1Probe.h"

#define READ_SYSREG(name)  ({ uint64_t _v; __asm__ volatile("mrs %0, " #name : "=r"(_v)); _v; })
#define WRITE_SYSREG(name, value) __asm__ volatile("msr " #name ", %0" :: "r"((uint64_t)(value)))
#define ISB() __asm__ volatile("isb" ::: "memory")

/* The PAC key registers are the encoded names, which every clang accepts in inline asm:
 *   APIAKey_EL1 = S3_0_C2_C1_0   APIBKey_EL1 = S3_0_C2_C1_1
 *   APDAKey_EL1 = S3_0_C2_C2_0   APDBKey_EL1 = S3_0_C2_C2_1   APGAKey_EL1 = S3_0_C2_C3_0
 */
#define WRITE_KEY(encoded, value) __asm__ volatile("msr " encoded ", %0" :: "r"((uint64_t)(value)))

/* SCTLR_EL1: EnIA bit 31, EnIB bit 30, EnDA bit 29, EnDB bit 28 (ARMv8.3). PAC instructions are only
 * defined once the relevant bit is set. */
#define SCTLR_PAC_MASK (0xFUL << 28)

static uint32_t field(uint64_t value, int shift)
{
    return (uint32_t)((value >> shift) & 0xF);
}

static int round_trip(uint64_t input, uint64_t *signed_value, uint32_t *ok)
{
    uint64_t value = input;
    __asm__ volatile("paciza %0" : "+r"(value));
    *signed_value = value;
    __asm__ volatile("autiza %0" : "+r"(value));
    *ok = (value == input);
    return 0;
}

int fuxi_el1_probe_run(struct fuxi_el1_probe *out)
{
    uint64_t sctlr;
    unsigned i;

    if (!out) {
        return -1;
    }

    for (i = 0; i < sizeof(*out); i++) {
        ((volatile unsigned char *)out)[i] = 0;
    }

    {
        uint64_t current_el;
        __asm__ volatile("mrs %0, CurrentEL" : "=r"(current_el));
        out->current_el = (uint32_t)(current_el >> 2);
    }
    out->mpidr = READ_SYSREG(midr_el1);
    out->isar1 = READ_SYSREG(id_aa64isar1_el1);
    out->isar2 = READ_SYSREG(id_aa64isar2_el1);

    out->apa = field(out->isar1, 4);    /* ID_AA64ISAR1_EL1.APA */
    out->api = field(out->isar1, 8);    /* .API */
    out->gpa = field(out->isar1, 24);   /* .GPA */
    out->gpi = field(out->isar1, 28);   /* .GPI */
    out->apa3 = field(out->isar2, 12);  /* ID_AA64ISAR2_EL1.APA3 */
    out->gpa3 = field(out->isar2, 16);  /* .GPA3 */

    sctlr = READ_SYSREG(sctlr_el1);
    out->sctlr_before = (uint32_t)((sctlr & SCTLR_PAC_MASK) ? 1 : 0);
    WRITE_SYSREG(sctlr_el1, sctlr | SCTLR_PAC_MASK);
    ISB();
    out->sctlr_after = (uint32_t)((READ_SYSREG(sctlr_el1) & SCTLR_PAC_MASK) ? 1 : 0);

    /* Each PAC key is 128 bits: two 64-bit halves, and the encoded names select the halves, not the keys.
     *   APIAKeyLo/Hi = S3_0_C2_C1_0/1   APIBKeyLo/Hi = S3_0_C2_C1_2/3
     *   APDAKeyLo/Hi = S3_0_C2_C2_0/1   APDBKeyLo/Hi = S3_0_C2_C2_2/3   APGAKeyLo/Hi = S3_0_C2_C3_0/1
     * Each write may trap (HCR_EL2.APK); a trap does not return and the caller's "before" row is the
     * record. The bit for a key is set only after both of its halves were written. */
    WRITE_KEY("s3_0_c2_c1_0", 0x1111111111111111ULL);   /* APIAKeyLo */
    WRITE_KEY("s3_0_c2_c1_1", 0x1111111111111111ULL);   /* APIAKeyHi */
    out->keys_ok |= 1u;
    WRITE_KEY("s3_0_c2_c1_2", 0x2222222222222222ULL);   /* APIBKeyLo */
    WRITE_KEY("s3_0_c2_c1_3", 0x2222222222222222ULL);   /* APIBKeyHi */
    out->keys_ok |= 2u;
    WRITE_KEY("s3_0_c2_c2_0", 0x3333333333333333ULL);   /* APDAKeyLo */
    WRITE_KEY("s3_0_c2_c2_1", 0x3333333333333333ULL);   /* APDAKeyHi */
    out->keys_ok |= 4u;
    WRITE_KEY("s3_0_c2_c2_2", 0x4444444444444444ULL);   /* APDBKeyLo */
    WRITE_KEY("s3_0_c2_c2_3", 0x4444444444444444ULL);   /* APDBKeyHi */
    out->keys_ok |= 8u;
    WRITE_KEY("s3_0_c2_c3_0", 0x5555555555555555ULL);   /* APGAKeyLo */
    WRITE_KEY("s3_0_c2_c3_1", 0x5555555555555555ULL);   /* APGAKeyHi */
    out->keys_ok |= 16u;
    ISB();

    out->pacia_input = 0x0000000100000000ULL;
    round_trip(out->pacia_input, &out->pacia_output, &out->autia_ok);

    out->ran = 1;
    return 0;
}
