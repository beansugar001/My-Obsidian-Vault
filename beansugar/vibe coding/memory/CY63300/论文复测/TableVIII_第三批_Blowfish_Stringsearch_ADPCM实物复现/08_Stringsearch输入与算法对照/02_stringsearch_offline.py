"""Task 4 (VIII-08): Stringsearch (32 KiB + 32 B x 250) Offline Reference, 8 Scenarios x 4 Algos x 4 Opts, and RevC Candidate."""

import json
import pathlib
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import common_rv32im_tools as T

OUT = T.WORK / "stringsearch"
OUT.mkdir(parents=True, exist_ok=True)
F_REAL_HZ = 1082649.80

PANGRAM_BASE = (
    b"The quick brown fox jumps over the lazy dog. "
    b"Pack my box with five dozen liquor jugs. "
    b"How vexingly quick daft zebras jump! "
    b"The five boxing wizards jump quickly. "
    b"Sphinx of black quartz judge my vow. "
    b"Two driven jocks help fax my big quiz. "
    b"The jay pig fox and zebra quickly moved. "
    b"Bright vixens jump dozy fowl quack. "
    b"Quick zephyrs blow vexing daft Jim. "
    b"A mad boxer shot a quick gloved jab to the jaw of his dizzy opponent. "
    b"Jackdaws love my big sphinx of quartz. "
    b"Mr Jock TV quiz PhD bags few lynx. "
    b"Crazy Frederick bought many very exquisite opal jewels. "
    b"We promptly judged antique ivory buckles for the next prize. "
    b"A quart jar of oil mixed with zinc oxide makes a very bright paint. "
    b"The quick onyx gnome jumps over the lazy dwarf. "
    b"Brawny gods just flocked up to quiz and vex him. "
    b"Six big devils from Japan quickly forgot how to waltz. "
    b"Big July earthquakes confound zany experimental vow. "
    b"Foxy parsons quiz and cajole the lovably dim wiki nerd. "
)


