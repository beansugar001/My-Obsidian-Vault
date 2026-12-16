
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t U;

static U rom[384], r[32], ram[16384];

static int step_one(U base, U *pc_io, U *t_io, U *w_io, int allow_write, int *illegal_hit) {
    U pc = *pc_io;
    if (pc < base || pc - base >= 1536u || (pc & 3u)) {
        *illegal_hit = 1;
        return -1;
    }
    U x = rom[(pc - base) / 4u];
    if (x == 0xFFFFFFFFu) {
        *illegal_hit = 2;
        return -2;
    }
    U d = (x >> 7) & 31u;
    U a = r[(x >> 15) & 31u];
    U b = r[(x >> 20) & 31u];
    int32_t i = (int32_t)x >> 20;
    U h = (x >> 12) & 7u;
    U n = pc + 4u;
    (*t_io)++;

    switch (x & 127u) {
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
        U store = x & 32u;
        int32_t off = store ? (((int32_t)(x & 0xFE000000u) >> 20) | ((x >> 7) & 31u)) : i;
        U addr = a + (U)off;
        if (h != 2 || (addr & 3u)) { *illegal_hit = 6; return -6; }
        if (store) {
            if (addr < 0x20000000u || addr >= 0x20010000u) { *illegal_hit = 61; return -61; }
            if (!allow_write) { *illegal_hit = 7; return -7; }
            ram[(addr - 0x20000000u) / 4u] = b;
            (*w_io)++;
        } else {
            if (addr >= base && addr - base < 1536u) {
                r[d] = rom[(addr - base) / 4u];
            } else if (addr >= 0x20000000u && addr < 0x20010000u) {
                r[d] = ram[(addr - 0x20000000u) / 4u];
            } else {
                *illegal_hit = 62; return -62;
            }
        }
        break;
    }
    case 0x73:
        if ((U)i == 0xFFFFFC00u && h == 2 && ((x >> 15) & 31u) == 0) r[d] = *t_io;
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
    if (argc < 4) { fprintf(stderr, "Usage: iss_aes <img.bin> <expected_cipher.bin> <rounds>\n"); return 1; }
    FILE *f = fopen(argv[1], "rb");
    if (!f || fread(rom, 4, 384, f) != 384) { fprintf(stderr, "rom read err\n"); return 2; }
    fclose(f);
    static U exp_cipher[4096];
    FILE *fe = fopen(argv[2], "rb");
    if (!fe || fread(exp_cipher, 4, 4096, fe) != 4096) { fprintf(stderr, "exp read err\n"); return 3; }
    fclose(fe);
    U exp_rounds = (U)strtoul(argv[3], NULL, 10);
    U park_off = 0x5F4u;

    U bases[3] = {0x00000000u, 0x00080000u, 0x00100000u};
    for (int bi = 0; bi < 3; bi++) {
        U base = bases[bi];
        memset(r, 0, sizeof(r));
        memset(ram, 0xAA, sizeof(ram));
        r[1] = 0x12345678u;
        U pc = base, t = 0, w = 0;
        int ill = 0, park_cnt = 0;
        while (park_cnt < 120 && t < 400000000u) {
            int in_park = (pc == base + park_off);
            if (in_park) park_cnt++;
            int rc = step_one(base, &pc, &t, &w, park_cnt == 0, &ill);
            if (rc != 0) {
                printf("FAIL base=0x%08X rc=%d ill=%d pc=0x%08X\n", base, rc, ill, pc);
                return 4;
            }
        }
        U *mb = ram + 15360;
        int c_match = 0;
        for (int k = 0; k < 4096; k++) {
            if (ram[4096 + k] == exp_cipher[k]) c_match++;
        }
        int fb_ok = (mb[16] == exp_cipher[0] && mb[17] == exp_cipher[1] &&
                     mb[18] == exp_cipher[2] && mb[19] == exp_cipher[3]);
        int ok = (park_cnt == 120 && mb[0] == 0x41455332u && mb[15] == 0x41455332u &&
                  mb[1] == base && mb[2] == 16384u && mb[3] == exp_rounds && mb[4] == exp_rounds &&
                  mb[5] == exp_cipher[0] && ((mb[7] - mb[6]) == mb[8]) && mb[8] > 0 &&
                  mb[9] == mb[10] && mb[11] == 4u && mb[12] == base + park_off &&
                  mb[13] == 0x12345678u && r[1] == base + park_off &&
                  c_match == 4096 && fb_ok);
        printf("ISS_AES_NORMAL base=0x%08X pass=%d magic=0x%08X rounds=%u delta=%u ra=0x%08X cipher_words=%d/4096 boot_seq=0x%08X res_seq=0x%08X stage=%u start_ra=0x%08X\n",
               base, ok, mb[0], mb[4], mb[8], r[1], c_match, mb[9], mb[10], mb[11], mb[13]);
        if (!ok) return 5;

        if (bi == 0) {
            /* Slip +4, +8, jump-ra perturbation */
            for (int off = 4; off <= 8; off += 4) {
                U spc = base + park_off + (U)off, st = 0, sw = 0;
                int sill = 0, s_ok = 1;
                for (int s = 0; s < 50; s++) {
                    if (step_one(base, &spc, &st, &sw, 0, &sill) != 0 || spc != base + park_off + (U)off) {
                        s_ok = 0; break;
                    }
                }
                printf("ISS_AES_SLIP off=+%d addr=0x%03X safe_loop=%d ill=%d\n", off, park_off + (U)off, s_ok, sill);
                if (!s_ok) return 6;
            }
            /* Restart check */
            U rpc = 0x00080000u, rt = 0, rw = 0;
            int rill = 0;
            for (int s = 0; s < 30; s++) {
                if (step_one(0x00080000u, &rpc, &rt, &rw, 1, &rill) != 0) return 7;
            }
            printf("ISS_AES_RESTART magic=0x%08X mirror=0x%08X boot_seq=0x%08X res_seq=0x%08X seq_diff=%u stage=%u start_ra=0x%08X delta_preserved=%u\n",
                   mb[0], mb[15], mb[9], mb[10], mb[9] - mb[10], mb[11], mb[13], mb[8]);
            if (!(mb[0] == 0 && mb[15] == 0 && mb[9] - mb[10] == 1 && mb[13] == 0x5F4u)) return 8;
        }
    }
    return 0;
}
