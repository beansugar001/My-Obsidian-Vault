
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t U;
typedef int32_t  S;

static U rom[16384];   /* up to 64 KiB */
static U ram[16384];   /* 64 KiB: 0x20000000..0x2000FFFF */
static U r[32];
static U gpio_regs[64];
static U sysctrl_regs[16];
static U gpio_toggles = 0;
static U gpio_last_odr = 0;

static inline U load32(U base, U rom_sz, U addr, int *err) {
    if (addr & 3u) { *err = 101; return 0; }
    if (addr >= base && addr - base < rom_sz) return rom[(addr - base) >> 2];
    if (addr >= 0x20000000u && addr < 0x20010000u) return ram[(addr - 0x20000000u) >> 2];
    if (addr >= 0x40000200u && addr < 0x40000300u) return gpio_regs[(addr - 0x40000200u) >> 2];
    if (addr >= 0x40021800u && addr < 0x40021840u) return sysctrl_regs[(addr - 0x40021800u) >> 2];
    *err = 102;
    return 0;
}

static inline void store32(U addr, U val, int *err) {
    if (addr & 3u) { *err = 103; return; }
    if (addr >= 0x20000000u && addr < 0x20010000u) {
        ram[(addr - 0x20000000u) >> 2] = val;
        return;
    }
    if (addr >= 0x40000200u && addr < 0x40000300u) {
        U idx = (addr - 0x40000200u) >> 2;
        if (idx == 1 && (val & 1u) != (gpio_last_odr & 1u)) {
            gpio_toggles++;
        }
        if (idx == 1) gpio_last_odr = val;
        gpio_regs[idx] = val;
        return;
    }
    if (addr >= 0x40021800u && addr < 0x40021840u) {
        sysctrl_regs[(addr - 0x40021800u) >> 2] = val;
        return;
    }
    *err = 104;
}

static inline uint8_t load8(U base, U rom_sz, U addr, int *err) {
    U w = load32(base, rom_sz, addr & ~3u, err);
    return (uint8_t)((w >> ((addr & 3u) * 8u)) & 0xFFu);
}

static inline uint16_t load16(U base, U rom_sz, U addr, int *err) {
    if (addr & 1u) { *err = 105; return 0; }
    U w = load32(base, rom_sz, addr & ~3u, err);
    return (uint16_t)((w >> ((addr & 2u) * 8u)) & 0xFFFFu);
}

static inline void store8(U addr, uint8_t v, int *err) {
    U a = addr & ~3u;
    if (a < 0x20000000u || a >= 0x20010000u) { *err = 106; return; }
    U sh = (addr & 3u) * 8u;
    U w = ram[(a - 0x20000000u) >> 2];
    w = (w & ~(0xFFu << sh)) | ((U)v << sh);
    ram[(a - 0x20000000u) >> 2] = w;
}

