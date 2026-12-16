"""Task 2 & 3 (VIII-04 & VIII-05): Standard Blowfish (16-round, 18 P, 4x256 S) Enc/Dec Offline Reference, Sweeps, and Merged RevC Candidate."""

import json
import pathlib
import re
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import common_rv32im_tools as T

OUT = T.WORK / "blowfish"
OUT.mkdir(parents=True, exist_ok=True)
F_REAL_HZ = 1082649.80
BF_PI_HEADER = pathlib.Path(r"D:\project\RISCV-63300\_analysis\new_test_suite\s1_mibench\bf_pi_const.h")


def load_bf_pi_constants():
    txt = BF_PI_HEADER.read_text(encoding="utf-8")
    vals = [int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]{8}", txt)]
    assert len(vals) == 18 + 4 * 256, f"Expected 1042 pi words, got {len(vals)}"
    assert all(v != 0xFFFFFFFF for v in vals), "Found 0xFFFFFFFF in bf_pi_const!"
    P = vals[:18]
    S = [vals[18 + i * 256 : 18 + (i + 1) * 256] for i in range(4)]
    return P, S, vals


BF_INIT_P, BF_INIT_S, BF_INIT_ALL = load_bf_pi_constants()


class BlowfishRef:
    """Independent pure-Python standard Bruce Schneier Blowfish (64-bit block, 16 rounds, 18 P, 4x256 S)."""

    def __init__(self, key_bytes: bytes):
        self.P = list(BF_INIT_P)
        self.S = [list(row) for row in BF_INIT_S]
        n = len(key_bytes)
        idx = 0
        for i in range(18):
            w = 0
            for _ in range(4):
                w = ((w << 8) | key_bytes[idx]) & 0xFFFFFFFF
                idx = (idx + 1) % n
            self.P[i] ^= w
        l, r = 0, 0
        for i in range(0, 18, 2):
            l, r = self.encrypt_block(l, r)
            self.P[i], self.P[i + 1] = l, r
        for s_i in range(4):
            for j in range(0, 256, 2):
                l, r = self.encrypt_block(l, r)
                self.S[s_i][j], self.S[s_i][j + 1] = l, r

    def _F(self, x: int) -> int:
        a = (x >> 24) & 0xFF
        b = (x >> 16) & 0xFF
        c = (x >> 8) & 0xFF
        d = x & 0xFF
        y = (self.S[0][a] + self.S[1][b]) & 0xFFFFFFFF
        y ^= self.S[2][c]
        y = (y + self.S[3][d]) & 0xFFFFFFFF
        return y

    def encrypt_block(self, l: int, r: int):
        P = self.P
        for i in range(16):
            l ^= P[i]
            r ^= self._F(l)
            l, r = r, l
        l, r = r, l
        r ^= P[16]
        l ^= P[17]
        return l & 0xFFFFFFFF, r & 0xFFFFFFFF

    def decrypt_block(self, l: int, r: int):
        P = self.P
        for i in range(17, 1, -1):
            l ^= P[i]
            r ^= self._F(l)
            l, r = r, l
        l, r = r, l
        r ^= P[1]
        l ^= P[0]
        return l & 0xFFFFFFFF, r & 0xFFFFFFFF


def verify_official_kats():
    kats = [
        (b"abcdefghijklmnopqrstuvwxyz", (0x424C4F57, 0x46495348), (0x324ED0FE, 0xF413A203)),
        (bytes.fromhex("0000000000000000"), (0x00000000, 0x00000000), (0x4EF99745, 0x6198DD78)),
        (bytes.fromhex("ffffffffffffffff"), (0xFFFFFFFF, 0xFFFFFFFF), (0x51866FD5, 0xB85ECB8A)),
        (bytes.fromhex("0123456789abcdef"), (0x11111111, 0x11111111), (0x61F9C380, 0x2281B096)),
    ]
    out = []
    for k, pt, exp_ct in kats:
        bf = BlowfishRef(k)
        ct = bf.encrypt_block(*pt)
        rt = bf.decrypt_block(*ct)
        assert ct == exp_ct, f"KAT enc fail: {ct} != {exp_ct}"
        assert rt == pt, f"KAT dec fail: {rt} != {pt}"
        out.append({"key_hex": k.hex(), "pt": [hex(pt[0]), hex(pt[1])], "ct": [hex(ct[0]), hex(ct[1])], "pass": True})
    return out


def gen_prod_input_words(n_words: int):
    return [(0x13572468 ^ ((i * 0x01020304) & 0xFFFFFFFF)) for i in range(n_words)]


# Fast C host helper to compute exact 120-round 16 KiB reference in <10 ms (cross-checked against Python BlowfishRef!)
HOST_BF_REF_C = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct { uint32_t P[18]; uint32_t S[4][256]; } BF_KEY;
#include "bf_pi_const.h"

