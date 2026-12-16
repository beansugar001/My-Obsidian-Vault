"""Task 5 & 6 (VIII-13 & VIII-14): Standard IMA-ADPCM Enc/Dec Offline Reference, Multi-Opt/Waveform Sweep, and Merged RevC Candidate."""

import hashlib
import json
import math
import pathlib
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import common_rv32im_tools as T

OUT = T.WORK / "adpcm"
OUT.mkdir(parents=True, exist_ok=True)
F_REAL_HZ = 1082649.80

IMA_INDEX_TABLE = [-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8]
IMA_STEP_TABLE = [
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17,
    19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
    50, 55, 60, 66, 73, 80, 88, 97, 107, 118,
    130, 143, 157, 173, 190, 209, 230, 253, 279, 307,
    337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
    876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066,
    2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358,
    5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899,
    15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767,
]


def gen_speech_tri_pcm(n: int):
    """Deterministic zero-start smooth multi-harmonic triangle wave (matches on-chip generator bit-for-bit)."""
    pcm = []
    for i in range(n):
        ph1 = i & 63
        t1 = ph1 if ph1 < 16 else ((32 - ph1) if ph1 < 48 else (ph1 - 64))
        ph2 = i & 255
        t2 = ph2 if ph2 < 64 else ((128 - ph2) if ph2 < 192 else (ph2 - 256))
        s = t1 * 300 + t2 * 96
        if s > 32767:
            s = 32767
        elif s < -32768:
            s = -32768
        pcm.append(s)
    return pcm


def gen_waveforms(n: int):
    waves = {}
    waves["silence"] = [0] * n
    waves["sine"] = [int(round(16000.0 * math.sin(2.0 * math.pi * i / 64.0))) for i in range(n)]
    waves["ramp"] = [((i * 257) % 65536) - 32768 for i in range(n)]
    waves["maxmin"] = [32767 if (i & 1) == 0 else -32768 for i in range(n)]
    rng = 0x12345678
    rnd = []
    for _ in range(n):
        rng = (rng * 1664525 + 1013904223) & 0xFFFFFFFF
        v = (rng >> 16) & 0xFFFF
        if v >= 32768:
            v -= 65536
        rnd.append(v)
    waves["random"] = rnd
    waves["speech_tri"] = gen_speech_tri_pcm(n)
    return waves


def ima_encode_ref(pcm):
    valpred = 0
    index = 0
    step = IMA_STEP_TABLE[index]
    nibbles = []
    for s in pcm:
        diff = s - valpred
        sign = 8 if diff < 0 else 0
        if sign:
            diff = -diff
        delta = 0
        vpdiff = step >> 3
        if diff >= step:
            delta = 4
            diff -= step
            vpdiff += step
        step_h = step >> 1
        if diff >= step_h:
            delta |= 2
            diff -= step_h
            vpdiff += step_h
        step_q = step >> 2
        if diff >= step_q:
            delta |= 1
            vpdiff += step_q
        if sign:
            valpred -= vpdiff
        else:
            valpred += vpdiff
        if valpred > 32767:
            valpred = 32767
        elif valpred < -32768:
            valpred = -32768
        delta |= sign
        index += IMA_INDEX_TABLE[delta]
        if index < 0:
            index = 0
        elif index > 88:
            index = 88
        step = IMA_STEP_TABLE[index]
        nibbles.append(delta & 0xF)
    return nibbles, valpred, index


def ima_decode_ref(nibbles):
    valpred = 0
    index = 0
    step = IMA_STEP_TABLE[index]
    pcm_out = []
    for delta in nibbles:
        sign = delta & 8
        vpdiff = step >> 3
        if delta & 4:
            vpdiff += step
        if delta & 2:
            vpdiff += step >> 1
        if delta & 1:
            vpdiff += step >> 2
        if sign:
            valpred -= vpdiff
        else:
            valpred += vpdiff
        if valpred > 32767:
            valpred = 32767
        elif valpred < -32768:
            valpred = -32768
        index += IMA_INDEX_TABLE[delta]
        if index < 0:
            index = 0
        elif index > 88:
            index = 88
        step = IMA_STEP_TABLE[index]
        pcm_out.append(valpred)
    return pcm_out, valpred, index


def pack_pcm_words(pcm) -> bytes:
    """Pack two signed 16-bit PCM samples per 32-bit little-endian word: low16=even, high16=odd."""
    assert len(pcm) % 2 == 0
    out = bytearray()
    for i in range(0, len(pcm), 2):
        w = (pcm[i] & 0xFFFF) | ((pcm[i + 1] & 0xFFFF) << 16)
        out.extend(struct.pack("<I", w))
    return bytes(out)


def pack_nibbles_words(nibbles) -> bytes:
    """Pack 8 4-bit nibbles per 32-bit LE word: byte k has high nibble = sample 2k, low nibble = sample 2k+1."""
    assert len(nibbles) % 8 == 0
    out = bytearray()
    for i in range(0, len(nibbles), 8):
        b0 = ((nibbles[i] & 0xF) << 4) | (nibbles[i + 1] & 0xF)
        b1 = ((nibbles[i + 2] & 0xF) << 4) | (nibbles[i + 3] & 0xF)
        b2 = ((nibbles[i + 4] & 0xF) << 4) | (nibbles[i + 5] & 0xF)
        b3 = ((nibbles[i + 6] & 0xF) << 4) | (nibbles[i + 7] & 0xF)
        w = b0 | (b1 << 8) | (b2 << 16) | (b3 << 24)
        out.extend(struct.pack("<I", w))
    return bytes(out)


def rolling_word_chk(data: bytes) -> int:
    chk = 0
    for (w,) in struct.iter_unpack("<I", data):
        chk = (((chk << 1) | (chk >> 31)) ^ w) & 0xFFFFFFFF
    return chk