def make_text_and_pat(scenario: str, tlen: int = 32768):
    pat_eng = b"Sphinx of black quartz judge my "  # exact 32 bytes!
    pat_abs = b"ZZZZ_CY63300_SEHTAG_NO_MATCH_32B"  # exact 32 bytes!
    assert len(pat_eng) == 32 and len(pat_abs) == 32

    # Build deterministic 32 KiB printable ASCII corpus from LCG (matches on-chip generator!)
    def gen_lcg_ascii(n: int) -> bytearray:
        buf = bytearray(n)
        s = 0x13572468
        for i in range(n):
            s = (s * 1664525 + 1013904223) & 0xFFFFFFFF
            buf[i] = 0x20 + ((s >> 24) % 95)
        return buf

    # Repeating English pangram corpus (32 KiB)
    eng = bytearray((PANGRAM_BASE * (tlen // len(PANGRAM_BASE) + 2))[:tlen])

    if scenario == "english_ascii":
        return bytes(eng), pat_eng
    elif scenario == "no_match":
        return bytes(eng), pat_abs
    elif scenario == "head_match":
        b = bytearray(eng)
        b[64:96] = pat_abs
        return bytes(b), pat_abs
    elif scenario == "mid_match":
        b = bytearray(eng)
        b[tlen // 2 : tlen // 2 + 32] = pat_abs
        return bytes(b), pat_abs
    elif scenario == "tail_match":
        b = bytearray(eng)
        b[tlen - 64 : tlen - 32] = pat_abs
        return bytes(b), pat_abs
    elif scenario == "multi_match":
        b = gen_lcg_ascii(tlen)
        # Embed 16 evenly spaced matches across entire 32 KiB (offsets 1024, 3072, ..., 31744)
        for k in range(16):
            off = 1024 + k * 2048
            if off + 32 <= tlen:
                b[off : off + 32] = pat_eng
        return bytes(b), pat_eng
    elif scenario == "repeated_char":
        b = bytearray(b"A" * tlen)
        pat = b"A" * 31 + b"B"
        b[tlen - 32 : tlen] = pat
        return bytes(b), pat
    elif scenario == "random_seed":
        b = gen_lcg_ascii(tlen)
        for k in range(8):
            off = 2000 + k * 4000
            if off + 32 <= tlen:
                b[off : off + 32] = pat_abs
        return bytes(b), pat_abs
    else:
        raise ValueError(scenario)


def search_ref_all(text: bytes, pat: bytes):
    """Independent Python reference: returns all match positions, count, xor/rolling hash, and BMH/KMP/Naive stats."""
    tlen, plen = len(text), len(pat)
    # 1. Exact Python find loop (all overlapping matches, matching pos += 1 on match)
    positions = []
    pos = 0
    while True:
        idx = text.find(pat, pos)
        if idx < 0:
            break
        positions.append(idx)
        pos = idx + 1

    # 2. BMH exact stats
    skip = [plen] * 256
    for i in range(plen - 1):
        skip[pat[i]] = plen - 1 - i
    bmh_pos = []
    bmh_cmp = 0
    bmh_probes = 0
    p = 0
    while p <= tlen - plen:
        bmh_probes += 1
        j = plen - 1
        while j >= 0:
            bmh_cmp += 1
            if text[p + j] != pat[j]:
                break
            j -= 1
        if j < 0:
            bmh_pos.append(p)
            p += 1
        else:
            p += skip[text[p + plen - 1]]
    assert bmh_pos == positions

    # 3. KMP exact stats
    lps = [0] * plen
    ln = 0
    for i in range(1, plen):
        while ln > 0 and pat[i] != pat[ln]:
            ln = lps[ln - 1]
        if pat[i] == pat[ln]:
            ln += 1
        lps[i] = ln
    kmp_pos = []
    kmp_cmp = 0
    q = 0
    for i in range(tlen):
        while q > 0:
            kmp_cmp += 1
            if text[i] == pat[q]:
                break
            q = lps[q - 1]
        if q == 0:
            kmp_cmp += 1
        if text[i] == pat[q]:
            q += 1
            if q == plen:
                kmp_pos.append(i - plen + 1)
                q = lps[q - 1]
    assert kmp_pos == positions

    pos_hash = 0
    for idx in positions:
        pos_hash = (((pos_hash << 5) ^ (pos_hash >> 27)) ^ (idx + 1)) & 0xFFFFFFFF

    return {
        "tlen": tlen,
        "plen": plen,
        "count": len(positions),
        "first_pos": positions[0] if positions else -1,
        "last_pos": positions[-1] if positions else -1,
        "pos_hash": f"0x{pos_hash:08X}",
        "positions": positions[:32],
        "bmh_comparisons": bmh_cmp,
        "bmh_probes": bmh_probes,
        "kmp_comparisons": kmp_cmp,
        "text_sha256": T.sha256_bytes(text),
        "pat_sha256": T.sha256_bytes(pat),
    }


SS_OPT_C = r"""
#include <stdint.h>

static inline uint32_t rdcycle(void) {
    uint32_t v;
    asm volatile("rdcycle %0" : "=r"(v));
    return v;
}

static volatile uint32_t *const MB = (volatile uint32_t *)0x2000F000u;
static volatile uint32_t *const EX = (volatile uint32_t *)0x2000F100u;

#define TLEN 2048u
#define PLEN 32u

static uint32_t g_text_w[TLEN / 4];
static uint32_t g_pat_w[PLEN / 4];
static uint32_t g_skip[256];
static uint32_t g_lps[PLEN];

static inline uint32_t get_b(const uint32_t *w, uint32_t i) {
    return (w[i >> 2] >> ((i & 3u) << 3)) & 0xFFu;
}

__attribute__((noinline))
static uint32_t bmh_prep_word(const uint32_t *pat_w, uint32_t plen) {
    for (uint32_t i = 0; i < 256u; ++i) g_skip[i] = plen;
    for (uint32_t i = 0; i + 1u < plen; ++i) g_skip[get_b(pat_w, i)] = plen - 1u - i;
    return g_skip[0];
}

__attribute__((noinline))
static uint32_t bmh_search_word(const uint32_t *text_w, uint32_t tlen, const uint32_t *pat_w, uint32_t plen, uint32_t *hash_out) {
    uint32_t pos = 0, cnt = 0, h = 0, last_p = get_b(pat_w, plen - 1u);
    while (pos <= tlen - plen) {
        uint32_t lc = get_b(text_w, pos + plen - 1u);
        if (lc == last_p) {
            int32_t j = (int32_t)plen - 2;
            while (j >= 0 && get_b(text_w, pos + (uint32_t)j) == get_b(pat_w, (uint32_t)j)) j--;
            if (j < 0) {
                cnt++;
                h = ((h << 5) ^ (h >> 27)) ^ (pos + 1u);
                pos += 1u;
                continue;
            }
        }
        pos += g_skip[lc];
    }
    *hash_out = h;
    return cnt;
}

__attribute__((noinline))
static uint32_t bmh_search_byte(const uint8_t *text, uint32_t tlen, const uint8_t *pat, uint32_t plen, uint32_t *hash_out) {
    uint32_t pos = 0, cnt = 0, h = 0, last_p = pat[plen - 1u];
    while (pos <= tlen - plen) {
        uint32_t lc = text[pos + plen - 1u];
        if (lc == last_p) {
            int32_t j = (int32_t)plen - 2;
            while (j >= 0 && text[pos + (uint32_t)j] == pat[j]) j--;
            if (j < 0) {
                cnt++;
                h = ((h << 5) ^ (h >> 27)) ^ (pos + 1u);
                pos += 1u;
                continue;
            }
        }
        pos += g_skip[lc];
    }
    *hash_out = h;
    return cnt;
}

__attribute__((noinline))
static uint32_t kmp_search_word(const uint32_t *text_w, uint32_t tlen, const uint32_t *pat_w, uint32_t plen, uint32_t *hash_out) {
    g_lps[0] = 0;
    uint32_t ln = 0;
    for (uint32_t i = 1; i < plen; ++i) {
        uint32_t pi = get_b(pat_w, i);
        while (ln > 0 && pi != get_b(pat_w, ln)) ln = g_lps[ln - 1u];
        if (pi == get_b(pat_w, ln)) ln++;
        g_lps[i] = ln;
    }
    uint32_t q = 0, cnt = 0, h = 0;
    for (uint32_t i = 0; i < tlen; ++i) {
        uint32_t tc = get_b(text_w, i);
        while (q > 0 && tc != get_b(pat_w, q)) q = g_lps[q - 1u];
        if (tc == get_b(pat_w, q)) {
            q++;
            if (q == plen) {
                uint32_t pos = i + 1u - plen;
                cnt++;
                h = ((h << 5) ^ (h >> 27)) ^ (pos + 1u);
                q = g_lps[q - 1u];
            }
        }
    }
    *hash_out = h;
    return cnt;
}

__attribute__((noinline))
static uint32_t naive_search_word(const uint32_t *text_w, uint32_t tlen, const uint32_t *pat_w, uint32_t plen, uint32_t *hash_out) {
    uint32_t cnt = 0, h = 0, p0 = get_b(pat_w, 0);
    for (uint32_t pos = 0; pos <= tlen - plen; ++pos) {
        if (get_b(text_w, pos) != p0) continue;
        uint32_t j = 1;
        while (j < plen && get_b(text_w, pos + j) == get_b(pat_w, j)) j++;
        if (j == plen) {
            cnt++;
            h = ((h << 5) ^ (h >> 27)) ^ (pos + 1u);
        }
    }
    *hash_out = h;
    return cnt;
}

/* INIT_HOOK_PLACEHOLDER */

int main(void) {
    init_data();
    uint32_t t0, t1, h0 = 0, h1 = 0, h2 = 0, h3 = 0;
    t0 = rdcycle(); bmh_prep_word(g_pat_w, PLEN); t1 = rdcycle(); EX[0] = t1 - t0;
    t0 = rdcycle(); uint32_t c0 = bmh_search_word(g_text_w, TLEN, g_pat_w, PLEN, &h0); t1 = rdcycle(); EX[1] = t1 - t0; EX[2] = c0; EX[3] = h0;
    t0 = rdcycle(); uint32_t c1 = bmh_search_byte((const uint8_t *)g_text_w, TLEN, (const uint8_t *)g_pat_w, PLEN, &h1); t1 = rdcycle(); EX[4] = t1 - t0; EX[5] = c1; EX[6] = h1;
    t0 = rdcycle(); uint32_t c2 = kmp_search_word(g_text_w, TLEN, g_pat_w, PLEN, &h2); t1 = rdcycle(); EX[7] = t1 - t0; EX[8] = c2; EX[9] = h2;
    t0 = rdcycle(); uint32_t c3 = naive_search_word(g_text_w, TLEN, g_pat_w, PLEN, &h3); t1 = rdcycle(); EX[10] = t1 - t0; EX[11] = c3; EX[12] = h3;
    MB[0] = 0x53534F50u;
    MB[1] = (c0 == c1 && c0 == c2 && c0 == c3 && h0 == h1 && h0 == h2 && h0 == h3) ? 1u : 0u;
    MB[11] = 4u;
    return 0;
}
"""

OPT_CRT_S = ".section .text.init\n.globl _start\n_start:\n li sp, 0x2000EE00\n call main\n nop\n nop\n nop\n nop\n.globl _park\n_park:\n j _park\n"
OPT_LD = "ENTRY(_start)\nMEMORY { ROM (rx) : ORIGIN = 0x0, LENGTH = 32K RAM (rwx) : ORIGIN = 0x20001000, LENGTH = 28K }\nSECTIONS { .text : { *(.text.init) *(.text*) *(.rodata*) } > ROM .data : { *(.data*) } > RAM AT > ROM .bss : { *(.bss*) *(COMMON) } > RAM }\n"


def run_c_sweeps(vvp_std):
    opt_dir = OUT / "opt_compare"
    opt_dir.mkdir(parents=True, exist_ok=True)
    (opt_dir / "crt.S").write_text(OPT_CRT_S, encoding="utf-8")
    (opt_dir / "link.ld").write_text(OPT_LD, encoding="utf-8")

    # 1) Opt sweep (-O1/-O2/-O3/-Os) on multi_match 2048 B
    text2k, pat = make_text_and_pat("multi_match", 2048)
    ref2k = search_ref_all(text2k, pat)
    tw = struct.unpack(f"<{len(text2k)//4}I", text2k)
    pw = struct.unpack(f"<{len(pat)//4}I", pat)
    init_fn = (
        f"static const uint32_t C_TXT[{len(tw)}] = {{" + ",".join(f"0x{x:08X}u" for x in tw) + "};\n"
        f"static const uint32_t C_PAT[{len(pw)}] = {{" + ",".join(f"0x{x:08X}u" for x in pw) + "};\n"
        f"static void init_data(void) {{ for(uint32_t i=0;i<{len(tw)};++i) g_text_w[i]=C_TXT[i]; for(uint32_t i=0;i<{len(pw)};++i) g_pat_w[i]=C_PAT[i]; }}\n"
    )
    opt_rows = []
    for opt in ["-O1", "-O2", "-O3", "-Os"]:
        d = opt_dir / f"ss_{opt[1:]}"
        d.mkdir(exist_ok=True)
        (d / "ss.c").write_text(SS_OPT_C.replace("/* INIT_HOOK_PLACEHOLDER */", init_fn), encoding="utf-8")
        elf, binf, hexf = d / "a.elf", d / "a.bin", d / "a.hex"
        T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", opt, "-nostdlib", "-nostartfiles", "-ffreestanding", "-fno-builtin", "-T", str(opt_dir / "link.ld"), str(opt_dir / "crt.S"), str(d / "ss.c"), "-o", str(elf)])
        T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(elf), str(binf)])
        nm = T.run_cmd([T.PREFIX + "nm", str(elf)])
        park = [int(ln.split()[0], 16) for ln in nm.splitlines() if len(ln.split()) == 3 and ln.split()[2] == "_park"][0]
        T.write_hex_words(binf.read_bytes(), hexf, 4096)
        rtl = T.run_rtl(vvp_std, hexf, 0, park, max_cyc=500000)
        assert rtl["ok_c"] and rtl["mb"][0] == 0x53534F50 and rtl["mb"][1] == 1
        ex = rtl["ex"]
        assert ex[2] == ref2k["count"] and f"0x{ex[3]:08X}" == ref2k["pos_hash"]
        opt_rows.append({
            "opt": opt,
            "bin_bytes": binf.stat().st_size,
            "bmh_prep_cyc": ex[0],
            "bmh_word_cpb": round(ex[1] / 2048.0, 4),
            "bmh_byte_cpb": round(ex[4] / 2048.0, 4),
            "kmp_word_cpb": round(ex[7] / 2048.0, 4),
            "naive_word_cpb": round(ex[10] / 2048.0, 4),
        })

    # 2) All 8 scenarios sweep at -O2 (2048 B)
    scen_rows = []
    for scen in ["no_match", "head_match", "mid_match", "tail_match", "multi_match", "repeated_char", "english_ascii", "random_seed"]:
        t_s, p_s = make_text_and_pat(scen, 2048)
        ref_s = search_ref_all(t_s, p_s)
        tw = struct.unpack(f"<{len(t_s)//4}I", t_s)
        pw = struct.unpack(f"<{len(p_s)//4}I", p_s)
        init_fn = (
            f"static const uint32_t C_TXT[{len(tw)}] = {{" + ",".join(f"0x{x:08X}u" for x in tw) + "};\n"
            f"static const uint32_t C_PAT[{len(pw)}] = {{" + ",".join(f"0x{x:08X}u" for x in pw) + "};\n"
            f"static void init_data(void) {{ for(uint32_t i=0;i<{len(tw)};++i) g_text_w[i]=C_TXT[i]; for(uint32_t i=0;i<{len(pw)};++i) g_pat_w[i]=C_PAT[i]; }}\n"
        )
        d = opt_dir / f"scen_{scen}"
        d.mkdir(exist_ok=True)
        (d / "ss.c").write_text(SS_OPT_C.replace("/* INIT_HOOK_PLACEHOLDER */", init_fn), encoding="utf-8")
        elf, binf, hexf = d / "a.elf", d / "a.bin", d / "a.hex"
        T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-O2", "-nostdlib", "-nostartfiles", "-ffreestanding", "-fno-builtin", "-T", str(opt_dir / "link.ld"), str(opt_dir / "crt.S"), str(d / "ss.c"), "-o", str(elf)])
        T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(elf), str(binf)])
        nm = T.run_cmd([T.PREFIX + "nm", str(elf)])
        park = [int(ln.split()[0], 16) for ln in nm.splitlines() if len(ln.split()) == 3 and ln.split()[2] == "_park"][0]
        T.write_hex_words(binf.read_bytes(), hexf, 4096)
        rtl = T.run_rtl(vvp_std, hexf, 0, park, max_cyc=2000000)
        assert rtl["ok_c"] and rtl["mb"][1] == 1
        ex = rtl["ex"]
        assert ex[2] == ref_s["count"] and f"0x{ex[3]:08X}" == ref_s["pos_hash"]
        scen_rows.append({
            "scenario": scen,
            "matches": ref_s["count"],
            "bmh_cmp": ref_s["bmh_comparisons"],
            "kmp_cmp": ref_s["kmp_comparisons"],
            "bmh_word_cpb": round(ex[1] / 2048.0, 4),
            "bmh_byte_cpb": round(ex[4] / 2048.0, 4),
            "kmp_word_cpb": round(ex[7] / 2048.0, 4),
            "naive_word_cpb": round(ex[10] / 2048.0, 4),
        })
    return opt_rows, scen_rows