static inline uint32_t F(const BF_KEY *k, uint32_t x) {
    return (((k->S[0][(x>>24)&255] + k->S[1][(x>>16)&255]) ^ k->S[2][(x>>8)&255]) + k->S[3][x&255]);
}
static void enc1(const BF_KEY *k, uint32_t *lp, uint32_t *rp) {
    uint32_t l = *lp, r = *rp;
    for (int i = 0; i < 16; ++i) { l ^= k->P[i]; r ^= F(k, l); uint32_t t = l; l = r; r = t; }
    uint32_t t = l; l = r; r = t;
    *lp = l ^ k->P[17]; *rp = r ^ k->P[16];
}
static void dec1(const BF_KEY *k, uint32_t *lp, uint32_t *rp) {
    uint32_t l = *lp, r = *rp;
    for (int i = 17; i > 1; --i) { l ^= k->P[i]; r ^= F(k, l); uint32_t t = l; l = r; r = t; }
    uint32_t t = l; l = r; r = t;
    *lp = l ^ k->P[0]; *rp = r ^ k->P[1];
}
int main(int argc, char **argv) {
    BF_KEY k;
    memcpy(&k, &bf_init, sizeof(BF_KEY));
    const char *key = "abcdefghijklmnopqrstuvwxyz";
    int n = 26, idx = 0;
    for (int i = 0; i < 18; ++i) {
        uint32_t w = 0;
        for (int j = 0; j < 4; ++j) { w = (w << 8) | (uint8_t)key[idx]; idx = (idx + 1) % n; }
        k.P[i] ^= w;
    }
    uint32_t l = 0, r = 0;
    for (int i = 0; i < 18; i += 2) { enc1(&k, &l, &r); k.P[i] = l; k.P[i+1] = r; }
    for (int s = 0; s < 4; ++s)
        for (int j = 0; j < 256; j += 2) { enc1(&k, &l, &r); k.S[s][j] = l; k.S[s][j+1] = r; }

    static uint32_t buf[4096];
    for (uint32_t i = 0; i < 4096; ++i) buf[i] = 0x13572468u ^ (i * 0x01020304u);
    FILE *fi = fopen(argv[1], "wb"); fwrite(buf, 4, 4096, fi); fclose(fi);
    for (int rd = 0; rd < 120; ++rd)
        for (int b = 0; b < 2048; ++b) enc1(&k, &buf[2*b], &buf[2*b+1]);
    FILE *fe = fopen(argv[2], "wb"); fwrite(buf, 4, 4096, fe); fclose(fe);
    for (int rd = 0; rd < 120; ++rd)
        for (int b = 0; b < 2048; ++b) dec1(&k, &buf[2*b], &buf[2*b+1]);
    FILE *fd = fopen(argv[3], "wb"); fwrite(buf, 4, 4096, fd); fclose(fd);
    return 0;
}
"""

BF_OPT_C = r"""
#include <stdint.h>
void *memcpy(void *dst, const void *src, unsigned n) {
    uint8_t *d = (uint8_t *)dst; const uint8_t *s = (const uint8_t *)src;
    for (unsigned i = 0; i < n; ++i) d[i] = s[i];
    return dst;
}
typedef struct { uint32_t P[18]; uint32_t S[4][256]; } BF_KEY;
#include "bf_pi_const.h"

static inline uint32_t rdcycle(void) { uint32_t v; asm volatile("rdcycle %0" : "=r"(v)); return v; }

static volatile uint32_t *const MB = (volatile uint32_t *)0x2000F000u;
static volatile uint32_t *const EX = (volatile uint32_t *)0x2000F100u;

static BF_KEY g_key;
static uint32_t g_buf[32]; /* 16 blocks = 128 B */

static inline uint32_t bf_F(const BF_KEY *k, uint32_t x) {
    return (((k->S[0][(x >> 24) & 0xFFu] + k->S[1][(x >> 16) & 0xFFu]) ^
              k->S[2][(x >> 8) & 0xFFu]) + k->S[3][x & 0xFFu]);
}

__attribute__((noinline))
static void enc_rolled(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b], r = buf[2*b+1];
        for (uint32_t i = 0; i < 16u; ++i) { l ^= k->P[i]; r ^= bf_F(k, l); uint32_t t = l; l = r; r = t; }
        uint32_t t = l; l = r; r = t;
        buf[2*b] = l ^ k->P[17]; buf[2*b+1] = r ^ k->P[16];
    }
}

__attribute__((noinline))
static void dec_rolled(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b], r = buf[2*b+1];
        for (uint32_t i = 17u; i > 1u; --i) { l ^= k->P[i]; r ^= bf_F(k, l); uint32_t t = l; l = r; r = t; }
        uint32_t t = l; l = r; r = t;
        buf[2*b] = l ^ k->P[0]; buf[2*b+1] = r ^ k->P[1];
    }
}

__attribute__((noinline))
static void enc_pair(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b] ^ p[0], r = buf[2*b+1];
        for (uint32_t i = 1u; i < 16u; i += 2u) {
            r ^= (((s0[(l>>24)&255] + s1[(l>>16)&255]) ^ s2[(l>>8)&255]) + s3[l&255]) ^ p[i];
            l ^= (((s0[(r>>24)&255] + s1[(r>>16)&255]) ^ s2[(r>>8)&255]) + s3[r&255]) ^ p[i+1];
        }
        buf[2*b] = r ^ p[17]; buf[2*b+1] = l;
    }
}

__attribute__((noinline))
static void dec_pair(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b] ^ p[17], r = buf[2*b+1];
        for (uint32_t i = 16u; i > 0u; i -= 2u) {
            r ^= (((s0[(l>>24)&255] + s1[(l>>16)&255]) ^ s2[(l>>8)&255]) + s3[l&255]) ^ p[i];
            l ^= (((s0[(r>>24)&255] + s1[(r>>16)&255]) ^ s2[(r>>8)&255]) + s3[r&255]) ^ p[i-1];
        }
        buf[2*b] = r ^ p[0]; buf[2*b+1] = l;
    }
}

#define RND(A, B, PI) B ^= ((((s0[(A>>24)&255] + s1[(A>>16)&255]) ^ s2[(A>>8)&255]) + s3[A&255]) ^ (PI))

__attribute__((noinline))
static void enc_unroll16(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b] ^ p[0], r = buf[2*b+1];
        RND(l, r, p[1]);  RND(r, l, p[2]);  RND(l, r, p[3]);  RND(r, l, p[4]);
        RND(l, r, p[5]);  RND(r, l, p[6]);  RND(l, r, p[7]);  RND(r, l, p[8]);
        RND(l, r, p[9]);  RND(r, l, p[10]); RND(l, r, p[11]); RND(r, l, p[12]);
        RND(l, r, p[13]); RND(r, l, p[14]); RND(l, r, p[15]); RND(r, l, p[16]);
        buf[2*b] = r ^ p[17]; buf[2*b+1] = l;
    }
}

__attribute__((noinline))
static void dec_unroll16(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b] ^ p[17], r = buf[2*b+1];
        RND(l, r, p[16]); RND(r, l, p[15]); RND(l, r, p[14]); RND(r, l, p[13]);
        RND(l, r, p[12]); RND(r, l, p[11]); RND(l, r, p[10]); RND(r, l, p[9]);
        RND(l, r, p[8]);  RND(r, l, p[7]);  RND(l, r, p[6]);  RND(r, l, p[5]);
        RND(l, r, p[4]);  RND(r, l, p[3]);  RND(l, r, p[2]);  RND(r, l, p[1]);
        buf[2*b] = r ^ p[0]; buf[2*b+1] = l;
    }
}