# ==============================================================================
# Part 1: C-level Multi-Opt (-O1/-O2/-O3/-Os) & 6-Waveform Sensitivity Sweep
# ==============================================================================
ADPCM_OPT_C = r"""
#include <stdint.h>

static const int32_t STEP_TBL[89] = {
    7,8,9,10,11,12,13,14,16,17,19,21,23,25,28,31,34,37,41,45,
    50,55,60,66,73,80,88,97,107,118,130,143,157,173,190,209,230,253,279,307,
    337,371,408,449,494,544,598,658,724,796,876,963,1060,1166,1282,1411,1552,1707,1878,2066,
    2272,2499,2749,3024,3327,3660,4026,4428,4871,5358,5894,6484,7132,7845,8630,9493,10442,11487,12635,13899,
    15289,16818,18500,20350,22385,24623,27086,29794,32767
};
static const int32_t IDX_TBL[16] = { -1,-1,-1,-1,2,4,6,8,-1,-1,-1,-1,2,4,6,8 };

static inline uint32_t rdcycle(void) {
    uint32_t v;
    asm volatile("rdcycle %0" : "=r"(v));
    return v;
}

#define N_SAMP 256u
static volatile uint32_t *const MB = (volatile uint32_t *)0x2000F000u;
static volatile uint32_t *const EX = (volatile uint32_t *)0x2000F100u;
static int32_t  g_pcm_w[N_SAMP];
static uint32_t g_nib_w[N_SAMP];
static int32_t  g_rec_w[N_SAMP];
static uint32_t g_pcm_p[N_SAMP / 2];
static uint32_t g_nib_p[N_SAMP / 8];
static uint32_t g_rec_p[N_SAMP / 2];

__attribute__((noinline))
static uint32_t enc_std_c(const int32_t *in_p, uint32_t *out_n, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    for (uint32_t i = 0; i < n; ++i) {
        int32_t diff = in_p[i] - valpred;
        int32_t sign = (diff < 0) ? 8 : 0;
        if (sign) diff = -diff;
        int32_t delta = 0, vpdiff = step >> 3;
        if (diff >= step) { delta = 4; diff -= step; vpdiff += step; }
        step >>= 1;
        if (diff >= step) { delta |= 2; diff -= step; vpdiff += step; }
        step >>= 1;
        if (diff >= step) { delta |= 1; vpdiff += step; }
        valpred = sign ? (valpred - vpdiff) : (valpred + vpdiff);
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;
        delta |= sign;
        index += IDX_TBL[delta];
        if (index < 0) index = 0; else if (index > 88) index = 88;
        step = STEP_TBL[index];
        out_n[i] = (uint32_t)delta;
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

__attribute__((noinline))
static uint32_t dec_std_c(const uint32_t *in_n, int32_t *out_p, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    for (uint32_t i = 0; i < n; ++i) {
        int32_t delta = (int32_t)(in_n[i] & 0xFu);
        int32_t sign = delta & 8;
        int32_t vpdiff = step >> 3;
        if (delta & 4) vpdiff += step;
        if (delta & 2) vpdiff += step >> 1;
        if (delta & 1) vpdiff += step >> 2;
        valpred = sign ? (valpred - vpdiff) : (valpred + vpdiff);
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;
        index += IDX_TBL[delta];
        if (index < 0) index = 0; else if (index > 88) index = 88;
        step = STEP_TBL[index];
        out_p[i] = valpred;
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

__attribute__((noinline))
static uint32_t enc_packed_c(const uint32_t *in_p, uint32_t *out_p, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    uint32_t acc = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t pw = in_p[i >> 1];
        int32_t samp = (i & 1u) ? ((int32_t)pw >> 16) : ((int32_t)(pw << 16) >> 16);
        int32_t diff = samp - valpred;
        int32_t sign = (diff < 0) ? 8 : 0;
        if (sign) diff = -diff;
        int32_t delta = sign, vpdiff = step >> 3;
        if (diff >= step) { delta |= 4; diff -= step; vpdiff += step; }
        int32_t sh = step >> 1;
        if (diff >= sh) { delta |= 2; diff -= sh; vpdiff += sh; }
        int32_t sq = step >> 2;
        if (diff >= sq) { delta |= 1; vpdiff += sq; }
        valpred = sign ? (valpred - vpdiff) : (valpred + vpdiff);
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;
        index += IDX_TBL[delta];
        if (index < 0) index = 0; else if (index > 88) index = 88;
        step = STEP_TBL[index];
        uint32_t bidx = (i >> 1) & 3u;
        uint32_t shift = (bidx << 3) + ((i & 1u) ? 0u : 4u);
        acc |= ((uint32_t)(delta & 0xF) << shift);
        if ((i & 7u) == 7u) { out_p[i >> 3] = acc; acc = 0; }
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

__attribute__((noinline))
static uint32_t dec_packed_c(const uint32_t *in_p, uint32_t *out_p, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    uint32_t pair = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t nw = in_p[i >> 3];
        uint32_t bidx = (i >> 1) & 3u;
        uint32_t shift = (bidx << 3) + ((i & 1u) ? 0u : 4u);
        int32_t delta = (int32_t)((nw >> shift) & 0xFu);
        int32_t sign = delta & 8;
        int32_t vpdiff = step >> 3;
        if (delta & 4) vpdiff += step;
        if (delta & 2) vpdiff += step >> 1;
        if (delta & 1) vpdiff += step >> 2;
        valpred = sign ? (valpred - vpdiff) : (valpred + vpdiff);
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;
        index += IDX_TBL[delta];
        if (index < 0) index = 0; else if (index > 88) index = 88;
        step = STEP_TBL[index];
        if ((i & 1u) == 0u) pair = (uint32_t)(valpred & 0xFFFF);
        else out_p[i >> 1] = pair | ((uint32_t)(valpred & 0xFFFF) << 16);
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

#define ONE_DEC_STEP(DELTA_EXPR, DST_VAR) do { \
    int32_t _d = (DELTA_EXPR); \
    int32_t _v = step >> 3; \
    if (_d & 4) _v += step; \
    if (_d & 2) _v += step >> 1; \
    if (_d & 1) _v += step >> 2; \
    valpred = (_d & 8) ? (valpred - _v) : (valpred + _v); \
    if (valpred > 32767) valpred = 32767; \
    else if (valpred < -32768) valpred = -32768; \
    index += IDX_TBL[_d]; \
    if (index < 0) index = 0; else if (index > 88) index = 88; \
    step = STEP_TBL[index]; \
    DST_VAR = valpred; \
} while (0)

__attribute__((noinline))
static uint32_t dec_unroll2_c(const uint32_t *in_p, uint32_t *out_p, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    for (uint32_t i = 0; i < n; i += 2) {
        uint32_t nw = in_p[i >> 3];
        uint32_t sh = ((i >> 1) & 3u) << 3;
        uint32_t bytev = (nw >> sh) & 0xFFu;
        int32_t s0, s1;
        ONE_DEC_STEP((int32_t)(bytev >> 4), s0);
        ONE_DEC_STEP((int32_t)(bytev & 0xFu), s1);
        out_p[i >> 1] = (uint32_t)(s0 & 0xFFFF) | ((uint32_t)(s1 & 0xFFFF) << 16);
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

int main(void) {
    /* Input PCM pre-loaded at 0x20008000 (int32_t[256]) by host test harness, or default speech_tri */
    volatile int32_t *ext_pcm = (volatile int32_t *)0x20008000u;
    uint32_t use_ext = MB[15];
    for (uint32_t i = 0; i < N_SAMP; ++i) {
        int32_t s;
        if (use_ext == 0x57415645u) {
            s = ext_pcm[i];
        } else {
            int32_t ph1 = (int32_t)(i & 63u);
            int32_t t1 = (ph1 < 16) ? ph1 : ((ph1 < 48) ? (32 - ph1) : (ph1 - 64));
            int32_t ph2 = (int32_t)(i & 255u);
            int32_t t2 = (ph2 < 64) ? ph2 : ((ph2 < 192) ? (128 - ph2) : (ph2 - 256));
            s = t1 * 300 + t2 * 96;
        }
        g_pcm_w[i] = s;
    }
    for (uint32_t i = 0; i < N_SAMP; i += 2) {
        g_pcm_p[i >> 1] = ((uint32_t)(g_pcm_w[i] & 0xFFFF)) | ((uint32_t)(g_pcm_w[i + 1] & 0xFFFF) << 16);
    }

    uint32_t t0, t1, r0, r1, r2, r3, r4;
    t0 = rdcycle(); r0 = enc_std_c(g_pcm_w, g_nib_w, N_SAMP); t1 = rdcycle(); EX[0] = t1 - t0; EX[1] = r0;
    t0 = rdcycle(); r1 = dec_std_c(g_nib_w, g_rec_w, N_SAMP); t1 = rdcycle(); EX[2] = t1 - t0; EX[3] = r1;
    t0 = rdcycle(); r2 = enc_packed_c(g_pcm_p, g_nib_p, N_SAMP); t1 = rdcycle(); EX[4] = t1 - t0; EX[5] = r2;
    t0 = rdcycle(); r3 = dec_packed_c(g_nib_p, g_rec_p, N_SAMP); t1 = rdcycle(); EX[6] = t1 - t0; EX[7] = r3;
    t0 = rdcycle(); r4 = dec_unroll2_c(g_nib_p, g_rec_p, N_SAMP); t1 = rdcycle(); EX[8] = t1 - t0; EX[9] = r4;

    MB[0] = 0x4144504Fu;
    MB[1] = (r0 == r1 && r0 == r2 && r2 == r3 && r3 == r4) ? 1u : 0u;
    MB[11] = 4u;
    return 0;
}
"""