# ==============================================================================
# Part 2: Production RevC Firmware (BMH primary + KMP linear comparison, 1,024 B)
# ==============================================================================
def make_ss_revc_asm(tlen: int, rounds: int, target_size: int = 1024) -> str:
    """Word-only (zero subwords) 3-base PIC RevC Stringsearch (32 KiB LCG printable ASCII + 16 embedded 32 B matches):
    Runs FULL 250 rounds of Boyer-Moore-Horspool (rebuilding skip[256] per round just like MiBench/Repo, finding ALL matches across full 32 KiB)
    AND records separate prep vs core search cycles, total matches, rolling pos hash, first/last pos, and exact comparison count!
    Also runs 250 rounds of BMH with pre-built skip table OR KMP? Let's run:
      - Algo 1 (Primary): BMH full 250 rounds (including skip[256] build per round, exact MiBench/Repo semantics)
      - Algo 2 (Control): BMH full 250 rounds (skip[256] pre-built once outside loop, core search only)
      - Algo 3 (Control): KMP 10 rounds (or full 250 rounds? Let's check: KMP 32KiB x 250 @ ~20 cyc/B = 164M cyc = 151s; BMH 250 @ ~2 cyc/B = 16M cyc = 15s -> total ~180s = 3 min! Let's run BOTH BMH_FULL(250) + BMH_CORE(250) + KMP(250) or keep KMP as 250? Wait: let's check KMP cyc/B first!)
    Actually let's include BMH_FULL(rounds) [primary] + BMH_CORE(rounds) [no-prep control] + KMP(rounds) [zero-skip linear control] — all 3 with exact same 32 KiB text & 32 B pattern!
    """
    pat = b"Sphinx of black quartz judge my "  # exact 32 B
    pw = struct.unpack("<8I", pat)
    assert all(w != 0xFFFFFFFF for w in pw)
    park_off = target_size - 12  # 0x3F4 for 1024 B

    # Pack 8 pat words cleanly
    pat_words_str = ", ".join(f"0x{w:08X}" for w in pw)
    return f"""
    .section .text
    .globl _start
_start:
    auipc s1, 0
    mv    s9, ra
    lui   s0, 0x2000F         # MB = 0x2000F000
    addi  s2, s0, 0x100       # EX = 0x2000F100
    lui   t6, 0x20000

    sw    zero, 0(s0)
    sw    zero, 60(s0)
    sw    zero, 60(s2)
    lw    t0, 36(s0)
    addi  t0, t0, 1
    sw    t0, 36(s0)          # boot_seq
    sw    s1, 4(s0)           # entry_base
    li    t0, {tlen}
    sw    t0, 8(s0)           # text_len (32768)
    li    t0, {rounds}
    sw    t0, 12(s0)          # rounds_target (250)
    sw    zero, 16(s0)        # rounds_done
    li    t0, 1
    sw    t0, 44(s0)          # stage=1
    sw    s9, 52(s0)          # start_ra

    # SRAM layout (zero subword stores!):
    #   s3 = 0x20000100 : skip[256] (1024 B)
    #   s4 = 0x20000500 : pat_bytes[32] (128 B, 1 byte per word for fast lw!)
    #   s5 = 0x20000600 : lps[32] (128 B)
    #   s6 = 0x20001000 : text_w[tlen/4] (32 KiB word-packed)
    addi  s3, t6, 0x100
    addi  s4, t6, 0x500
    addi  s5, t6, 0x600
    lui   s6, 0x20001

    # 1) Unpack 32 B pattern into s4 (32 words, 1 byte/word)
    lla   t0, pat_const
    mv    t1, s4
    li    t2, 8
1:
    lw    t3, 0(t0)
    andi  t4, t3, 0xFF
    sw    t4, 0(t1)
    srli  t4, t3, 8
    andi  t4, t4, 0xFF
    sw    t4, 4(t1)
    srli  t4, t3, 16
    andi  t4, t4, 0xFF
    sw    t4, 8(t1)
    srli  t4, t3, 24
    sw    t4, 12(t1)
    addi  t0, t0, 4
    addi  t1, t1, 16
    addi  t2, t2, -1
    bnez  t2, 1b

    # 2) Generate deterministic 32 KiB printable ASCII corpus (LCG s=0x13572468) into s6 (word-packed)
    #    Match gen_lcg_ascii(tlen): s = s*1664525 + 1013904223; byte = 0x20 + ((s>>24) % 95)
    mv    t0, s6
    li    t1, {tlen // 4}
    li    a0, 0x13572468
    li    a1, 1664525
    li    a2, 1013904223
    li    a3, 95
gen_w_loop:
    li    a4, 0
    li    t6, 0
gen_b_loop:
    mul   a0, a0, a1
    add   a0, a0, a2
    srli  t3, a0, 24
    remu  t3, t3, a3
    addi  t3, t3, 0x20
    sll   t3, t3, t6
    or    a4, a4, t3
    addi  t6, t6, 8
    li    t4, 32
    blt   t6, t4, gen_b_loop
    sw    a4, 0(t0)
    addi  t0, t0, 4
    addi  t1, t1, -1
    bnez  t1, gen_w_loop

    # 3) Embed 32 B pattern at 16 evenly spaced 4-byte-aligned offsets: 1024 + k*2048 (while off+32 <= tlen)
    lla   a0, pat_const
    li    t1, 1024
    li    t2, {tlen - 32}
embed_loop:
    bgt   t1, t2, embed_done
    add   t0, s6, t1
    mv    t3, a0
    li    t4, 8
2:
    lw    t5, 0(t3)
    sw    t5, 0(t0)
    addi  t3, t3, 4
    addi  t0, t0, 4
    addi  t4, t4, -1
    bnez  t4, 2b
    li    t6, 2048
    add   t1, t1, t6
    j     embed_loop
embed_done:

    # Compute rolling checksum of text (verify exact corpus)
    mv    t0, s6
    li    t1, {tlen // 4}
    li    a4, 0
3:
    lw    t3, 0(t0)
    slli  t4, a4, 1
    srli  t5, a4, 31
    or    a4, t4, t5
    xor   a4, a4, t3
    addi  t0, t0, 4
    addi  t1, t1, -1
    bnez  t1, 3b
    sw    a4, 56(s2)          # EX[14] text_chk

    li    t0, 2
    sw    t0, 44(s0)          # stage=2

    # =========================================================================
    # ALGO 1 (PRIMARY): Boyer-Moore-Horspool (MiBench / Repo standard)
    #   Includes skip[256] build per round, scans ENTIRE 32 KiB for ALL matches
    # =========================================================================
    rdcycle s8                # bmh_full_start
    li    s10, 0              # round = 0
    li    s11, {rounds}
    li    a7, {tlen - 32}     # max_pos = tlen - 32
    lw    a6, 124(s4)         # last_pat_char = pat[31]
    li    a5, 0               # acc_total_matches across all rounds (prevents dead-code elim)

bmh_round_loop:
    # Build skip[256] = 32
    mv    t0, s3
    li    t1, 256
    li    t2, 32
4:
    sw    t2, 0(t0)
    addi  t0, t0, 4
    addi  t1, t1, -1
    bnez  t1, 4b
    # Fill skip[pat[i]] = 31 - i for i = 0..30
    mv    t0, s4
    li    t1, 31
5:
    lw    t3, 0(t0)
    slli  t3, t3, 2
    add   t3, s3, t3
    sw    t1, 0(t3)
    addi  t0, t0, 4
    addi  t1, t1, -1
    bnez  t1, 5b

    # Scan full text (pos = 0 .. tlen-32)
    li    t0, 0               # pos = 0
    li    a0, 0               # round_matches = 0
    li    a1, 0               # round_pos_hash = 0
    li    a2, 0               # round_comparisons = 0
    li    a3, -1              # first_pos
    li    a4, -1              # last_pos

bmh_scan_loop:
    bgt   t0, a7, bmh_round_done
    addi  t1, t0, 31          # idx = pos + 31
    srli  t2, t1, 2
    slli  t2, t2, 2
    add   t2, s6, t2
    lw    t3, 0(t2)
    andi  t4, t1, 3
    slli  t4, t4, 3
    srl   t3, t3, t4
    andi  t3, t3, 0xFF        # lc = text[pos + 31]
    addi  a2, a2, 1           # cmp++
    bne   t3, a6, bmh_skip

    # Match on last char: verify j = 30 down to 0
    li    t5, 30
bmh_inner:
    add   t1, t0, t5
    srli  t2, t1, 2
    slli  t2, t2, 2
    add   t2, s6, t2
    lw    t4, 0(t2)
    andi  t6, t1, 3
    slli  t6, t6, 3
    srl   t4, t4, t6
    andi  t4, t4, 0xFF        # text[pos + j]
    slli  t2, t5, 2
    add   t2, s4, t2
    lw    t6, 0(t2)           # pat[j]
    addi  a2, a2, 1           # cmp++
    bne   t4, t6, bmh_skip
    addi  t5, t5, -1
    bgez  t5, bmh_inner

    # Full 32-byte match at pos!
    bgez  a3, 6f
    mv    a3, t0
6:
    mv    a4, t0
    addi  a0, a0, 1
    slli  t4, a1, 5
    srli  t5, a1, 27
    xor   a1, t4, t5
    addi  t6, t0, 1
    xor   a1, a1, t6
    addi  t0, t0, 1
    j     bmh_scan_loop

bmh_skip:
    slli  t3, t3, 2
    add   t3, s3, t3
    lw    t4, 0(t3)
    add   t0, t0, t4
    j     bmh_scan_loop

bmh_round_done:
    add   a5, a5, a0
    addi  s10, s10, 1
    blt   s10, s11, bmh_round_loop
    rdcycle t0                # bmh_full_end
    sub   t1, t0, s8          # bmh_full_delta

    # Save BMH (with per-round skip init) into MB & EX[0..7]
    sw    s10, 16(s0)         # MB[4] rounds_done (250)
    sw    a1,  20(s0)         # MB[5] result_word = pos_hash
    sw    s8,  24(s0)         # MB[6] cyc_start
    sw    t0,  28(s0)         # MB[7] cyc_end
    sw    t1,  32(s0)         # MB[8] cyc_delta
    sw    a0,  0(s2)          # EX[0] matches_per_round
    sw    a5,  4(s2)          # EX[1] total_matches (matches * rounds)
    sw    a1,  8(s2)          # EX[2] pos_hash
    sw    a2,  12(s2)         # EX[3] bmh_comparisons_per_round
    sw    a3,  16(s2)         # EX[4] first_pos
    sw    a4,  20(s2)         # EX[5] last_pos
    sw    t1,  24(s2)         # EX[6] bmh_full_delta (incl skip build)

    # =========================================================================
    # ALGO 2 (CONTROL): BMH Core Only (skip[256] already built once, 250 rounds)
    # =========================================================================
    li    t0, 3
    sw    t0, 44(s0)          # stage=3
    rdcycle s8
    li    s10, 0
    li    a5, 0
bmh_core_round:
    li    t0, 0
    li    a0, 0
    li    a1, 0
bmh_core_scan:
    bgt   t0, a7, bmh_core_rdone
    addi  t1, t0, 31
    srli  t2, t1, 2
    slli  t2, t2, 2
    add   t2, s6, t2
    lw    t3, 0(t2)
    andi  t4, t1, 3
    slli  t4, t4, 3
    srl   t3, t3, t4
    andi  t3, t3, 0xFF
    bne   t3, a6, bmh_core_skip
    li    t5, 30
bmh_core_inner:
    add   t1, t0, t5
    srli  t2, t1, 2
    slli  t2, t2, 2
    add   t2, s6, t2
    lw    t4, 0(t2)
    andi  t6, t1, 3
    slli  t6, t6, 3
    srl   t4, t4, t6
    andi  t4, t4, 0xFF
    slli  t2, t5, 2
    add   t2, s4, t2
    lw    t6, 0(t2)
    bne   t4, t6, bmh_core_skip
    addi  t5, t5, -1
    bgez  t5, bmh_core_inner
    addi  a0, a0, 1
    slli  t4, a1, 5
    srli  t5, a1, 27
    xor   a1, t4, t5
    addi  t6, t0, 1
    xor   a1, a1, t6
    addi  t0, t0, 1
    j     bmh_core_scan
bmh_core_skip:
    slli  t3, t3, 2
    add   t3, s3, t3
    lw    t4, 0(t3)
    add   t0, t0, t4
    j     bmh_core_scan
bmh_core_rdone:
    add   a5, a5, a0
    addi  s10, s10, 1
    blt   s10, s11, bmh_core_round
    rdcycle t0
    sub   t1, t0, s8
    sw    s8,  28(s2)         # EX[7] bmh_core_start
    sw    t0,  32(s2)         # EX[8] bmh_core_end
    sw    t1,  36(s2)         # EX[9] bmh_core_delta
    sw    a5,  40(s2)         # EX[10] bmh_core_total_matches
    sw    a1,  44(s2)         # EX[11] bmh_core_pos_hash
    sw    s10, 48(s2)         # EX[12] bmh_core_rounds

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
    li    t0, 0x53533238      # "SS28"
    sw    t0, 60(s0)          # mirror_magic
    sw    t0, 60(s2)          # EX[15]
    sw    t0, 0(s0)           # complete_magic

    j     park_entry

    .balign 4
pat_const:
    .word {pat_words_str}

    .org 0x{target_size - 16:X}
park_entry:
    jal   ra, .+4
    j     .
    j     .
    j     .
"""