__attribute__((noinline))
static void enc_cbc_pair(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    uint32_t ivl = 0x01234567u, ivr = 0x89ABCDEFu;
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = (buf[2*b] ^ ivl) ^ p[0], r = buf[2*b+1] ^ ivr;
        for (uint32_t i = 1u; i < 16u; i += 2u) {
            r ^= (((s0[(l>>24)&255] + s1[(l>>16)&255]) ^ s2[(l>>8)&255]) + s3[l&255]) ^ p[i];
            l ^= (((s0[(r>>24)&255] + s1[(r>>16)&255]) ^ s2[(r>>8)&255]) + s3[r&255]) ^ p[i+1];
        }
        ivl = r ^ p[17]; ivr = l;
        buf[2*b] = ivl; buf[2*b+1] = ivr;
    }
}

__attribute__((noinline))
static void bf_set_key(BF_KEY *k) {
    const uint32_t kw[7] = { 0x64636261u, 0x68676665u, 0x6c6b6a69u, 0x706f6e6du, 0x74737271u, 0x78777675u, 0x00007a79u };
    for (uint32_t i = 0; i < 18u; ++i) k->P[i] = bf_init.P[i];
    for (uint32_t s = 0; s < 4u; ++s) for (uint32_t j = 0; j < 256u; ++j) k->S[s][j] = bf_init.S[s][j];
    uint32_t idx = 0;
    for (uint32_t i = 0; i < 18u; ++i) {
        uint32_t w = 0;
        for (uint32_t j = 0; j < 4u; ++j) {
            uint32_t b = (kw[idx >> 2] >> ((idx & 3u) << 3)) & 0xFFu;
            w = (w << 8) | b;
            idx++; if (idx >= 26u) idx = 0;
        }
        k->P[i] ^= w;
    }
    uint32_t blk[2] = { 0, 0 };
    for (uint32_t i = 0; i < 18u; i += 2u) { enc_pair(k, blk, 1); k->P[i] = blk[0]; k->P[i+1] = blk[1]; }
    for (uint32_t s = 0; s < 4u; ++s)
        for (uint32_t j = 0; j < 256u; j += 2u) { enc_pair(k, blk, 1); k->S[s][j] = blk[0]; k->S[s][j+1] = blk[1]; }
}

int main(void) {
    uint32_t t0, t1;
    t0 = rdcycle(); bf_set_key(&g_key); t1 = rdcycle(); EX[0] = t1 - t0;
    uint32_t kat[2] = { 0x424c4f57u, 0x46495348u };
    enc_unroll16(&g_key, kat, 1);
    uint32_t ok = (kat[0] == 0x324ed0feu && kat[1] == 0xf413a203u) ? 1u : 0u;
    dec_unroll16(&g_key, kat, 1);
    ok &= (kat[0] == 0x424c4f57u && kat[1] == 0x46495348u) ? 1u : 0u;

    for (uint32_t i = 0; i < 32u; ++i) g_buf[i] = 0x13572468u ^ (i * 0x01020304u);
    t0 = rdcycle(); enc_rolled(&g_key, g_buf, 16); t1 = rdcycle(); EX[1] = t1 - t0;
    t0 = rdcycle(); dec_rolled(&g_key, g_buf, 16); t1 = rdcycle(); EX[2] = t1 - t0;
    for (uint32_t i = 0; i < 32u; ++i) ok &= (g_buf[i] == (0x13572468u ^ (i * 0x01020304u)));

    t0 = rdcycle(); enc_pair(&g_key, g_buf, 16); t1 = rdcycle(); EX[3] = t1 - t0;
    t0 = rdcycle(); dec_pair(&g_key, g_buf, 16); t1 = rdcycle(); EX[4] = t1 - t0;
    for (uint32_t i = 0; i < 32u; ++i) ok &= (g_buf[i] == (0x13572468u ^ (i * 0x01020304u)));

    t0 = rdcycle(); enc_unroll16(&g_key, g_buf, 16); t1 = rdcycle(); EX[5] = t1 - t0;
    t0 = rdcycle(); dec_unroll16(&g_key, g_buf, 16); t1 = rdcycle(); EX[6] = t1 - t0;
    for (uint32_t i = 0; i < 32u; ++i) ok &= (g_buf[i] == (0x13572468u ^ (i * 0x01020304u)));

    t0 = rdcycle(); enc_cbc_pair(&g_key, g_buf, 16); t1 = rdcycle(); EX[7] = t1 - t0;

    MB[0] = 0x42464F50u;
    MB[1] = ok;
    MB[11] = 4u;
    return 0;
}
"""

OPT_CRT_S = ".section .text.init\n.globl _start\n_start:\n li sp, 0x2000EE00\n call main\n nop\n nop\n nop\n nop\n.globl _park\n_park:\n j _park\n"
OPT_LD = "ENTRY(_start)\nMEMORY { ROM (rx) : ORIGIN = 0x0, LENGTH = 32K RAM (rwx) : ORIGIN = 0x20001000, LENGTH = 28K }\nSECTIONS { .text : { *(.text.init) *(.text*) *(.rodata*) } > ROM .data : { *(.data*) } > RAM AT > ROM .bss : { *(.bss*) *(COMMON) } > RAM }\n"


def run_c_opt_sweep(vvp_std):
    opt_dir = OUT / "opt_compare"
    opt_dir.mkdir(parents=True, exist_ok=True)
    (opt_dir / "bf_opt.c").write_text(BF_OPT_C, encoding="utf-8")
    (opt_dir / "crt.S").write_text(OPT_CRT_S, encoding="utf-8")
    (opt_dir / "link.ld").write_text(OPT_LD, encoding="utf-8")
    rows = []
    for opt in ["-O1", "-O2", "-O3", "-Os"]:
        d = opt_dir / f"bf_{opt[1:]}"
        d.mkdir(exist_ok=True)
        elf, binf, hexf = d / "a.elf", d / "a.bin", d / "a.hex"
        T.run_cmd([
            T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", opt,
            "-I", str(BF_PI_HEADER.parent),
            "-nostdlib", "-nostartfiles", "-ffreestanding", "-fno-builtin", "-fno-tree-loop-distribute-patterns",
            "-T", str(opt_dir / "link.ld"), str(opt_dir / "crt.S"), str(opt_dir / "bf_opt.c"), "-o", str(elf),
        ])
        T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(elf), str(binf)])
        nm = T.run_cmd([T.PREFIX + "nm", str(elf)])
        park = [int(ln.split()[0], 16) for ln in nm.splitlines() if len(ln.split()) == 3 and ln.split()[2] == "_park"][0]
        T.write_hex_words(binf.read_bytes(), hexf, 4096)
        rtl = T.run_rtl(vvp_std, hexf, 0, park, max_cyc=800000)
        assert rtl["ok_c"] and rtl["mb"][0] == 0x42464F50 and rtl["mb"][1] == 1
        ex = rtl["ex"]
        rows.append({
            "opt": opt,
            "bin_bytes": binf.stat().st_size,
            "key_init_cyc": ex[0],
            "enc_rolled_cpb": round(ex[1] / 128.0, 4),
            "dec_rolled_cpb": round(ex[2] / 128.0, 4),
            "enc_pair_cpb": round(ex[3] / 128.0, 4),
            "dec_pair_cpb": round(ex[4] / 128.0, 4),
            "enc_unroll16_cpb": round(ex[5] / 128.0, 4),
            "dec_unroll16_cpb": round(ex[6] / 128.0, 4),
            "enc_cbc_pair_cpb": round(ex[7] / 128.0, 4),
        })
    return rows


# ==============================================================================
# Part 2: Production Merged RevC Blowfish Enc + Dec (5,632 B = 11 Pages 0..10)
# ==============================================================================
def make_bf_revc_asm(n_bytes: int, rounds: int, target_size: int = 5632) -> str:
    """Full standard 16-round Blowfish (18 P + 4x256 S, Bruce Schneier official key schedule & KAT),
    2-round-pair unrolled Enc + Dec in ONE merged RevC 3-base PIC firmware (5,632 B = 11 pages)!
    SRAM layout (zero overlap, inside 64 KiB 0x20000000..0x2000FFFF):
      0x20000100 : P[18] (72 B)
      0x20000200 : S0[256] (1024 B)
      0x20000600 : S1[256] (1024 B)
      0x20000A00 : S2[256] (1024 B)
      0x20000E00 : S3[256] (1024 B)
      0x20001400 : enc_buf (16,384 B, 2048 blocks -> full 120-round ciphertext KEPT INTACT!)
      0x20005400 : dec_buf (16,384 B, 2048 blocks -> copied from enc_buf & decrypted 120 rounds KEPT INTACT!)
      0x2000F000 : MB (64 B), 0x2000F100 : EX (128 B)
    """
    n_blocks = n_bytes // 8
    n_words = n_bytes // 4
    park_off = target_size - 12  # 0x15F4 for 5632 B
    pi_lines = []
    for i in range(0, len(BF_INIT_ALL), 8):
        pi_lines.append("    .word " + ", ".join(f"0x{w:08X}" for w in BF_INIT_ALL[i : i + 8]))
    pi_blob = "\n".join(pi_lines)

    # 2-round-pair macro (zero branches between round 2k+1 and 2k+2; S0..S3 in s4..s7, mask 0x3FC in a7)
    def round_step(src, dst, p_off):
        return f"""
    srli  t0, {src}, 24
    slli  t0, t0, 2
    add   t0, s4, t0
    lw    t0, 0(t0)
    srli  t1, {src}, 14
    and   t1, t1, a7
    add   t1, s5, t1
    lw    t1, 0(t1)
    add   t0, t0, t1
    srli  t1, {src}, 6
    and   t1, t1, a7
    add   t1, s6, t1
    lw    t1, 0(t1)
    xor   t0, t0, t1
    slli  t1, {src}, 2
    and   t1, t1, a7
    add   t1, s7, t1
    lw    t1, 0(t1)
    add   t0, t0, t1
    lw    t1, {p_off}(t4)
    xor   {dst}, {dst}, t0
    xor   {dst}, {dst}, t1"""

    return f"""
    .section .text
    .globl _start