OPT_CRT_S = r"""
    .section .text.init
    .globl _start
_start:
    li sp, 0x2000EE00
    call main
    nop
    nop
    nop
    nop
    .globl _park
_park:
    j _park
"""

OPT_LD = r"""
ENTRY(_start)
MEMORY {
    ROM (rx)  : ORIGIN = 0x00000000, LENGTH = 32K
    RAM (rwx) : ORIGIN = 0x20001000, LENGTH = 28K
}
SECTIONS {
    .text : { *(.text.init) *(.text*) *(.rodata*) } > ROM
    .data : { *(.data*) } > RAM AT > ROM
    .bss  : { *(.bss*) *(COMMON) } > RAM
}
"""


def run_c_opt_and_wave_sweep(vvp_std):
    opt_dir = OUT / "opt_compare"
    opt_dir.mkdir(parents=True, exist_ok=True)
    (opt_dir / "adpcm_opt.c").write_text(ADPCM_OPT_C, encoding="utf-8")
    (opt_dir / "crt.S").write_text(OPT_CRT_S, encoding="utf-8")
    (opt_dir / "link.ld").write_text(OPT_LD, encoding="utf-8")

    opt_results = []
    o2_bin = None
    o2_park = None
    for opt in ["-O1", "-O2", "-O3", "-Os"]:
        d = opt_dir / f"adpcm_{opt[1:]}"
        d.mkdir(exist_ok=True)
        elf = d / "a.elf"
        binf = d / "a.bin"
        disf = d / "a.dis"
        hexf = d / "a.hex"
        T.run_cmd([
            T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", opt,
            "-nostdlib", "-nostartfiles", "-ffreestanding", "-fno-builtin",
            "-T", str(opt_dir / "link.ld"),
            str(opt_dir / "crt.S"), str(opt_dir / "adpcm_opt.c"),
            "-o", str(elf),
        ])
        T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(elf), str(binf)])
        dis = T.run_cmd([T.PREFIX + "objdump", "-d", str(elf)])
        disf.write_text(dis, encoding="utf-8")
        # Find _park address
        nm = T.run_cmd([T.PREFIX + "nm", str(elf)])
        park_addr = None
        for ln in nm.splitlines():
            parts = ln.split()
            if len(parts) == 3 and parts[2] == "_park":
                park_addr = int(parts[0], 16)
        assert park_addr is not None
        T.write_hex_words(binf.read_bytes(), hexf, 4096)
        iss = T.run_iss(binf, 0, park_addr)
        rtl = T.run_rtl(vvp_std, hexf, 0, park_addr, max_cyc=200000)
        assert iss["err"] == 0 and rtl["ok_c"] and rtl["mb"][0] == 0x4144504F and rtl["mb"][1] == 1
        ex = rtl["ex"]
        opt_results.append({
            "opt": opt,
            "bin_bytes": binf.stat().st_size,
            "enc_std_c_cps": round(ex[0] / 256.0, 4),
            "dec_std_c_cps": round(ex[2] / 256.0, 4),
            "enc_packed_c_cps": round(ex[4] / 256.0, 4),
            "dec_packed_c_cps": round(ex[6] / 256.0, 4),
            "dec_unroll2_c_cps": round(ex[8] / 256.0, 4),
            "all_match": bool(rtl["mb"][1] == 1),
        })
        if opt == "-O2":
            o2_bin, o2_park = binf, park_addr

    # 6-waveform branch sensitivity sweep (using -O2 on ISS + std_c branch/inst counts, plus RTL!)
    waves256 = gen_waveforms(256)
    wave_results = []
    # We'll test each waveform by compiling a tiny wave-specialized variant at -O2 so RTL runs cleanly without init_bin
    for wname, pcm in waves256.items():
        wd = opt_dir / f"wave_{wname}"
        wd.mkdir(exist_ok=True)
        arr_txt = ", ".join(str(x) for x in pcm)
        wsrc = ADPCM_OPT_C.replace(
            "uint32_t use_ext = MB[15];",
            f"static const int32_t WDATA[256] = {{ {arr_txt} }}; uint32_t use_ext = 0x57415645u; (void)ext_pcm;"
        ).replace("s = ext_pcm[i];", "s = WDATA[i];")
        (wd / "w.c").write_text(wsrc, encoding="utf-8")
        elf = wd / "w.elf"
        binf = wd / "w.bin"
        hexf = wd / "w.hex"
        T.run_cmd([
            T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-O2",
            "-nostdlib", "-nostartfiles", "-ffreestanding", "-fno-builtin",
            "-T", str(opt_dir / "link.ld"),
            str(opt_dir / "crt.S"), str(wd / "w.c"),
            "-o", str(elf),
        ])
        T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(elf), str(binf)])
        nm = T.run_cmd([T.PREFIX + "nm", str(elf)])
        park_addr = [int(ln.split()[0], 16) for ln in nm.splitlines() if len(ln.split()) == 3 and ln.split()[2] == "_park"][0]
        T.write_hex_words(binf.read_bytes(), hexf, 4096)
        rtl = T.run_rtl(vvp_std, hexf, 0, park_addr, max_cyc=200000)
        assert rtl["ok_c"] and rtl["mb"][1] == 1
        ex = rtl["ex"]
        nibs, ev, ei = ima_encode_ref(pcm)
        dec_pcm, dv, di = ima_decode_ref(nibs)
        exp_state = ((ev & 0xFFFF) << 16) | ei
        assert ex[1] == exp_state and ex[3] == exp_state and ev == dv and ei == di
        wave_results.append({
            "waveform": wname,
            "enc_std_c_cps": round(ex[0] / 256.0, 4),
            "dec_std_c_cps": round(ex[2] / 256.0, 4),
            "enc_packed_c_cps": round(ex[4] / 256.0, 4),
            "dec_unroll2_c_cps": round(ex[8] / 256.0, 4),
            "final_valprev": ev,
            "final_index": ei,
        })
    return opt_results, wave_results


