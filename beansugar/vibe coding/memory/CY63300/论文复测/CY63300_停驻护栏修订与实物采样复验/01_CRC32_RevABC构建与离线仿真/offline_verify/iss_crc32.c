
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t U;

static U rom[128], r[32], ram[16384];

static int step_one(U base, U *pc_io, U *t_io, U *w_io, int allow_write, int *illegal_hit) {
    U pc = *pc_io;
    if (pc < base || pc - base >= 512 || (pc & 3)) {
        *illegal_hit = 1;
        return -1;
    }
    U x = rom[(pc - base) / 4];
    if (x == 0xFFFFFFFFu) {
        *illegal_hit = 2; /* Hit erased Flash 0xFFFFFFFF! */
        return -2;
    }
    U d = (x >> 7) & 31;
    U a = r[(x >> 15) & 31];
    U b = r[(x >> 20) & 31];
    int32_t i = (int32_t)x >> 20;
    U h = (x >> 12) & 7;
    U n = pc + 4;
    (*t_io)++;

    switch (x & 127) {
    case 0x17: r[d] = pc + (x & ~4095u); break;
    case 0x37: r[d] = x & ~4095u; break;
    case 0x13:
        if (h == 0) r[d] = a + (U)i;
        else if (h == 1) r[d] = a << (i & 31);
        else if (h == 4) r[d] = a ^ (U)i;
        else if (h == 5) r[d] = a >> (i & 31);
        else if (h == 7) r[d] = a & (U)i;
        else { *illegal_hit = 3; return -3; }
        break;
    case 0x33:
        if (h == 0) r[d] = (x >> 30) ? (a - b) : (a + b);
        else if (h == 4) r[d] = a ^ b;
        else { *illegal_hit = 4; return -4; }
        break;
    case 0x63: {
        int32_t imm = (int32_t)((x & 0x80000000u) ? 0xFFFFF000u : 0u)
                    | ((x & 0x80u) << 4) | ((x >> 20) & 0x7E0u) | ((x >> 7) & 0x1Eu);
        if ((h == 0 && a == b) || (h == 1 && a != b)) n = pc + (U)imm;
        else if (h > 1) { *illegal_hit = 5; return -5; }
        break;
    }
    case 0x03:
    case 0x23: {
        U store = x & 32;
        int32_t off = store ? (((int32_t)(x & 0xFE000000u) >> 20) | ((x >> 7) & 31u)) : i;
        U addr = a + (U)off;
        if (h != 2 || (addr & 3) || addr < 0x20000000u || addr >= 0x20010000u) {
            *illegal_hit = 6; return -6;
        }
        U m = (addr - 0x20000000u) / 4;
        if (store) {
            if (!allow_write) { *illegal_hit = 7; return -7; }
            ram[m] = b;
            (*w_io)++;
        } else {
            r[d] = ram[m];
        }
        break;
    }
    case 0x73:
        if ((U)i == 0xFFFFFC00u && h == 2 && ((x >> 15) & 31) == 0) r[d] = *t_io;
        else { *illegal_hit = 8; return -8; }
        break;
    case 0x6F: {
        int32_t jimm = (int32_t)((x & 0x80000000u) ? 0xFFF00000u : 0u)
                     | (x & 0x000FF000u) | ((x & 0x00100000u) >> 9) | ((x & 0x7FE00000u) >> 20);
        r[d] = n;
        n = pc + (U)jimm;
        break;
    }
    default:
        *illegal_hit = 9;
        return -9;
    }
    r[0] = 0;
    *pc_io = n;
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "Usage: iss <page.bin> <park_hex> <is_revc>\n"); return 1; }
    FILE *f = fopen(argv[1], "rb");
    if (!f || fread(rom, 4, 128, f) != 128) { fprintf(stderr, "read err\n"); return 2; }
    fclose(f);
    U park_off = (U)strtoul(argv[2], NULL, 16);
    int is_revc = atoi(argv[3]);

    U bases[3] = {0x00000000u, 0x00080000u, 0x00100000u};
    for (int bi = 0; bi < 3; bi++) {
        U base = bases[bi];
        memset(r, 0, sizeof(r));
        memset(ram, 0xAA, sizeof(ram));
        U pc = base, t = 0, w = 0;
        int ill = 0, park_cnt = 0;
        while (park_cnt < 120 && t < 200000000u) {
            int in_park = (pc == base + park_off);
            if (in_park) park_cnt++;
            int rc = step_one(base, &pc, &t, &w, park_cnt == 0, &ill);
            if (rc != 0) {
                printf("FAIL base=0x%08X rc=%d ill=%d pc=0x%08X\n", base, rc, ill, pc);
                return 3;
            }
        }
        U *mb = ram + 15360;
        U exp_magic = is_revc ? 0x43524332u : 0x43524331u;
        int ok = (park_cnt == 120 && mb[0] == exp_magic && mb[1] == base &&
                  mb[2] == 32768u && mb[3] == 250u && mb[4] == 250u &&
                  mb[5] == 0xA45CBD14u && ((mb[7] - mb[6]) == mb[8]) && r[1] == base + park_off);
        if (is_revc) {
            ok = ok && (mb[9] == mb[10]) && (mb[11] == 4u) && (mb[12] == base + park_off) && (mb[15] == exp_magic);
        }
        printf("ISS_NORMAL base=0x%08X pass=%d magic=0x%08X crc=0x%08X delta=%u ra=0x%08X writes=%u",
               base, ok, mb[0], mb[5], mb[8], r[1], w);
        if (is_revc) printf(" boot_seq=0x%08X res_seq=0x%08X stage=%u park_addr=0x%08X", mb[9], mb[10], mb[11], mb[12]);
        printf("\n");
        if (!ok) return 4;

        /* Perturbation tests on base=0 */
        if (bi == 0) {
            /* Test P1: slip to park+4 */
            for (int off = 4; off <= 8; off += 4) {
                U ppc = base + park_off + (U)off;
                U pt = t, pw = w;
                int pill = 0, stuck = 1;
                for (int k = 0; k < 20; k++) {
                    int rc = step_one(base, &ppc, &pt, &pw, 0, &pill);
                    if (rc != 0) { stuck = 0; break; }
                    if (ppc != base + park_off + (U)off) { stuck = 0; break; }
                }
                printf("ISS_SLIP off=+%d addr=0x%03X safe_loop=%d ill=%d\n", off, park_off + (U)off, stuck, pill);
            }
            /* Test P2: jump to ra */
            {
                U ppc = r[1], pt = t, pw = w;
                int pill = 0, stuck = 1;
                for (int k = 0; k < 20; k++) {
                    int rc = step_one(base, &ppc, &pt, &pw, 0, &pill);
                    if (rc != 0 || ppc != base + park_off) { stuck = 0; break; }
                }
                printf("ISS_JUMP_RA target=0x%08X safe_loop=%d ill=%d\n", r[1], stuck, pill);
            }
            /* Test P3: simulated warm restart to _start keeping SRAM intact, halt after 50 instructions */
            {
                U ppc = base, pt = 0, pw = 0;
                int pill = 0;
                for (int k = 0; k < 50; k++) {
                    int rc = step_one(base, &ppc, &pt, &pw, 1, &pill);
                    if (rc != 0) break;
                }
                printf("ISS_RESTART magic=0x%08X crc_preserved=0x%08X delta_preserved=%u", mb[0], mb[5], mb[8]);
                if (is_revc) printf(" boot_seq=0x%08X res_seq=0x%08X seq_diff=%u stage=%u", mb[9], mb[10], mb[9] - mb[10], mb[11]);
                printf("\n");
            }
        }
    }
    return 0;
}