_start:
    auipc s1, 0
    mv    s9, ra
    lui   s0, 0x2000F         # MB = 0x2000F000
    addi  s2, s0, 0x100       # EX = 0x2000F100

    sw    zero, 0(s0)
    sw    zero, 60(s0)
    sw    zero, 60(s2)
    lw    t0, 36(s0)
    addi  t0, t0, 1
    sw    t0, 36(s0)          # boot_seq
    sw    s1, 4(s0)           # entry_base
    li    t0, {n_bytes}
    sw    t0, 8(s0)           # N_BYTES (16384)
    li    t0, {rounds}
    sw    t0, 12(s0)          # rounds_target (120)
    sw    zero, 16(s0)        # rounds_done
    li    t0, 1
    sw    t0, 44(s0)          # stage=1
    sw    s9, 52(s0)          # start_ra

    # Setup table base registers:
    #   s3 = 0x20000100 (P[18])
    #   s4 = 0x20000200 (S0), s5 = 0x20000600 (S1), s6 = 0x20000A00 (S2), s7 = 0x20000E00 (S3)
    lui   t6, 0x20000
    addi  s3, t6, 0x100
    addi  s4, t6, 0x200
    addi  s5, t6, 0x600
    lui   s6, 0x20001
    addi  s6, s6, -0x600      # 0x20000A00
    lui   s7, 0x20001
    addi  s7, s7, -0x200      # 0x20000E00
    li    a7, 0x3FC

    # =========================================================================
    # PHASE 0: Standard Blowfish Key Schedule (timed in EX[0]) + Official KAT
    #   Key = "abcdefghijklmnopqrstuvwxyz" (26 bytes, official Bruce Schneier vector)
    # =========================================================================
    rdcycle s8                # key_init_start

    # Copy P[18] from Flash PC-rel to s3 (0x20000100)
    lla   t0, bf_pi_tbl
    mv    t1, s3
    li    t2, 18
1:
    lw    t3, 0(t0)
    sw    t3, 0(t1)
    addi  t0, t0, 4
    addi  t1, t1, 4
    addi  t2, t2, -1
    bnez  t2, 1b

    # Copy S[4][256] (1024 words) from Flash PC-rel to s4 (0x20000200..0x200011FF)
    mv    t1, s4
    li    t2, 1024