# ==============================================================================
# Part 2: Production Merged RevC Firmware (ADPCM Enc + Dec, 1,536 B, Pages 0-2)
# ==============================================================================
def make_adpcm_revc_asm(n_samples: int, rounds: int, target_size: int = 1536) -> str:
    # Pack IMA_STEP_TABLE[89] into 45 uint32 words (2 x 16-bit per word, pad 90th with 0)
    st = IMA_STEP_TABLE + [0]
    step_words = []
    for i in range(0, 90, 2):
        w = (st[i] & 0xFFFF) | ((st[i + 1] & 0xFFFF) << 16)
        assert w != 0xFFFFFFFF
        step_words.append(f"0x{w:08X}")
    # Index table 8 unique signed bytes (-1,-1,-1,-1,2,4,6,8) -> store as 2 uint32 words (signed bytes, replicated for 8..15)
    # Wait: use 4 words of 2 halfwords OR build 16-word table in SRAM directly using 2 words!
    # Even simpler: 8 values (-1,-1,-1,-1,2,4,6,8) -> store as 4 words (2 signed halfwords each) -> zero 0xFFFFFFFF!
    idx_pairs = [
        ((-1 & 0xFFFF) | ((-1 & 0xFFFF) << 16)),  #Wait: 0xFFFFFFFF!! AVOID 0xFFFFFFFF!
    ]
    # Clever! Store index deltas shifted by +1 (0,0,0,0,3,5,7,9) as 1 word (4 bits each): 0x97530000! Zero 0xFFFFFFFF!
    idx_packed = 0
    for k, val in enumerate(IMA_INDEX_TABLE[:8]):
        idx_packed |= ((val + 1) & 0xF) << (k * 4)
    assert idx_packed != 0xFFFFFFFF

    park_off = target_size - 12  # 0x5F4 for 1536 B
    return f"""
    .section .text
    .globl _start
_start:
    auipc s1, 0               # s1 = runtime entry_base (0x0 / 0x80000 / 0x100000)
    mv    s9, ra              # save initial ra snapshot
    lui   s0, 0x2000F         # s0 = 0x2000F000 (MB)
    addi  s2, s0, 0x100       # s2 = 0x2000F100 (EX)
    lui   t6, 0x20000         # base SRAM 0x20000000

    # Clear magic & mirror_magic, increment boot_seq, set stage=1
    sw    zero, 0(s0)
    sw    zero, 60(s0)
    sw    zero, 60(s2)
    lw    t0, 36(s0)
    addi  t0, t0, 1
    sw    t0, 36(s0)          # MB[9] boot_seq
    sw    s1, 4(s0)           # MB[1] entry_base
    li    t1, {n_samples}
    sw    t1, 8(s0)           # MB[2] N_SAMPLES
    li    t1, {rounds}
    sw    t1, 12(s0)          # MB[3] rounds_target
    sw    zero, 16(s0)        # MB[4] rounds_done
    li    t1, 1
    sw    t1, 44(s0)          # MB[11] stage=1
    sw    s9, 52(s0)          # MB[13] start_ra_snapshot

    # 1) Unpack STEP_TABLE[89] from Flash PC-rel to SRAM 0x20000100 (s3)
    addi  s3, t6, 0x100
    lla   t0, step_tbl_packed
    mv    t1, s3
    li    t2, 45
1:
    lw    t3, 0(t0)
    slli  t4, t3, 16
    srli  t4, t4, 16
    srli  t5, t3, 16
    sw    t4, 0(t1)
    sw    t5, 4(t1)
    addi  t0, t0, 4
    addi  t1, t1, 8
    addi  t2, t2, -1
    bnez  t2, 1b

    # 2) Unpack INDEX_TABLE[16] to SRAM 0x20000280 (s4) from 32-bit packed nibble word
    addi  s4, t6, 0x280
    li    t0, 0x{idx_packed:08X}
    mv    t1, s4
    li    t2, 8
2:
    andi  t3, t0, 0xF
    addi  t3, t3, -1
    sw    t3, 0(t1)
    sw    t3, 32(t1)          # mirror indices 8..15
    srli  t0, t0, 4
    addi  t1, t1, 4
    addi  t2, t2, -1
    bnez  t2, 2b

    # 3) Generate deterministic 8,000-sample smooth multi-harmonic PCM into SRAM 0x20000400 (s5)
    #    Packed 2 signed 16-bit samples per word (4,000 words = 16,000 B)
    addi  s5, t6, 0x400
    mv    t0, s5
    li    t1, 0               # i = 0..N-1
    li    t2, {n_samples}
    li    a6, 0               # rolling input_pcm_xor_chk
    li    a4, 300
    li    a5, 96
    li    t6, 0xFFFF
gen_loop:
    # sample i -> a0
    andi  t3, t1, 63
    li    t4, 16
    blt   t3, t4, 10f
    li    t4, 48
    blt   t3, t4, 11f
    addi  t3, t3, -64
    j     12f
11:
    li    t4, 32
    sub   t3, t4, t3
10:
12:
    mul   a0, t3, a4
    andi  t3, t1, 255
    li    t4, 64
    blt   t3, t4, 13f
    li    t4, 192
    blt   t3, t4, 14f
    addi  t3, t3, -256
    j     15f
14:
    li    t4, 128
    sub   t3, t4, t3
13:
15:
    mul   t3, t3, a5
    add   a0, a0, t3
    and   a0, a0, t6          # low 16 bits

    # pack even/odd
    andi  t3, t1, 1
    bnez  t3, gen_odd
    mv    a1, a0
    j     gen_next
gen_odd:
    slli  a0, a0, 16
    or    a1, a1, a0
    sw    a1, 0(t0)
    addi  t0, t0, 4
    slli  t3, a6, 1
    srli  t4, a6, 31
    or    a6, t3, t4
    xor   a6, a6, a1
gen_next:
    addi  t1, t1, 1
    blt   t1, t2, gen_loop
    sw    a6, 56(s2)          # EX[14] input_pcm_xor_chk

    # Buffer bases:
    #   s5 = 0x20000400 (PCM in,  16,000 B)
    #   s6 = 0x20004400 (ADPCM,    4,000 B)
    #   s7 = 0x20005400 (PCM out, 16,000 B)
    lui   s6, 0x20004
    addi  s6, s6, 0x400
    lui   s7, 0x20005
    addi  s7, s7, 0x400

    li    t0, 2
    sw    t0, 44(s0)          # stage=2 (Encoding)

    # =========================================================================
    # PHASE 1: STANDARD IMA-ADPCM ENCODING (N_SAMPLES x ROUNDS)
    # =========================================================================
    rdcycle s8                # enc_cyc_start
    li    s10, 0              # enc_round = 0
    li    s11, {rounds}
    li    a7, 32767
    li    a6, -32768
enc_round_loop:
    li    a0, 0               # valpred = 0
    li    a1, 0               # index = 0
    li    a2, 7               # step = STEP_TABLE[0] = 7
    mv    t0, s5              # in_ptr (word-packed 2 samples/word)
    mv    t1, s6              # out_ptr (word-packed 8 nibbles/word)
    li    t2, {n_samples // 8}  # outer count: 8 samples per output word

enc_w8_loop:
    li    a3, 0               # packed 8-nibble accumulator
    li    t6, 0               # shift = 0, 8, 16, 24 (4 pairs = 8 samples)
enc_pair_loop:
    lw    a4, 0(t0)           # load 2 signed 16-bit PCM samples
    addi  t0, t0, 4

    # --- Sample 0 (low 16 bits, sign-extended) ---
    slli  t3, a4, 16
    srai  t3, t3, 16
    sub   t3, t3, a0          # diff = sample - valpred
    li    t4, 0               # delta = 0
    bgez  t3, 20f
    li    t4, 8               # sign = 8
    neg   t3, t3              # diff = -diff
20:
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, 21f
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
21:
    srli  a5, a2, 1           # step >> 1
    blt   t3, a5, 22f
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
22:
    srli  a5, a2, 2           # step >> 2
    blt   t3, a5, 23f
    ori   t4, t4, 1
    add   t5, t5, a5
23:
    andi  a5, t4, 8
    beqz  a5, 24f
    sub   a0, a0, t5
    bge   a0, a6, 25f
    mv    a0, a6
    j     25f
24:
    add   a0, a0, t5
    ble   a0, a7, 25f
    mv    a0, a7
25:
    slli  a5, t4, 2
    add   a5, s4, a5
    lw    a5, 0(a5)
    add   a1, a1, a5
    bgez  a1, 26f
    li    a1, 0
    j     27f
26:
    li    a5, 88
    ble   a1, a5, 27f
    li    a1, 88
27:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)           # next step
    slli  t4, t4, 4           # high nibble of byte
    mv    t5, t4              # save byte_hi in t5 temporarily? wait: pack after sample 1 using s9!
    mv    s9, t4

    # --- Sample 1 (high 16 bits, sign-extended) ---
    srai  t3, a4, 16
    sub   t3, t3, a0
    li    t4, 0
    bgez  t3, 30f
    li    t4, 8
    neg   t3, t3
30:
    srli  t5, a2, 3
    blt   t3, a2, 31f
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
31:
    srli  a5, a2, 1
    blt   t3, a5, 32f
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
32:
    srli  a5, a2, 2
    blt   t3, a5, 33f
    ori   t4, t4, 1
    add   t5, t5, a5
33:
    andi  a5, t4, 8
    beqz  a5, 34f
    sub   a0, a0, t5
    bge   a0, a6, 35f
    mv    a0, a6
    j     35f
34:
    add   a0, a0, t5
    ble   a0, a7, 35f
    mv    a0, a7
35:
    slli  a5, t4, 2
    add   a5, s4, a5
    lw    a5, 0(a5)
    add   a1, a1, a5
    bgez  a1, 36f
    li    a1, 0
    j     37f
36:
    li    a5, 88
    ble   a1, a5, 37f
    li    a1, 88
37:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    or    t4, t4, s9          # byte = (hi_nib << 4) | lo_nib
    sll   t4, t4, t6
    or    a3, a3, t4
    addi  t6, t6, 8
    li    a5, 32
    blt   t6, a5, enc_pair_loop

    sw    a3, 0(t1)
    addi  t1, t1, 4
    addi  t2, t2, -1
    bnez  t2, enc_w8_loop

    addi  s10, s10, 1
    blt   s10, s11, enc_round_loop
    rdcycle t0                # enc_cyc_end
    sub   t1, t0, s8          # enc_cyc_delta

    # Save Encoding results into MB and EX[0..5]
    sw    s10, 16(s0)         # MB[4] rounds_done (80)
    sw    s8,  24(s0)         # MB[6] enc_cyc_start
    sw    t0,  28(s0)         # MB[7] enc_cyc_end
    sw    t1,  32(s0)         # MB[8] enc_cyc_delta
    sw    s10, 0(s2)          # EX[0] enc_rounds_done
    sw    s8,  4(s2)          # EX[1] enc_cyc_start
    sw    t0,  8(s2)          # EX[2] enc_cyc_end
    sw    t1,  12(s2)         # EX[3] enc_cyc_delta
    sw    a0,  16(s2)         # EX[4] enc_final_valprev
    sw    a1,  20(s2)         # EX[5] enc_final_index

    li    t0, 3
    sw    t0, 44(s0)          # stage=3 (Decoding)

    # =========================================================================
    # PHASE 2: STANDARD IMA-ADPCM DECODING (N_SAMPLES x ROUNDS)
    # =========================================================================
    rdcycle s8                # dec_cyc_start
    li    s10, 0
    li    s11, {rounds}
dec_round_loop:
    li    a0, 0               # valpred = 0
    li    a1, 0               # index = 0
    li    a2, 7               # step = 7
    mv    t0, s6              # in_ptr (ADPCM 1,000 words)
    mv    t1, s7              # out_ptr (PCM 4,000 words)
    li    t2, {n_samples // 8}

dec_w8_loop:
    lw    a3, 0(t0)           # load 8 nibbles (4 bytes)
    addi  t0, t0, 4
    li    t6, 4               # 4 byte pairs
dec_pair_loop:
    # --- Sample 0: high nibble of low byte of a3 ---
    srli  t4, a3, 4
    andi  t4, t4, 0xF
    srli  t5, a2, 3           # vpdiff = step >> 3
    andi  a5, t4, 4
    beqz  a5, 40f
    add   t5, t5, a2
40:
    andi  a5, t4, 2
    beqz  a5, 41f
    srli  a5, a2, 1
    add   t5, t5, a5
41:
    andi  a5, t4, 1
    beqz  a5, 42f
    srli  a5, a2, 2
    add   t5, t5, a5
42:
    andi  a5, t4, 8
    beqz  a5, 43f
    sub   a0, a0, t5
    bge   a0, a6, 44f
    mv    a0, a6
    j     44f
43:
    add   a0, a0, t5
    ble   a0, a7, 44f
    mv    a0, a7
44:
    slli  a5, t4, 2
    add   a5, s4, a5
    lw    a5, 0(a5)
    add   a1, a1, a5
    bgez  a1, 45f
    li    a1, 0
    j     46f
45:
    li    a5, 88
    ble   a1, a5, 46f
    li    a1, 88
46:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)
    slli  s9, a0, 16
    srli  s9, s9, 16          # low 16-bit sample 0

    # --- Sample 1: low nibble of low byte of a3 ---
    andi  t4, a3, 0xF
    srli  a3, a3, 8           # advance to next byte
    srli  t5, a2, 3
    andi  a5, t4, 4
    beqz  a5, 50f
    add   t5, t5, a2
50:
    andi  a5, t4, 2
    beqz  a5, 51f
    srli  a5, a2, 1
    add   t5, t5, a5
51:
    andi  a5, t4, 1
    beqz  a5, 52f
    srli  a5, a2, 2
    add   t5, t5, a5
52:
    andi  a5, t4, 8
    beqz  a5, 53f
    sub   a0, a0, t5
    bge   a0, a6, 54f
    mv    a0, a6
    j     54f
53:
    add   a0, a0, t5
    ble   a0, a7, 54f
    mv    a0, a7
54:
    slli  a5, t4, 2
    add   a5, s4, a5
    lw    a5, 0(a5)
    add   a1, a1, a5
    bgez  a1, 55f
    li    a1, 0
    j     56f
55:
    li    a5, 88
    ble   a1, a5, 56f
    li    a1, 88
56:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    slli  t5, a0, 16
    or    t5, t5, s9
    sw    t5, 0(t1)
    addi  t1, t1, 4
    addi  t6, t6, -1
    bnez  t6, dec_pair_loop

    addi  t2, t2, -1
    bnez  t2, dec_w8_loop

    addi  s10, s10, 1
    blt   s10, s11, dec_round_loop
    rdcycle t0                # dec_cyc_end
    sub   t1, t0, s8          # dec_cyc_delta

    # Save Decoding results into EX[6..11]
    sw    s10, 24(s2)         # EX[6] dec_rounds_done
    sw    s8,  28(s2)         # EX[7] dec_cyc_start
    sw    t0,  32(s2)         # EX[8] dec_cyc_end
    sw    t1,  36(s2)         # EX[9] dec_cyc_delta
    sw    a0,  40(s2)         # EX[10] dec_final_valprev
    sw    a1,  44(s2)         # EX[11] dec_final_index

    # Compute rolling checksums over full ADPCM output (1,000 words) and full decoded PCM (4,000 words)
    mv    t0, s6
    li    t2, {n_samples // 8}
    li    a3, 0
60:
    lw    t3, 0(t0)
    slli  t4, a3, 1
    srli  t5, a3, 31
    or    a3, t4, t5
    xor   a3, a3, t3
    addi  t0, t0, 4
    addi  t2, t2, -1
    bnez  t2, 60b
    sw    a3, 48(s2)          # EX[12] enc_out_xor_chk
    sw    a3, 20(s0)          # MB[5] result_word = enc_out_xor_chk

    mv    t0, s7
    li    t2, {n_samples // 2}
    li    a3, 0
61:
    lw    t3, 0(t0)
    slli  t4, a3, 1
    srli  t5, a3, 31
    or    a3, t4, t5
    xor   a3, a3, t3
    addi  t0, t0, 4
    addi  t2, t2, -1
    bnez  t2, 61b
    sw    a3, 52(s2)          # EX[13] dec_out_xor_chk

    # Finalize RevC mailbox
    lw    t0, 36(s0)          # boot_seq
    sw    t0, 40(s0)          # MB[10] result_seq == boot_seq
    li    t0, 4
    sw    t0, 44(s0)          # MB[11] stage=4
    li    t0, 0x{park_off:X}
    add   t0, s1, t0
    sw    t0, 48(s0)          # MB[12] park_addr
    rdcycle t0
    sw    t0, 56(s0)          # MB[14] pre_park_cyc
    li    t0, 0x41445032      # "ADP2"
    sw    t0, 60(s0)          # MB[15] mirror_magic
    sw    t0, 60(s2)          # EX[15] secondary mirror_magic
    sw    t0, 0(s0)           # MB[0] complete_magic

    j     park_entry

    .section .rodata.tbl,"a"
    .balign 4
step_tbl_packed:
    .word {", ".join(step_words)}

    .section .text.park,"ax"
park_entry:
    jal   ra, .+4
    j     .
    j     .
    j     .
"""