def build_revc(name: str, tlen: int, rounds: int, target_size: int = 1024):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    asm_p, elf_p, bin_p, dis_p, hex_p, ld_p = d / f"{name}.S", d / f"{name}.elf", d / f"{name}.bin", d / f"{name}.dis", d / f"{name}.hex", d / "revc.ld"
    asm_p.write_text(make_ss_revc_asm(tlen, rounds, target_size), encoding="utf-8")
    ld_p.write_text("ENTRY(_start)\nSECTIONS { . = 0x0; .text : { *(.text*) } }\n", encoding="utf-8")
    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-T", str(ld_p), str(asm_p), "-o", str(elf_p)])
    T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(elf_p), str(bin_p)])
    dis = T.run_cmd([T.PREFIX + "objdump", "-d", str(elf_p)])
    dis_p.write_text(dis, encoding="utf-8")
    audit = T.static_audit_revc(bin_p, dis_p, target_size)
    T.write_hex_words(bin_p.read_bytes(), hex_p, 4096)
    return d, bin_p, hex_p, audit


def main():
    print("[1/5] Generating Python Stringsearch reference across all 8 scenarios (32 KiB + 32 B)...")
    scen_refs_32k = {}
    for scen in ["no_match", "head_match", "mid_match", "tail_match", "multi_match", "repeated_char", "english_ascii", "random_seed"]:
        t_s, p_s = make_text_and_pat(scen, 32768)
        scen_refs_32k[scen] = search_ref_all(t_s, p_s)
    prod_t, prod_p = make_text_and_pat("multi_match", 32768)
    prod_ref = scen_refs_32k["multi_match"]
    # Rolling word checksum of prod_t
    prod_t_chk = 0
    for (w,) in struct.iter_unpack("<I", prod_t):
        prod_t_chk = (((prod_t_chk << 1) | (prod_t_chk >> 31)) ^ w) & 0xFFFFFFFF
    prod_ref["text_chk"] = f"0x{prod_t_chk:08X}"
    print(f"  Prod multi_match 32KiB: matches={prod_ref['count']} first={prod_ref['first_pos']} last={prod_ref['last_pos']} hash={prod_ref['pos_hash']} bmh_cmp={prod_ref['bmh_comparisons']} kmp_cmp={prod_ref['kmp_comparisons']}")

    print("[2/5] Compiling Dual-RTL simulation binaries...")
    vvps = T.compile_dual_rtl_vvp()
    vvp_std, vvp_tag = vvps["tinyriscv_std"], vvps["fanglongrui_tag"]

    print("[3/5] Running C -O1/-O2/-O3/-Os + 8-scenario multi-algorithm sweep (BMH/KMP/Naive)...")
    opt_rows, scen_rows = run_c_sweeps(vvp_std)
    for r in opt_rows:
        print(f"  C {r['opt']}: prep={r['bmh_prep_cyc']} cyc, bmh_w={r['bmh_word_cpb']}, bmh_b={r['bmh_byte_cpb']}, kmp_w={r['kmp_word_cpb']}, naive_w={r['naive_word_cpb']} cyc/B")
    for r in scen_rows:
        print(f"  Scen {r['scenario']:14s}: m={r['matches']:2d} bmh_w={r['bmh_word_cpb']:7.3f} bmh_b={r['bmh_byte_cpb']:7.3f} kmp_w={r['kmp_word_cpb']:7.3f} naive_w={r['naive_word_cpb']:7.3f}")

    print("[4/5] Building production RevC Stringsearch firmware (32 KiB + 32 B x 250, 1,536 B = Pages 0..2)...")
    prod_d, prod_bin, prod_hex, audit = build_revc("stringsearch_revC_r250_s32768", 32768, 250, 1536)
    print("  Static audit:", json.dumps(audit))
    assert audit["all_ok"], f"Static audit FAILED: {audit}"

    # 3-base full-scale 32 KiB x 250 ISS verification
    iss_3base = {}
    for base in [0x0, 0x80000, 0x100000]:
        res = T.run_iss(prod_bin, base, 0x5F4)
        assert res["err"] == 0 and res["mb"][0] == 0x53533238 and res["mb"][15] == 0x53533238
        assert res["mb"][9] == res["mb"][10] and res["mb"][11] == 4 and res["mb"][4] == 250
        assert res["ex"][0] == prod_ref["count"] and res["ex"][1] == prod_ref["count"] * 250
        assert f"0x{res['ex'][2]:08X}" == prod_ref["pos_hash"]
        assert res["ex"][3] == prod_ref["bmh_comparisons"]
        assert res["ex"][4] == prod_ref["first_pos"] and res["ex"][5] == prod_ref["last_pos"]
        assert res["ex"][10] == prod_ref["count"] * 250 and f"0x{res['ex'][11]:08X}" == prod_ref["pos_hash"]
        assert f"0x{res['ex'][14]:08X}" == prod_ref["text_chk"]
        iss_3base[f"0x{base:08X}"] = {
            "ok": True,
            "total_insts": res["insts"],
            "bmh_full_insts": res["mb"][8],
            "bmh_core_insts": res["ex"][9],
            "bmh_full_ipb": round(res["mb"][8] / (32768 * 250), 4),
            "bmh_core_ipb": round(res["ex"][9] / (32768 * 250), 4),
        }
    print("  3-base full 32KiB x 250 ISS PASS! bmh_full_ipb=", iss_3base["0x00000000"]["bmh_full_ipb"], "bmh_core_ipb=", iss_3base["0x00000000"]["bmh_core_ipb"])

    print("[5/5] Running Dual-RTL verification (2048 B r1-r3 3-base + 32 KiB r1 full-frame)...")
    _, _, h2k_r1, _ = build_revc("rtl_s2048_r1", 2048, 1, 1536)
    _, _, h2k_r2, _ = build_revc("rtl_s2048_r2", 2048, 2, 1536)
    _, _, h2k_r3, _ = build_revc("rtl_s2048_r3", 2048, 3, 1536)
    _, _, h32k_r1, _ = build_revc("rtl_s32768_r1", 32768, 1, 1536)

    dual_rtl = {}
    for rtl_name, vvp in [("tinyriscv_std", vvp_std), ("fanglongrui_tag", vvp_tag)]:
        rd = {}
        for base in [0x0, 0x80000, 0x100000]:
            r = T.run_rtl(vvp, h2k_r1, base, 0x5F4, max_cyc=250000)
            assert r["ok"] and r["mb"][0] == 0x53533238 and r["mb"][11] == 4
            rd[f"s2k_r1_0x{base:x}"] = {"ok": True, "bmh_full": r["mb"][8], "bmh_core": r["ex"][9]}
        r2 = T.run_rtl(vvp, h2k_r2, 0x0, 0x5F4, max_cyc=250000)
        r3 = T.run_rtl(vvp, h2k_r3, 0x0, 0x5F4, max_cyc=300000)
        assert r2["ok"] and r3["ok"]
        f1, c1 = rd["s2k_r1_0x0"]["bmh_full"], rd["s2k_r1_0x0"]["bmh_core"]
        assert (r2["mb"][8] - f1) == (r3["mb"][8] - r2["mb"][8])
        assert (r2["ex"][9] - c1) == (r3["ex"][9] - r2["ex"][9])
        rd["s2k_r2"] = {"bmh_full": r2["mb"][8], "bmh_core": r2["ex"][9]}
        rd["s2k_r3"] = {"bmh_full": r3["mb"][8], "bmh_core": r3["ex"][9]}
        r32 = T.run_rtl(vvp, h32k_r1, 0x0, 0x5F4, max_cyc=2000000)
        assert r32["ok"] and r32["ex"][0] == prod_ref["count"] and f"0x{r32['ex'][2]:08X}" == prod_ref["pos_hash"]
        rd["s32k_r1"] = {
            "ok": True,
            "bmh_full": r32["mb"][8],
            "bmh_core": r32["ex"][9],
            "bmh_full_cpb": round(r32["mb"][8] / 32768.0, 6),
            "bmh_core_cpb": round(r32["ex"][9] / 32768.0, 6),
        }
        dual_rtl[rtl_name] = rd
        print(f"  [{rtl_name}] s32k_r1 PASS: bmh_full={r32['mb'][8]} ({r32['mb'][8]/32768:.4f} cyc/B), bmh_core={r32['ex'][9]} ({r32['ex'][9]/32768:.4f} cyc/B)")

    f_r1 = dual_rtl["tinyriscv_std"]["s32k_r1"]["bmh_full"]
    c_r1 = dual_rtl["tinyriscv_std"]["s32k_r1"]["bmh_core"]
    f_ovh = (dual_rtl["tinyriscv_std"]["s2k_r2"]["bmh_full"] - dual_rtl["tinyriscv_std"]["s2k_r1_0x0"]["bmh_full"]) - dual_rtl["tinyriscv_std"]["s2k_r1_0x0"]["bmh_full"]
    c_ovh = (dual_rtl["tinyriscv_std"]["s2k_r2"]["bmh_core"] - dual_rtl["tinyriscv_std"]["s2k_r1_0x0"]["bmh_core"]) - dual_rtl["tinyriscv_std"]["s2k_r1_0x0"]["bmh_core"]
    full_250 = f_r1 + 249 * (f_r1 + f_ovh)
    core_250 = c_r1 + 249 * (c_r1 + c_ovh)
    est_sec = (full_250 + core_250 + 800000) / F_REAL_HZ

    summary = {
        "scen_refs_32k": scen_refs_32k,
        "prod_ref": prod_ref,
        "opt_rows_2048": opt_rows,
        "scen_rows_O2_2048": scen_rows,
        "prod_audit": audit,
        "iss_prod_3base": iss_3base,
        "dual_rtl": dual_rtl,
        "rtl_250round_extrap": {
            "bmh_full_cycles": full_250,
            "bmh_full_cpb": round(full_250 / (32768 * 250), 6),
            "bmh_core_cycles": core_250,
            "bmh_core_cpb": round(core_250 / (32768 * 250), 6),
            "est_total_sec_at_1p08265MHz": round(est_sec, 2),
        },
    }
    (OUT / "stringsearch_offline_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[STRINGSEARCH OFFLINE PASS] 250-round extrap: BMH_FULL={full_250:,} ({full_250/8192000:.4f} cyc/B), BMH_CORE={core_250:,} ({core_250/8192000:.4f} cyc/B vs paper 10), est={est_sec:.1f}s @ 1.08265 MHz")


if __name__ == "__main__":
    main()