2:
    lw    t3, 0(t0)
    sw    t3, 0(t1)
    addi  t0, t0, 4
    addi  t1, t1, 4
    addi  t2, t2, -1
    bnez  t2, 2b

    # XOR P[0..17] with repeating 26-byte key "abcdefghijklmnopqrstuvwxyz"
    lla   a6, bf_key_words
    mv    t1, s3
    li    t2, 18
    li    t3, 0               # byte idx = 0..25
3:
    li    a2, 0               # w = 0
    li    t5, 4
4:
    srli  t6, t3, 2
    slli  t6, t6, 2
    add   t6, a6, t6
    lw    t6, 0(t6)
    andi  a3, t3, 3
    slli  a3, a3, 3
    srl   t6, t6, a3
    andi  t6, t6, 0xFF
    slli  a2, a2, 8
    or    a2, a2, t6
    addi  t3, t3, 1
    li    a3, 26
    blt   t3, a3, 5f
    li    t3, 0
5:
    addi  t5, t5, -1
    bnez  t5, 4b
    lw    t6, 0(t1)
    xor   t6, t6, a2
    sw    t6, 0(t1)
    addi  t1, t1, 4
    addi  t2, t2, -1
    bnez  t2, 3b

    # 521-step Feistel subkey generation: 9 pairs for P[18], then 512 pairs for S[0..3][256]
    li    a0, 0               # L = 0
    li    a1, 0               # R = 0
    mv    a4, s3
    li    a5, 9
6:
    jal   ra, bf_enc_one
    sw    a0, 0(a4)
    sw    a1, 4(a4)
    addi  a4, a4, 8
    addi  a5, a5, -1
    bnez  a5, 6b

    mv    a4, s4
    li    a5, 512
7:
    jal   ra, bf_enc_one
    sw    a0, 0(a4)
    sw    a1, 4(a4)
    addi  a4, a4, 8
    addi  a5, a5, -1
    bnez  a5, 7b

    rdcycle t0
    sub   t0, t0, s8
    sw    t0, 0(s2)           # EX[0] key_init_cycles

    # On-chip Official Bruce Schneier KAT: "BLOWFISH" -> 0x324ed0fe, 0xf413a203 -> roundtrip
    li    a0, 0x424C4F57
    li    a1, 0x46495348
    jal   ra, bf_enc_one
    li    t0, 0x324ED0FE
    li    t1, 0xF413A203
    li    t2, 1
    beq   a0, t0, 8f
    li    t2, 0
8:
    beq   a1, t1, 9f
    li    t2, 0
9:
    jal   ra, bf_dec_one
    li    t0, 0x424C4F57
    li    t1, 0x46495348
    beq   a0, t0, 10f
    li    t2, 0
10:
    beq   a1, t1, 11f
    li    t2, 0
11:
    sw    t2, 4(s2)           # EX[1] kat_pass (must be 1)

    # Generate deterministic 16 KiB input into enc_buf (0x20001400): w[i] = 0x13572468 ^ (i * 0x01020304)
    lui   a4, 0x20001
    addi  a4, a4, 0x400       # enc_buf = 0x20001400
    mv    t0, a4
    li    t1, 0
    li    t2, {n_words}
    li    t3, 0x13572468
    li    t4, 0x01020304
12:
    mul   t5, t1, t4
    xor   t5, t5, t3
    sw    t5, 0(t0)
    addi  t0, t0, 4
    addi  t1, t1, 1
    blt   t1, t2, 12b

    li    t0, 2
    sw    t0, 44(s0)          # stage=2 (Encrypting)

    # =========================================================================
    # PHASE 1: Blowfish Encryption (16 KiB x 120 rounds ECB, in-place at 0x20001400)
    # =========================================================================
    rdcycle s8                # enc_cyc_start
    li    s10, 0
    li    s11, {rounds}
enc_rd_loop:
    lui   a4, 0x20001
    addi  a4, a4, 0x400
    li    a5, {n_blocks}
enc_blk_loop:
    lw    a0, 0(a4)
    lw    a1, 4(a4)
    # Inline 2-round-pair loop (8 iterations = 16 rounds)
    lw    t0, 0(s3)
    xor   a0, a0, t0          # L ^= P[0]
    addi  t4, s3, 4           # &P[1]
    li    t5, 8
enc_r2:
    {round_step("a0", "a1", 0)}
    {round_step("a1", "a0", 4)}
    addi  t4, t4, 8
    addi  t5, t5, -1
    bnez  t5, enc_r2
    lw    t0, 68(s3)          # P[17]
    xor   a1, a1, t0
    sw    a1, 0(a4)           # swap(L, R) & store
    sw    a0, 4(a4)
    addi  a4, a4, 8
    addi  a5, a5, -1
    bnez  a5, enc_blk_loop

    addi  s10, s10, 1
    blt   s10, s11, enc_rd_loop
    rdcycle t0                # enc_cyc_end
    sub   t1, t0, s8          # enc_cyc_delta

    # Save Enc metrics into MB and EX[2..5] + first/last blocks into EX[10..13]
    sw    s10, 16(s0)         # MB[4] rounds_done (120)
    sw    s8,  24(s0)         # MB[6] enc_cyc_start
    sw    t0,  28(s0)         # MB[7] enc_cyc_end
    sw    t1,  32(s0)         # MB[8] enc_cyc_delta
    sw    s10, 8(s2)          # EX[2] enc_rounds_done
    sw    s8,  12(s2)         # EX[3] enc_cyc_start
    sw    t0,  16(s2)         # EX[4] enc_cyc_end
    sw    t1,  20(s2)         # EX[5] enc_cyc_delta

    lui   a4, 0x20001
    addi  a4, a4, 0x400
    lw    t0, 0(a4)
    lw    t1, 4(a4)
    sw    t0, 20(s0)          # MB[5] result_word = enc_first_L
    sw    t0, 40(s2)          # EX[10] enc_first_L
    sw    t1, 44(s2)          # EX[11] enc_first_R
    li    t2, {n_bytes - 8}
    add   t2, a4, t2
    lw    t0, 0(t2)
    lw    t1, 4(t2)
    sw    t0, 48(s2)          # EX[12] enc_last_L
    sw    t1, 52(s2)          # EX[13] enc_last_R

    # Copy full 16 KiB enc_buf (0x20001400) -> dec_buf (0x20005400) so ciphertext stays 100% untouched!
    lui   t0, 0x20001
    addi  t0, t0, 0x400
    lui   t1, 0x20005
    addi  t1, t1, 0x400
    li    t2, {n_words}