def build_revc(name: str, n_samples: int, rounds: int, target_size: int = 1536):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    asm_p = d / f"{name}.S"
    elf_p = d / f"{name}.elf"
    bin_p = d / f"{name}.bin"
    dis_p = d / f"{name}.dis"
    hex_p = d / f"{name}.hex"
    ld_p = d / "revc.ld"
    asm_p.write_text(make_adpcm_revc_asm(n_samples, rounds, target_size), encoding="utf-8")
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
    print("[1/5] Generating Python IMA-ADPCM reference across 6 waveforms + 8000-sample prod wave...")
    waves8k = gen_waveforms(8000)
    wave_refs = {}
    for wname, pcm in waves8k.items():
        nibs, ev, ei = ima_encode_ref(pcm)
        dec_pcm, dv, di = ima_decode_ref(nibs)
        assert ev == dv and ei == di
        sig_e = sum(s * s for s in pcm)
        err_e = sum((d - s) * (d - s) for d, s in zip(dec_pcm, pcm))
        snr_db = (10.0 * math.log10(sig_e / err_e)) if (sig_e > 0 and err_e > 0) else None
        in_b = pack_pcm_words(pcm)
        enc_b = pack_nibbles_words(nibs)
        dec_b = pack_pcm_words(dec_pcm)
        wave_refs[wname] = {
            "n_samples": len(pcm),
            "in_sha256": T.sha256_bytes(in_b),
            "enc_sha256": T.sha256_bytes(enc_b),
            "dec_sha256": T.sha256_bytes(dec_b),
            "in_chk": f"0x{rolling_word_chk(in_b):08X}",
            "enc_chk": f"0x{rolling_word_chk(enc_b):08X}",
            "dec_chk": f"0x{rolling_word_chk(dec_b):08X}",
            "final_valprev": ev,
            "final_index": ei,
            "snr_db": round(snr_db, 2) if snr_db is not None else None,
        }
    prod_ref = wave_refs["speech_tri"]
    print(f"  Prod 8,000-sample speech_tri: valprev={prod_ref['final_valprev']} idx={prod_ref['final_index']} SNR={prod_ref['snr_db']} dB")
    print(f"  enc_sha256={prod_ref['enc_sha256']}")
    print(f"  dec_sha256={prod_ref['dec_sha256']}")

    print("[2/5] Compiling Dual-RTL simulation binaries...")
    vvps = T.compile_dual_rtl_vvp()
    vvp_std, vvp_tag = vvps["tinyriscv_std"], vvps["fanglongrui_tag"]

    print("[3/5] Running C -O1/-O2/-O3/-Os optimization sweep & 6-waveform branch sweep...")
    opt_results, wave_results = run_c_opt_and_wave_sweep(vvp_std)
    for r in opt_results:
        print(f"  C {r['opt']}: enc_std={r['enc_std_c_cps']} dec_std={r['dec_std_c_cps']} enc_pk={r['enc_packed_c_cps']} dec_u2={r['dec_unroll2_c_cps']} ({r['bin_bytes']} B)")

    print("[4/5] Building production merged RevC firmware (8,000 samples x 80 rounds, 2,048 B = Pages 0..3)...")
    prod_d, prod_bin, prod_hex, audit = build_revc("adpcm_encdec_revC_r80_n8000", 8000, 80, 2048)
    print("  Static audit:", json.dumps(audit))
    assert audit["all_ok"], f"RevC static audit FAILED: {audit}"

    # 3-base full-scale 8000 x 80 ISS check + full output SHA-256 dump check
    iss_3base = {}
    for base in [0x0, 0x80000, 0x100000]:
        enc_dump = prod_d / f"iss_enc_{base:x}.bin"
        dec_dump = prod_d / f"iss_dec_{base:x}.bin"
        res_e = T.run_iss(prod_bin, base, 0x7F4, dump_addr=0x20004400, dump_len=4000, dump_out=enc_dump)
        res_d = T.run_iss(prod_bin, base, 0x7F4, dump_addr=0x20005400, dump_len=16000, dump_out=dec_dump)
        assert res_e["err"] == 0 and res_e["mb"][0] == 0x41445032 and res_e["mb"][15] == 0x41445032
        assert res_e["mb"][9] == res_e["mb"][10] and res_e["mb"][11] == 4
        assert res_e["ex"][0] == 80 and res_e["ex"][6] == 80
        assert T.sha256_file(enc_dump) == prod_ref["enc_sha256"], "ENC 4000B SHA mismatch!"
        assert T.sha256_file(dec_dump) == prod_ref["dec_sha256"], "DEC 16000B SHA mismatch!"
        assert f"0x{res_e['ex'][12]:08X}" == prod_ref["enc_chk"]
        assert f"0x{res_e['ex'][13]:08X}" == prod_ref["dec_chk"]
        assert f"0x{res_e['ex'][14]:08X}" == prod_ref["in_chk"]
        iss_3base[f"0x{base:08X}"] = {
            "ok": True,
            "total_insts": res_e["insts"],
            "loads": res_e["loads"],
            "stores": res_e["stores"],
            "enc_insts": res_e["ex"][3],
            "dec_insts": res_e["ex"][9],
            "enc_ips": round(res_e["ex"][3] / 640000.0, 4),
            "dec_ips": round(res_e["ex"][9] / 640000.0, 4),
            "enc_sha256": T.sha256_file(enc_dump),
            "dec_sha256": T.sha256_file(dec_dump),
        }
    print("  3-base full 8000x80 ISS PASS! enc_ips=", iss_3base["0x00000000"]["enc_ips"], "dec_ips=", iss_3base["0x00000000"]["dec_ips"])

    print("[5/5] Running Dual-RTL representative verification (256 r1-r3 3-base + 8000 r1 full-frame)...")
    _, _, h256_r1, _ = build_revc("rtl_n256_r1", 256, 1, 2048)
    _, _, h256_r2, _ = build_revc("rtl_n256_r2", 256, 2, 2048)
    _, _, h256_r3, _ = build_revc("rtl_n256_r3", 256, 3, 2048)
    _, _, h8k_r1, _ = build_revc("rtl_n8000_r1", 8000, 1, 2048)

    dual_rtl = {}
    for rtl_name, vvp in [("tinyriscv_std", vvp_std), ("fanglongrui_tag", vvp_tag)]:
        rdict = {}
        for base in [0x0, 0x80000, 0x100000]:
            r = T.run_rtl(vvp, h256_r1, base, 0x7F4, max_cyc=200000)
            assert r["ok"] and r["mb"][0] == 0x41445032 and r["mb"][11] == 4
            rdict[f"n256_r1_0x{base:x}"] = {"ok": True, "enc_cyc": r["ex"][3], "dec_cyc": r["ex"][9]}
        r2 = T.run_rtl(vvp, h256_r2, 0x0, 0x7F4, max_cyc=200000)
        r3 = T.run_rtl(vvp, h256_r3, 0x0, 0x7F4, max_cyc=250000)
        assert r2["ok"] and r3["ok"]
        # Verify exact linearity
        e1 = rdict["n256_r1_0x0"]["enc_cyc"]
        d1 = rdict["n256_r1_0x0"]["dec_cyc"]
        de12, de23 = r2["ex"][3] - e1, r3["ex"][3] - r2["ex"][3]
        dd12, dd23 = r2["ex"][9] - d1, r3["ex"][9] - r2["ex"][9]
        assert de12 == de23 and dd12 == dd23, f"Non-linear RTL: {de12} vs {de23}, {dd12} vs {dd23}"
        rdict["n256_r2"] = {"enc_cyc": r2["ex"][3], "dec_cyc": r2["ex"][9]}
        rdict["n256_r3"] = {"enc_cyc": r3["ex"][3], "dec_cyc": r3["ex"][9]}
        # Full 8,000-sample r1 on both RTLs!
        r8k = T.run_rtl(vvp, h8k_r1, 0x0, 0x7F4, max_cyc=2500000)
        assert r8k["ok"] and r8k["mb"][0] == 0x41445032 and f"0x{r8k['ex'][12]:08X}" == prod_ref["enc_chk"] and f"0x{r8k['ex'][13]:08X}" == prod_ref["dec_chk"]
        rdict["n8000_r1"] = {
            "ok": True,
            "enc_cyc": r8k["ex"][3],
            "dec_cyc": r8k["ex"][9],
            "enc_cps": round(r8k["ex"][3] / 8000.0, 6),
            "dec_cps": round(r8k["ex"][9] / 8000.0, 6),
            "enc_chk": f"0x{r8k['ex'][12]:08X}",
            "dec_chk": f"0x{r8k['ex'][13]:08X}",
        }
        dual_rtl[rtl_name] = rdict
        print(f"  [{rtl_name}] n8000_r1 PASS: enc={r8k['ex'][3]} ({r8k['ex'][3]/8000:.4f} cyc/s), dec={r8k['ex'][9]} ({r8k['ex'][9]/8000:.4f} cyc/s)")

    # Exact 80-round extrapolation from n256 r1/r2/r3 overhead + n8000 r1
    # Per-round diff: (r2 - r1) - r1 = loop_overhead_delta
    e_r1_8k = dual_rtl["tinyriscv_std"]["n8000_r1"]["enc_cyc"]
    d_r1_8k = dual_rtl["tinyriscv_std"]["n8000_r1"]["dec_cyc"]
    e_delta_ovh = (dual_rtl["tinyriscv_std"]["n256_r2"]["enc_cyc"] - dual_rtl["tinyriscv_std"]["n256_r1_0x0"]["enc_cyc"]) - dual_rtl["tinyriscv_std"]["n256_r1_0x0"]["enc_cyc"]
    d_delta_ovh = (dual_rtl["tinyriscv_std"]["n256_r2"]["dec_cyc"] - dual_rtl["tinyriscv_std"]["n256_r1_0x0"]["dec_cyc"]) - dual_rtl["tinyriscv_std"]["n256_r1_0x0"]["dec_cyc"]
    enc_80_extrap = e_r1_8k + 79 * (e_r1_8k + e_delta_ovh)
    dec_80_extrap = d_r1_8k + 79 * (d_r1_8k + d_delta_ovh)
    tot_cyc = enc_80_extrap + dec_80_extrap + 300000
    est_sec = tot_cyc / F_REAL_HZ

    summary = {
        "wave_refs_8000": wave_refs,
        "prod_ref": prod_ref,
        "opt_results_256": opt_results,
        "wave_sensitivity_O2_256": wave_results,
        "prod_audit": audit,
        "iss_prod_3base": iss_3base,
        "dual_rtl": dual_rtl,
        "rtl_80round_extrap": {
            "enc_cycles": enc_80_extrap,
            "enc_cps": round(enc_80_extrap / 640000.0, 6),
            "dec_cycles": dec_80_extrap,
            "dec_cps": round(dec_80_extrap / 640000.0, 6),
            "est_total_sec_at_1p08265MHz": round(est_sec, 2),
        },
    }
    (OUT / "adpcm_offline_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[ADPCM OFFLINE PASS] 80-round extrap: ENC={enc_80_extrap:,} ({enc_80_extrap/640000:.4f} cyc/s vs paper 45), DEC={dec_80_extrap:,} ({dec_80_extrap/640000:.4f} cyc/s vs paper 42), est={est_sec:.1f}s @ 1.08265 MHz")


if __name__ == "__main__":
    main()