static inline void store16(U addr, uint16_t v, int *err) {
    if (addr & 1u) { *err = 107; return; }
    U a = addr & ~3u;
    if (a < 0x20000000u || a >= 0x20010000u) { *err = 108; return; }
    U sh = (addr & 2u) * 8u;
    U w = ram[(a - 0x20000000u) >> 2];
    w = (w & ~(0xFFFFu << sh)) | ((U)v << sh);
    ram[(a - 0x20000000u) >> 2] = w;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage: iss bin base park_off [dump_addr dump_len dump_out] [init_addr init_bin]\n");
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { fprintf(stderr, "open fail %s\n", argv[1]); return 3; }
    size_t n = fread(rom, 1, sizeof(rom), f);
    fclose(f);
    U rom_sz = (U)n;
    U base = (U)strtoul(argv[2], NULL, 0);
    U park_off = (U)strtoul(argv[3], NULL, 0);

    if (argc >= 9) {
        U init_addr = (U)strtoul(argv[7], NULL, 0);
        FILE *fi = fopen(argv[8], "rb");
        if (!fi) { fprintf(stderr, "open init fail\n"); return 4; }
        size_t ni = fread((uint8_t *)ram + (init_addr - 0x20000000u), 1, 0x10000u - (init_addr - 0x20000000u), fi);
        fclose(fi);
        (void)ni;
    }

    U pc = base;
    U park_pc = base + park_off;
    uint64_t insts = 0;
    uint64_t mem_loads = 0, mem_stores = 0;
    int err = 0;
    r[1] = 0x4C80688Au;

    while (insts < 1500000000ULL) {
        if (pc == park_pc) break;
        if (pc < base || pc - base >= rom_sz || (pc & 3u)) { err = 1; break; }
        U x = rom[(pc - base) >> 2];
        if (x == 0xFFFFFFFFu) { err = 2; break; }
        U op = x & 0x7Fu;
        U d  = (x >> 7) & 31u;
        U f3 = (x >> 12) & 7u;
        U rs1 = (x >> 15) & 31u;
        U rs2 = (x >> 20) & 31u;
        U f7 = (x >> 25) & 0x7Fu;
        U a = r[rs1], b = r[rs2];
        S imm_i = (S)x >> 20;
        U next_pc = pc + 4u;
        insts++;

        switch (op) {
        case 0x2b: if(f7==2){r[d]=b^ram[1024+f3*256+((a>>(8*(f3&3)))&255)];break;} if(!f7 && !f3){r[d]=b+__builtin_popcount(a);break;} if(f7!=1 || f3>3) return 90; r[d]=b+(((a>>(8*f3))&255u)<<2);break;
        case 0x37: r[d] = x & 0xFFFFF000u; break; /* LUI */
        case 0x17: r[d] = pc + (x & 0xFFFFF000u); break; /* AUIPC */
        case 0x6F: { /* JAL */
            S imm = ((x & 0x80000000u) ? (S)0xFFF00000u : 0)
                  | (S)(x & 0x000FF000u)
                  | (S)((x & 0x00100000u) >> 9)
                  | (S)((x & 0x7FE00000u) >> 20);
            r[d] = next_pc;
            next_pc = pc + (U)imm;
            break;
        }
        case 0x67: /* JALR */
            r[d] = next_pc;
            next_pc = (a + (U)imm_i) & ~1u;
            break;
        case 0x63: { /* BRANCH */
            S imm = ((x & 0x80000000u) ? (S)0xFFFFF000u : 0)
                  | (S)((x & 0x80u) << 4)
                  | (S)((x >> 20) & 0x7E0u)
                  | (S)((x >> 7) & 0x1Eu);
            int take = 0;
            if (f3 == 0) take = (a == b);
            else if (f3 == 1) take = (a != b);
            else if (f3 == 4) take = ((S)a < (S)b);
            else if (f3 == 5) take = ((S)a >= (S)b);
            else if (f3 == 6) take = (a < b);
            else if (f3 == 7) take = (a >= b);
            else err = 3;
            if (take) next_pc = pc + (U)imm;
            break;
        }
        case 0x03: { /* LOAD */
            U addr = a + (U)imm_i;
            mem_loads++;
            if (f3 == 0) r[d] = (U)(S)(int8_t)load8(base, rom_sz, addr, &err);
            else if (f3 == 1) r[d] = (U)(S)(int16_t)load16(base, rom_sz, addr, &err);
            else if (f3 == 2) r[d] = load32(base, rom_sz, addr, &err);
            else if (f3 == 4) r[d] = (U)load8(base, rom_sz, addr, &err);
            else if (f3 == 5) r[d] = (U)load16(base, rom_sz, addr, &err);
            else err = 4;
            break;
        }
        case 0x23: { /* STORE */
            S imm = ((S)(x & 0xFE000000u) >> 20) | (S)((x >> 7) & 31u);
            U addr = a + (U)imm;
            mem_stores++;
            if (f3 == 0) store8(addr, (uint8_t)b, &err);
            else if (f3 == 1) store16(addr, (uint16_t)b, &err);
            else if (f3 == 2) store32(addr, b, &err);
            else err = 5;
            break;
        }
        case 0x13: { /* OP-IMM */
            U sh = (x >> 20) & 31u;
            if (f3 == 0) r[d] = a + (U)imm_i;
            else if (f3 == 1) r[d] = a << sh;
            else if (f3 == 2) r[d] = ((S)a < imm_i) ? 1u : 0u;
            else if (f3 == 3) r[d] = (a < (U)imm_i) ? 1u : 0u;
            else if (f3 == 4) r[d] = a ^ (U)imm_i;
            else if (f3 == 5) r[d] = (f7 == 0x20) ? (U)((S)a >> sh) : (a >> sh);
            else if (f3 == 6) r[d] = a | (U)imm_i;
            else if (f3 == 7) r[d] = a & (U)imm_i;
            break;
        }
        case 0x33: { /* OP / M-ext */
            if (f7 == 1) {
                if (f3 == 0) r[d] = a * b;
                else if (f3 == 1) r[d] = (U)(((int64_t)(S)a * (int64_t)(S)b) >> 32);
                else if (f3 == 2) r[d] = (U)(((int64_t)(S)a * (uint64_t)b) >> 32);
                else if (f3 == 3) r[d] = (U)(((uint64_t)a * (uint64_t)b) >> 32);
                else if (f3 == 4) r[d] = (b == 0) ? 0xFFFFFFFFu : ((a == 0x80000000u && b == 0xFFFFFFFFu) ? a : (U)((S)a / (S)b));
                else if (f3 == 5) r[d] = (b == 0) ? 0xFFFFFFFFu : (a / b);
                else if (f3 == 6) r[d] = (b == 0) ? a : ((a == 0x80000000u && b == 0xFFFFFFFFu) ? 0u : (U)((S)a % (S)b));
                else if (f3 == 7) r[d] = (b == 0) ? a : (a % b);
            } else {
                U sh = b & 31u;
                if (f3 == 0) r[d] = (f7 == 0x20) ? (a - b) : (a + b);
                else if (f3 == 1) r[d] = a << sh;
                else if (f3 == 2) r[d] = ((S)a < (S)b) ? 1u : 0u;
                else if (f3 == 3) r[d] = (a < b) ? 1u : 0u;
                else if (f3 == 4) r[d] = a ^ b;
                else if (f3 == 5) r[d] = (f7 == 0x20) ? (U)((S)a >> sh) : (a >> sh);
                else if (f3 == 6) r[d] = a | b;
                else if (f3 == 7) r[d] = a & b;
            }
            break;
        }
        case 0x73: { /* SYSTEM / CSR */
            U csr = (x >> 20) & 0xFFFu;
            if (f3 == 2 && rs1 == 0) {
                if (csr == 0xC00 || csr == 0xC02) r[d] = (U)(insts & 0xFFFFFFFFULL);
                else if (csr == 0xC80 || csr == 0xC82) r[d] = (U)(insts >> 32);
                else err = 6;
            } else if (f3 == 0) {
                err = 7;
            } else {
                err = 8;
            }
            break;
        }
        case 0x0F: /* FENCE */
            break;
        default:
            err = 9;
            break;
        }
        r[0] = 0;
        if (err) break;
        pc = next_pc;
    }

    printf("ISS_STATUS err=%d pc=0x%08X insts=%llu loads=%llu stores=%llu gpio_toggles=%u\n",
           err, pc, (unsigned long long)insts, (unsigned long long)mem_loads, (unsigned long long)mem_stores, gpio_toggles);
    /* Print mailbox 0x2000F000 (32 words) */
    U mb_idx = (0x2000F000u - 0x20000000u) >> 2;
    for (int i = 0; i < 32; ++i) {
        printf("MB[%d]=0x%08X\n", i, ram[mb_idx + i]);
    }
    /* Also print extended buffer 0x2000F100 (32 words) */
    U ex_idx = (0x2000F100u - 0x20000000u) >> 2;
    for (int i = 0; i < 32; ++i) {
        printf("EX[%d]=0x%08X\n", i, ram[ex_idx + i]);
    }
    if (argc >= 7 && strcmp(argv[6], "-") != 0) {
        U daddr = (U)strtoul(argv[4], NULL, 0);
        U dlen  = (U)strtoul(argv[5], NULL, 0);
        FILE *fo = fopen(argv[6], "wb");
        if (fo) {
            fwrite((uint8_t *)ram + (daddr - 0x20000000u), 1, dlen, fo);
            fclose(fo);
        }
    }
    return err ? 1 : 0;
}