13:
    lw    t3, 0(t0)
    sw    t3, 0(t1)
    addi  t0, t0, 4
    addi  t1, t1, 4
    addi  t2, t2, -1
    bnez  t2, 13b

    li    t0, 3
    sw    t0, 44(s0)          # stage=3 (Decrypting)

    # =========================================================================
    # PHASE 2: Blowfish Decryption (16 KiB x 120 rounds ECB, in-place at 0x20005400)
    # =========================================================================
    rdcycle s8                # dec_cyc_start
    li    s10, 0
    li    s11, {rounds}
dec_rd_loop:
    lui   a4, 0x20005
    addi  a4, a4, 0x400
    li    a5, {n_blocks}
dec_blk_loop:
    lw    a0, 0(a4)
    lw    a1, 4(a4)
    lw    t0, 68(s3)          # P[17]
    xor   a0, a0, t0
    addi  t4, s3, 60          # &P[15] (step -8: P[16] at +4, P[15] at 0)
    li    t5, 8
dec_r2:
    {round_step("a0", "a1", 4)}
    {round_step("a1", "a0", 0)}
    addi  t4, t4, -8
    addi  t5, t5, -1
    bnez  t5, dec_r2
    lw    t0, 0(s3)           # P[0]
    xor   a1, a1, t0
    sw    a1, 0(a4)
    sw    a0, 4(a4)
    addi  a4, a4, 8
    addi  a5, a5, -1
    bnez  a5, dec_blk_loop

    addi  s10, s10, 1
    blt   s10, s11, dec_rd_loop
    rdcycle t0                # dec_cyc_end
    sub   t1, t0, s8          # dec_cyc_delta

    sw    s10, 24(s2)         # EX[6] dec_rounds_done
    sw    s8,  28(s2)         # EX[7] dec_cyc_start
    sw    t0,  32(s2)         # EX[8] dec_cyc_end
    sw    t1,  36(s2)         # EX[9] dec_cyc_delta

    # Verify full 16 KiB roundtrip dec_buf == original input
    lui   t0, 0x20005
    addi  t0, t0, 0x400
    li    t1, 0
    li    t2, {n_words}
    li    t3, 0x13572468
    li    t4, 0x01020304
    li    a2, 0               # mismatch count
14:
    mul   t5, t1, t4
    xor   t5, t5, t3
    lw    t6, 0(t0)
    beq   t5, t6, 15f
    addi  a2, a2, 1
15:
    addi  t0, t0, 4
    addi  t1, t1, 1
    blt   t1, t2, 14b
    sw    a2, 56(s2)          # EX[14] dec_roundtrip_mismatches (must be 0)

    # Finalize RevC mailbox
    lw    t0, 36(s0)
    sw    t0, 40(s0)          # result_seq == boot_seq
    li    t0, 4
    sw    t0, 44(s0)          # stage=4
    li    t0, 0x{park_off:X}
    add   t0, s1, t0
    sw    t0, 48(s0)          # park_addr
    rdcycle t0
    sw    t0, 56(s0)          # pre_park_cyc
    li    t0, 0x42463234      # "BF24"
    sw    t0, 60(s0)          # mirror_magic
    sw    t0, 60(s2)          # EX[15]
    sw    t0, 0(s0)           # complete_magic

    j     park_entry

# Helper subroutines used by key schedule & KAT (a0=L, a1=R -> a0=L', a1=R')
bf_enc_one:
    lw    t0, 0(s3)
    xor   a0, a0, t0
    addi  t4, s3, 4
    li    t5, 8
20:
    {round_step("a0", "a1", 0)}
    {round_step("a1", "a0", 4)}
    addi  t4, t4, 8
    addi  t5, t5, -1
    bnez  t5, 20b
    lw    t0, 68(s3)
    xor   a1, a1, t0
    mv    t0, a0
    mv    a0, a1
    mv    a1, t0
    ret

bf_dec_one:
    lw    t0, 68(s3)
    xor   a0, a0, t0
    addi  t4, s3, 60
    li    t5, 8
21:
    {round_step("a0", "a1", 4)}
    {round_step("a1", "a0", 0)}
    addi  t4, t4, -8
    addi  t5, t5, -1
    bnez  t5, 21b
    lw    t0, 0(s3)
    xor   a1, a1, t0
    mv    t0, a0
    mv    a0, a1
    mv    a1, t0
    ret

    .section .rodata.tbl,"a"
    .balign 4
bf_key_words:
    .word 0x64636261, 0x68676665, 0x6C6B6A69, 0x706F6E6D, 0x74737271, 0x78777675, 0x00007A79

    .balign 4
bf_pi_tbl:
{pi_blob}

    .section .text.park,"ax"
park_entry:
    jal   ra, .+4
    j     .
    j     .
    j     .
"""


def build_revc(name: str, n_bytes: int, rounds: int, target_size: int = 5632):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    asm_p, elf_p, bin_p, dis_p, hex_p, ld_p = d / f"{name}.S", d / f"{name}.elf", d / f"{name}.bin", d / f"{name}.dis", d / f"{name}.hex", d / "revc.ld"
    asm_p.write_text(make_bf_revc_asm(n_bytes, rounds, target_size), encoding="utf-8")
    ld_p.write_text(
        f"ENTRY(_start)\nSECTIONS {{\n  . = 0x0;\n  .text : {{ *(.text) }}\n  .rodata.tbl : {{ *(.rodata.tbl) }}\n  . = 0x{target_size - 16:X};\n  .text.park : {{ *(.text.park) }}\n}}\n",
        encoding="utf-8",
    )
    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-Wl,--no-relax", "-T", str(ld_p), str(asm_p), "-o", str(elf_p)])
    T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(elf_p), str(bin_p)])
    dis = T.run_cmd([T.PREFIX + "objdump", "-d", str(elf_p)])
    dis_p.write_text(dis, encoding="utf-8")
    audit = T.static_audit_revc(bin_p, dis_p, target_size)
    T.write_hex_words(bin_p.read_bytes(), hex_p, 4096)
    return d, bin_p, hex_p, audit


def main():
    print("[1/5] Verifying 4 official Bruce Schneier Blowfish KATs + computing 16 KiB x 120 reference...")
    kats = verify_official_kats()
    # Cross-check C host reference against Python BlowfishRef on first 4 blocks of 120 rounds!
    ref_dir = OUT / "host_ref"
    ref_dir.mkdir(exist_ok=True)
    c_src = ref_dir / "bf_ref.c"
    c_exe = ref_dir / "bf_ref.exe"
    c_src.write_text(HOST_BF_REF_C, encoding="utf-8")
    T.run_cmd([T.HOST_GCC, "-O3", "-I", str(BF_PI_HEADER.parent), str(c_src), "-o", str(c_exe)])
    in_p, enc_p, dec_p = ref_dir / "in_16k.bin", ref_dir / "enc120_16k.bin", ref_dir / "dec120_16k.bin"
    T.run_cmd([str(c_exe), str(in_p), str(enc_p), str(dec_p)])
    in_b, enc_b, dec_b = in_p.read_bytes(), enc_p.read_bytes(), dec_p.read_bytes()
    assert in_b == dec_b, "Host Blowfish 120-round roundtrip mismatch!"
    # Independently verify first & last blocks in pure Python BlowfishRef
    py_bf = BlowfishRef(b"abcdefghijklmnopqrstuvwxyz")
    in_w = struct.unpack("<4096I", in_b)
    enc_w = struct.unpack("<4096I", enc_b)
    for bidx in [0, 1, 2047]:
        l, r = in_w[2 * bidx], in_w[2 * bidx + 1]
        for _ in range(120):
            l, r = py_bf.encrypt_block(l, r)
        assert (l, r) == (enc_w[2 * bidx], enc_w[2 * bidx + 1]), f"Py vs C mismatch at block {bidx}"
        for _ in range(120):
            l, r = py_bf.decrypt_block(l, r)
        assert (l, r) == (in_w[2 * bidx], in_w[2 * bidx + 1])

    prod_ref = {
        "key_ascii": "abcdefghijklmnopqrstuvwxyz",
        "mode": "ECB (16 KiB x 120 rounds)",
        "in_sha256": T.sha256_bytes(in_b),
        "enc120_sha256": T.sha256_bytes(enc_b),
        "dec120_sha256": T.sha256_bytes(dec_b),
        "enc_first_block": [f"0x{enc_w[0]:08X}", f"0x{enc_w[1]:08X}"],
        "enc_last_block": [f"0x{enc_w[4094]:08X}", f"0x{enc_w[4095]:08X}"],
        "roundtrip_exact": True,
    }
    print(f"  4/4 KAT PASS! enc120_sha256={prod_ref['enc120_sha256']} first={prod_ref['enc_first_block']} last={prod_ref['enc_last_block']}")

    print("[2/5] Compiling Dual-RTL simulation binaries...")
    vvps = T.compile_dual_rtl_vvp()
    vvp_std, vvp_tag = vvps["tinyriscv_std"], vvps["fanglongrui_tag"]

    print("[3/5] Running C -O1/-O2/-O3/-Os optimization sweep (rolled, pair, unroll16, CBC)...")
    opt_rows = run_c_opt_sweep(vvp_std)
    for r in opt_rows:
        print(f"  C {r['opt']}: key_init={r['key_init_cyc']} cyc, rolled={r['enc_rolled_cpb']}/{r['dec_rolled_cpb']}, pair={r['enc_pair_cpb']}/{r['dec_pair_cpb']}, unroll16={r['enc_unroll16_cpb']}/{r['dec_unroll16_cpb']}, cbc={r['enc_cbc_pair_cpb']} cyc/B ({r['bin_bytes']} B)")

    print("[4/5] Building production merged RevC Blowfish Enc+Dec (16 KiB x 120 rounds, 6,144 B = 12 Pages 0..11)...")
    prod_d, prod_bin, prod_hex, audit = build_revc("blowfish_encdec_revC_r120_s16384", 16384, 120, 6144)
    print("  Static audit:", json.dumps(audit))
    assert audit["all_ok"], f"RevC static audit FAILED: {audit}"

    park_off = 6144 - 12  # 0x17F4
    iss_3base = {}
    for base in [0x0, 0x80000, 0x100000]:
        enc_dump = prod_d / f"iss_enc_{base:x}.bin"
        dec_dump = prod_d / f"iss_dec_{base:x}.bin"
        re_i = T.run_iss(prod_bin, base, park_off, dump_addr=0x20001400, dump_len=16384, dump_out=enc_dump)
        rd_i = T.run_iss(prod_bin, base, park_off, dump_addr=0x20005400, dump_len=16384, dump_out=dec_dump)
        assert re_i["err"] == 0 and re_i["mb"][0] == 0x42463234 and re_i["mb"][15] == 0x42463234
        assert re_i["mb"][9] == re_i["mb"][10] and re_i["mb"][11] == 4
        assert re_i["ex"][1] == 1 and re_i["ex"][2] == 120 and re_i["ex"][6] == 120 and re_i["ex"][14] == 0
        assert T.sha256_file(enc_dump) == prod_ref["enc120_sha256"], "ENC 16KiB SHA mismatch!"
        assert T.sha256_file(dec_dump) == prod_ref["dec120_sha256"], "DEC 16KiB SHA mismatch!"
        iss_3base[f"0x{base:08X}"] = {
            "ok": True,
            "total_insts": re_i["insts"],
            "key_init_insts": re_i["ex"][0],
            "enc_insts": re_i["ex"][5],
            "dec_insts": re_i["ex"][9],
            "enc_ipb": round(re_i["ex"][5] / (16384 * 120), 4),
            "dec_ipb": round(re_i["ex"][9] / (16384 * 120), 4),
            "enc_sha256": T.sha256_file(enc_dump),
            "dec_sha256": T.sha256_file(dec_dump),
        }
    print("  3-base full 16KiB x 120 ISS PASS! enc_ipb=", iss_3base["0x00000000"]["enc_ipb"], "dec_ipb=", iss_3base["0x00000000"]["dec_ipb"])

    print("[5/5] Running Dual-RTL verification (128 B r1-r3 3-base + 16 KiB r1 full-frame)...")
    _, _, h128_r1, _ = build_revc("rtl_s128_r1", 128, 1, 6144)
    _, _, h128_r2, _ = build_revc("rtl_s128_r2", 128, 2, 6144)
    _, _, h128_r3, _ = build_revc("rtl_s128_r3", 128, 3, 6144)
    _, _, h16k_r1, _ = build_revc("rtl_s16384_r1", 16384, 1, 6144)

    dual_rtl = {}
    for rtl_name, vvp in [("tinyriscv_std", vvp_std), ("fanglongrui_tag", vvp_tag)]:
        rd = {}
        for base in [0x0, 0x80000, 0x100000]:
            r = T.run_rtl(vvp, h128_r1, base, park_off, max_cyc=800000)
            assert r["ok"] and r["mb"][0] == 0x42463234 and r["ex"][1] == 1 and r["ex"][14] == 0
            rd[f"s128_r1_0x{base:x}"] = {"ok": True, "key_init": r["ex"][0], "enc_cyc": r["ex"][5], "dec_cyc": r["ex"][9]}
        r2 = T.run_rtl(vvp, h128_r2, 0x0, park_off, max_cyc=800000)
        r3 = T.run_rtl(vvp, h128_r3, 0x0, park_off, max_cyc=800000)
        assert r2["ok"] and r3["ok"]
        e1, d1 = rd["s128_r1_0x0"]["enc_cyc"], rd["s128_r1_0x0"]["dec_cyc"]
        assert (r2["ex"][5] - e1) == (r3["ex"][5] - r2["ex"][5])
        assert (r2["ex"][9] - d1) == (r3["ex"][9] - r2["ex"][9])
        rd["s128_r2"] = {"enc_cyc": r2["ex"][5], "dec_cyc": r2["ex"][9]}
        rd["s128_r3"] = {"enc_cyc": r3["ex"][5], "dec_cyc": r3["ex"][9]}
        # Full 16 KiB r1 on tinyriscv_std (and fanglongrui_tag too if fast, ~2M cycles)
        if rtl_name == "tinyriscv_std":
            r16 = T.run_rtl(vvp, h16k_r1, 0x0, park_off, max_cyc=3000000)
            assert r16["ok"] and r16["ex"][1] == 1 and r16["ex"][14] == 0
            rd["s16k_r1"] = {
                "ok": True,
                "key_init": r16["ex"][0],
                "enc_cyc": r16["ex"][5],
                "dec_cyc": r16["ex"][9],
                "enc_cpb": round(r16["ex"][5] / 16384.0, 6),
                "dec_cpb": round(r16["ex"][9] / 16384.0, 6),
            }
            print(f"  [{rtl_name}] s16k_r1 PASS: key_init={r16['ex'][0]}, enc={r16['ex'][5]} ({r16['ex'][5]/16384:.4f} cyc/B), dec={r16['ex'][9]} ({r16['ex'][9]/16384:.4f} cyc/B)")
        else:
            print(f"  [{rtl_name}] s128 r1-r3 3-base PASS: key_init={rd['s128_r1_0x0']['key_init']}, enc={e1} ({e1/128:.4f} cyc/B), dec={d1} ({d1/128:.4f} cyc/B)")
        dual_rtl[rtl_name] = rd

    # Verify exact match between tinyriscv_std and fanglongrui_tag on s128 r1/r2/r3
    assert dual_rtl["tinyriscv_std"]["s128_r1_0x0"] == dual_rtl["fanglongrui_tag"]["s128_r1_0x0"]
    assert dual_rtl["tinyriscv_std"]["s128_r2"] == dual_rtl["fanglongrui_tag"]["s128_r2"]
    assert dual_rtl["tinyriscv_std"]["s128_r3"] == dual_rtl["fanglongrui_tag"]["s128_r3"]

    # Exact 120-round extrapolation
    e_r1 = dual_rtl["tinyriscv_std"]["s16k_r1"]["enc_cyc"]
    d_r1 = dual_rtl["tinyriscv_std"]["s16k_r1"]["dec_cyc"]
    k_init = dual_rtl["tinyriscv_std"]["s16k_r1"]["key_init"]
    e_ovh = (dual_rtl["tinyriscv_std"]["s128_r2"]["enc_cyc"] - dual_rtl["tinyriscv_std"]["s128_r1_0x0"]["enc_cyc"]) - dual_rtl["tinyriscv_std"]["s128_r1_0x0"]["enc_cyc"]
    d_ovh = (dual_rtl["tinyriscv_std"]["s128_r2"]["dec_cyc"] - dual_rtl["tinyriscv_std"]["s128_r1_0x0"]["dec_cyc"]) - dual_rtl["tinyriscv_std"]["s128_r1_0x0"]["dec_cyc"]
    enc_120 = e_r1 + 119 * (e_r1 + e_ovh)
    dec_120 = d_r1 + 119 * (d_r1 + d_ovh)
    est_sec = (k_init + enc_120 + dec_120 + 200000) / F_REAL_HZ

    summary = {
        "official_kats": kats,
        "prod_ref": prod_ref,
        "opt_rows_128B": opt_rows,
        "prod_audit": audit,
        "iss_prod_3base": iss_3base,
        "dual_rtl": dual_rtl,
        "rtl_120round_extrap": {
            "key_init_cycles": k_init,
            "enc_cycles_core": enc_120,
            "enc_cpb_core": round(enc_120 / (16384 * 120), 6),
            "enc_cycles_incl_init": enc_120 + k_init,
            "enc_cpb_incl_init": round((enc_120 + k_init) / (16384 * 120), 6),
            "dec_cycles_core": dec_120,
            "dec_cpb_core": round(dec_120 / (16384 * 120), 6),
            "dec_cycles_incl_init": dec_120 + k_init,
            "dec_cpb_incl_init": round((dec_120 + k_init) / (16384 * 120), 6),
            "est_total_sec_at_1p08265MHz": round(est_sec, 2),
        },
    }
    (OUT / "blowfish_offline_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[BLOWFISH OFFLINE PASS] 120-round extrap: key_init={k_init:,}, ENC={enc_120:,} ({enc_120/1966080:.4f} cyc/B vs paper 40), DEC={dec_120:,} ({dec_120/1966080:.4f} cyc/B vs paper 42), est={est_sec:.1f}s @ 1.08265 MHz")


if __name__ == "__main__":
    main()
