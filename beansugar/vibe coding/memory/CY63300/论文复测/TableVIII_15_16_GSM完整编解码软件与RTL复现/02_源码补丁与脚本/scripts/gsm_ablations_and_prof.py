import concurrent.futures
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

WORK = Path(r"D:\project\RISCV-63300\_analysis\table8_gsm_full")
PORT_INC = WORK / "src" / "libgsm_port" / "inc"
PORT_SRC = WORK / "src" / "libgsm_port" / "src"
PROF_DIR = WORK / "src" / "libgsm_prof"
OLD_SUITE = Path(r"D:\project\RISCV-63300\_analysis\new_test_suite")
VVP_PATH = WORK / "rtl" / "tb_soc_perf.vvp"

GCC_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe"
NM_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-nm.exe"
SIZE_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-size.exe"
OBJDUMP_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objdump.exe"
OBJCOPY_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe"
IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
VVP = os.path.join(IVERILOG_BIN, "vvp.exe")
SIM_ENV = os.environ.copy()
SIM_ENV["PATH"] = IVERILOG_BIN + os.pathsep + SIM_ENV.get("PATH", "")

LIB_FILES = [
    "add.c", "code.c", "decode.c", "gsm_decode.c", "gsm_encode.c",
    "long_term.c", "lpc.c", "preprocess.c", "rpe.c", "short_term.c",
    "table.c", "gsm_bm_support.c",
]


def bin_to_hex32(bin_path: Path, hex_path: Path) -> int:
    data = bin_path.read_bytes()
    pad = (-len(data)) % 4
    if pad:
        data += b"\x00" * pad
    with hex_path.open("w", encoding="utf-8") as f:
        for i in range(0, len(data), 4):
            w = struct.unpack_from("<I", data, i)[0]
            f.write(f"{w:08x}\n")
    return len(data) // 4


def parse_elf_symbol(elf_path: Path, sym: str) -> int:
    r = subprocess.run([NM_RV, str(elf_path)], capture_output=True, text=True, check=True)
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] == sym:
            return int(parts[0], 16)
    return 0


def read_hex_words(path: Path):
    return [int(x.strip(), 16) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def create_instrumented_libgsm_prof():
    """Create a strictly separate instrumented copy src/libgsm_prof/ without touching src/libgsm_port/."""
    if PROF_DIR.exists():
        shutil.rmtree(PROF_DIR)
    shutil.copytree(WORK / "src" / "libgsm_port", PROF_DIR)

    # Header declaring stage cycle accumulators
    prof_h = """#ifndef GSM_PROF_STAGES_H
#define GSM_PROF_STAGES_H
#include <stdint.h>
#include "cy63300_runtime_v2.h"

/* Encode stage accumulators (cycles):
 * [0]=Preprocess, [1]=LPC_Analysis, [2]=Short_Term_Analysis,
 * [3]=Long_Term_Predictor(4x), [4]=RPE_Encoding(4x), [5]=ResidualUpdate_dp0Shift,
 * [6]=BitPack, [7]=Total_gsm_encode_inst
 */
extern volatile uint32_t g_prof_enc[8];

/* Decode stage accumulators (cycles):
 * [0]=BitUnpack, [1]=RPE_Decoding(4x), [2]=Long_Term_Synthesis(4x),
 * [3]=WtCopy(4x), [4]=Short_Term_Synthesis, [5]=Postprocessing,
 * [6]=Total_Gsm_Decoder_inst, [7]=Total_gsm_decode_inst
 */
extern volatile uint32_t g_prof_dec[8];
#endif
"""
    (PROF_DIR / "inc" / "gsm_prof_stages.h").write_text(prof_h, encoding="utf-8")

    # Instrument code.c
    code_p = PROF_DIR / "src" / "code.c"
    code_s = code_p.read_text(encoding="utf-8")
    code_s = code_s.replace('#include\t"proto.h"', '#include\t"proto.h"\n#include\t"gsm_prof_stages.h"', 1)
    old_body = """\tGsm_Preprocess\t\t\t(S, s, so);
\tGsm_LPC_Analysis\t\t(S, so, LARc);
\tGsm_Short_Term_Analysis_Filter\t(S, LARc, so);

\tfor (k = 0; k <= 3; k++, xMc += 13) {

\t\tGsm_Long_Term_Predictor\t( S,
\t\t\t\t\t so+k*40, /* d      [0..39] IN\t*/
\t\t\t\t\t dp,\t  /* dp  [-120..-1] IN\t*/
\t\t\t\t\te + 5,\t  /* e      [0..39] OUT\t*/
\t\t\t\t\tdpp,\t  /* dpp    [0..39] OUT */
\t\t\t\t\t Nc++,
\t\t\t\t\t bc++);

\t\tGsm_RPE_Encoding\t( S,
\t\t\t\t\te + 5,\t/* e\t  ][0..39][ IN/OUT */
\t\t\t\t\t  xmaxc++, Mc++, xMc );
\t\t/*
\t\t * Gsm_Update_of_reconstructed_short_time_residual_signal
\t\t *\t\t\t( dpp, e + 5, dp );
\t\t */

\t\t{ register int i;
\t\t  register longword ltmp;
\t\t  for (i = 0; i <= 39; i++)
\t\t\tdp[ i ] = GSM_ADD( e[5 + i], dpp[i] );
\t\t}
\t\tdp  += 40;
\t\tdpp += 40;

\t}
\t(void)gsm_bm_memcpy( (char *)S->dp0, (char *)(S->dp0 + 160),
\t\t120 * sizeof(*S->dp0) );"""
    new_body = """\tuint64_t t0, t1;
\tt0 = cy_read_cycle64();
\tGsm_Preprocess\t\t\t(S, s, so);
\tt1 = cy_read_cycle64(); g_prof_enc[0] += (uint32_t)(t1 - t0);

\tt0 = cy_read_cycle64();
\tGsm_LPC_Analysis\t\t(S, so, LARc);
\tt1 = cy_read_cycle64(); g_prof_enc[1] += (uint32_t)(t1 - t0);

\tt0 = cy_read_cycle64();
\tGsm_Short_Term_Analysis_Filter\t(S, LARc, so);
\tt1 = cy_read_cycle64(); g_prof_enc[2] += (uint32_t)(t1 - t0);

\tfor (k = 0; k <= 3; k++, xMc += 13) {
\t\tt0 = cy_read_cycle64();
\t\tGsm_Long_Term_Predictor\t( S, so+k*40, dp, e + 5, dpp, Nc++, bc++);
\t\tt1 = cy_read_cycle64(); g_prof_enc[3] += (uint32_t)(t1 - t0);

\t\tt0 = cy_read_cycle64();
\t\tGsm_RPE_Encoding\t( S, e + 5, xmaxc++, Mc++, xMc );
\t\tt1 = cy_read_cycle64(); g_prof_enc[4] += (uint32_t)(t1 - t0);

\t\tt0 = cy_read_cycle64();
\t\t{ register int i;
\t\t  register longword ltmp;
\t\t  for (i = 0; i <= 39; i++)
\t\t\tdp[ i ] = GSM_ADD( e[5 + i], dpp[i] );
\t\t}
\t\tdp  += 40;
\t\tdpp += 40;
\t\tt1 = cy_read_cycle64(); g_prof_enc[5] += (uint32_t)(t1 - t0);
\t}
\tt0 = cy_read_cycle64();
\t(void)gsm_bm_memcpy( (char *)S->dp0, (char *)(S->dp0 + 160), 120 * sizeof(*S->dp0) );
\tt1 = cy_read_cycle64(); g_prof_enc[5] += (uint32_t)(t1 - t0);"""
    assert old_body in code_s, "code.c instrumentation anchor not found"
    code_p.write_text(code_s.replace(old_body, new_body, 1), encoding="utf-8")

    # Instrument gsm_encode.c (BitPack stage)
    ge_p = PROF_DIR / "src" / "gsm_encode.c"
    ge_s = ge_p.read_text(encoding="utf-8")
    ge_s = ge_s.replace('#include "proto.h"', '#include "proto.h"\n#include "gsm_prof_stages.h"', 1)
    ge_s = ge_s.replace(
        "\tGsm_Coder(s, source, LARc, Nc, bc, Mc, xmaxc, xmc);",
        "\tuint64_t tp_all0 = cy_read_cycle64();\n\tGsm_Coder(s, source, LARc, Nc, bc, Mc, xmaxc, xmc);\n\tuint64_t tp_pk0 = cy_read_cycle64();",
        1
    )
    ge_s = ge_s.replace(
        "\t       | (xmc[51] & 0x7);\n}",
        "\t       | (xmc[51] & 0x7);\n\tuint64_t tp_pk1 = cy_read_cycle64();\n\tg_prof_enc[6] += (uint32_t)(tp_pk1 - tp_pk0);\n\tg_prof_enc[7] += (uint32_t)(tp_pk1 - tp_all0);\n}",
        1
    )
    ge_p.write_text(ge_s, encoding="utf-8")

    # Instrument decode.c
    dec_p = PROF_DIR / "src" / "decode.c"
    dec_s = dec_p.read_text(encoding="utf-8")
    dec_s = dec_s.replace('#include\t"proto.h"', '#include\t"proto.h"\n#include\t"gsm_prof_stages.h"', 1)
    old_dec = """\tfor (j=0; j <= 3; j++, xmaxcr++, bcr++, Ncr++, Mcr++, xMcr += 13) {

\t\tGsm_RPE_Decoding( S, *xmaxcr, *Mcr, xMcr, erp );
\t\tGsm_Long_Term_Synthesis_Filtering( S, *Ncr, *bcr, erp, drp );

\t\tfor (k = 0; k <= 39; k++) wt[ j * 40 + k ] =  drp[ k ];
\t}

\tGsm_Short_Term_Synthesis_Filter( S, LARcr, wt, s );
\tPostprocessing(S, s);"""
    new_dec = """\tuint64_t td_all0 = cy_read_cycle64(), t0, t1;
\tfor (j=0; j <= 3; j++, xmaxcr++, bcr++, Ncr++, Mcr++, xMcr += 13) {
\t\tt0 = cy_read_cycle64();
\t\tGsm_RPE_Decoding( S, *xmaxcr, *Mcr, xMcr, erp );
\t\tt1 = cy_read_cycle64(); g_prof_dec[1] += (uint32_t)(t1 - t0);

\t\tt0 = cy_read_cycle64();
\t\tGsm_Long_Term_Synthesis_Filtering( S, *Ncr, *bcr, erp, drp );
\t\tt1 = cy_read_cycle64(); g_prof_dec[2] += (uint32_t)(t1 - t0);

\t\tt0 = cy_read_cycle64();
\t\tfor (k = 0; k <= 39; k++) wt[ j * 40 + k ] =  drp[ k ];
\t\tt1 = cy_read_cycle64(); g_prof_dec[3] += (uint32_t)(t1 - t0);
\t}
\tt0 = cy_read_cycle64();
\tGsm_Short_Term_Synthesis_Filter( S, LARcr, wt, s );
\tt1 = cy_read_cycle64(); g_prof_dec[4] += (uint32_t)(t1 - t0);

\tt0 = cy_read_cycle64();
\tPostprocessing(S, s);
\tt1 = cy_read_cycle64(); g_prof_dec[5] += (uint32_t)(t1 - t0);
\tg_prof_dec[6] += (uint32_t)(t1 - td_all0);"""
    assert old_dec in dec_s, "decode.c instrumentation anchor not found"
    dec_p.write_text(dec_s.replace(old_dec, new_dec, 1), encoding="utf-8")

    # Instrument gsm_decode.c (BitUnpack stage)
    gd_p = PROF_DIR / "src" / "gsm_decode.c"
    gd_s = gd_p.read_text(encoding="utf-8")
    gd_s = gd_s.replace('#include "proto.h"', '#include "proto.h"\n#include "gsm_prof_stages.h"', 1)
    gd_s = gd_s.replace(
        "\tif (((*c >> 4) & 0x0F) != GSM_MAGIC) return -1;",
        "\tuint64_t tu_all0 = cy_read_cycle64();\n\tif (((*c >> 4) & 0x0F) != GSM_MAGIC) return -1;",
        1
    )
    gd_s = gd_s.replace(
        "\tGsm_Decoder(s, LARc, Nc, bc, Mc, xmaxc, xmc, target);\n\n\treturn 0;",
        "\tuint64_t tu_up1 = cy_read_cycle64();\n\tg_prof_dec[0] += (uint32_t)(tu_up1 - tu_all0);\n\tGsm_Decoder(s, LARc, Nc, bc, Mc, xmaxc, xmc, target);\n\tuint64_t tu_all1 = cy_read_cycle64();\n\tg_prof_dec[7] += (uint32_t)(tu_all1 - tu_all0);\n\treturn 0;",
        1
    )
    gd_p.write_text(gd_s, encoding="utf-8")


def generate_6suite_header():
    """Generate src/gsm_input_suites.h with all 6 verified 5-frame suites (PCM + golden GSM + FNV hashes)."""
    syn_gsm = (WORK / "vectors" / "port_syn30_gsm.bin").read_bytes()
    syn_dec = (WORK / "vectors" / "port_syn30_dec.bin").read_bytes()
    voice_pcm = (WORK / "vectors" / "port_50f_in_pcm.bin").read_bytes()
    assert len(syn_gsm) == 30 * 33 and len(syn_dec) == 30 * 320

    def fnv1a(b: bytes) -> int:
        h = 2166136261
        for x in b:
            h = ((h ^ x) * 16777619) & 0xFFFFFFFF
        return h

    # Regenerate exact same 6 synthetic PCM suites (matches verify_gsm_pc.c lines 274..294)
    # Note: suite 4 is real voice frames 20..24 from voice_pcm!
    rng = 20261215
    suites_pcm = []
    suite_names = ["silence", "impulse", "tone_1khz", "noise_s2026", "voice_f20_24", "step_change"]
    for s in range(6):
        s_frames = []
        for f in range(5):
            arr = []
            for i in range(160):
                idx = f * 160 + i
                if s == 0:
                    v = 0
                elif s == 1:
                    v = 16000 if (i == 0 and f == 0) else (-12000 if i == 40 else 0)
                elif s == 2:
                    v = int(8000.0 * math.sin(2.0 * math.pi * 1000.0 * idx / 8000.0))
                elif s == 3:
                    rng = (rng * 1664525 + 1013904223) & 0xFFFFFFFF
                    v = int(((rng >> 16) - 32768) / 4)
                    # C signed int division truncates toward zero:
                    diff = (rng >> 16) - 32768
                    v = int(diff / 4) if diff >= 0 else -int((-diff) / 4)
                elif s == 4:
                    v = struct.unpack_from("<h", voice_pcm, ((20 + f) * 160 + i) * 2)[0]
                else:
                    v = 0 if f < 2 else ((12000 if (i & 8) else -12000) if f < 4 else -2000)
                arr.append(v)
            s_frames.append(arr)
        suites_pcm.append(s_frames)

    lines = ["#ifndef GSM_INPUT_SUITES_H\n#define GSM_INPUT_SUITES_H\n#include <stdint.h>\n"]
    for s, name in enumerate(suite_names):
        lines.append(f"#if GSM_SUITE_ID == {s} /* {name} */\n")
        lines.append("static const int16_t SUITE_PCM[5][160] = {\n")
        for f in range(5):
            lines.append("  {" + ",".join(str(x) for x in suites_pcm[s][f]) + "},\n")
        lines.append("};\n")
        lines.append("static const uint8_t SUITE_GSM[5][33] = {\n")
        enc_hashes, dec_hashes = [], []
        for f in range(5):
            g_idx = s * 5 + f
            gb = syn_gsm[g_idx * 33:(g_idx + 1) * 33]
            db = syn_dec[g_idx * 320:(g_idx + 1) * 320]
            enc_hashes.append(fnv1a(gb))
            dec_hashes.append(fnv1a(db))
            lines.append("  {" + ",".join(str(b) for b in gb) + "},\n")
        lines.append("};\n")
        lines.append("static const uint32_t SUITE_ENC_FNV[5] = {" + ",".join(f"0x{h:08x}u" for h in enc_hashes) + "};\n")
        lines.append("static const uint32_t SUITE_DEC_FNV[5] = {" + ",".join(f"0x{h:08x}u" for h in dec_hashes) + "};\n")
        lines.append("#endif\n")
    lines.append("#endif\n")
    (WORK / "src" / "gsm_input_suites.h").write_text("".join(lines), encoding="utf-8")
    return suite_names


def write_ablation_drivers():
    # 1. Stage profiler driver
    prof_c = r'''
#include "cy63300_runtime_v2.h"
#include "private.h"
#include "gsm.h"
#include "gsm_prof_stages.h"
#if GSM_MODE == 0
#define GSM_INCLUDE_PCM_IN
#else
#define GSM_INCLUDE_GSM_IN
#endif
#include "gsm_vectors_50f.h"

volatile uint32_t g_prof_enc[8];
volatile uint32_t g_prof_dec[8];
static struct gsm_state g_st;
static int16_t g_pcm[160];
static uint8_t g_gsm[33];

static uint32_t fnv1a_bytes(const uint8_t *p, uint32_t n) {
    uint32_t h = 2166136261u, i;
    for (i = 0; i < n; ++i) { h ^= p[i]; h *= 16777619u; }
    return h;
}

int main(void) {
    uint32_t i, f, fail = 0u, agg = 2166136261u;
    uint64_t tot = 0ULL;
    for (i = 0; i < 8; ++i) { g_prof_enc[i] = 0u; g_prof_dec[i] = 0u; }
    gsm_state_init(&g_st);
    for (f = 0; f < GSM_FRAMES; ++f) {
#if GSM_MODE == 0
        gsm_bm_memcpy(g_pcm, GSM_VOICE_PCM_50F[f], sizeof(g_pcm));
        uint64_t c0 = cy_read_cycle64();
        gsm_encode(&g_st, g_pcm, g_gsm);
        uint64_t c1 = cy_read_cycle64();
        tot += (c1 - c0);
        uint32_t chk = fnv1a_bytes(g_gsm, 33u);
        if (chk != GSM_EXP_ENC_FNV[f]) fail++;
#else
        gsm_bm_memcpy(g_gsm, GSM_REF_STREAM_50F[f], 33u);
        uint64_t c0 = cy_read_cycle64();
        int rc = gsm_decode(&g_st, g_gsm, g_pcm);
        uint64_t c1 = cy_read_cycle64();
        tot += (c1 - c0);
        uint32_t chk = fnv1a_bytes((const uint8_t *)g_pcm, 320u);
        if (rc != 0 || chk != GSM_EXP_DEC_FNV[f]) fail++;
#endif
        agg ^= chk; agg *= 16777619u;
    }
    cy_report_result(GSM_MODE ? 16u : 15u, fail == 0u, agg, tot, GSM_FRAMES, 0u);
    return fail ? 1 : 0;
}
'''
    (WORK / "src" / "gsm_prof_driver.c").write_text(prof_c, encoding="utf-8")

    # 2. 6-suite input sensitivity driver
    suite_c = r'''
#include "cy63300_runtime_v2.h"
#include "private.h"
#include "gsm.h"
#include "gsm_input_suites.h"

static struct gsm_state g_st;
static int16_t g_pcm[160];
static uint8_t g_gsm[33];

static uint32_t fnv1a_bytes(const uint8_t *p, uint32_t n) {
    uint32_t h = 2166136261u, i;
    for (i = 0; i < n; ++i) { h ^= p[i]; h *= 16777619u; }
    return h;
}

int main(void) {
    uint32_t f, fail = 0u, agg = 2166136261u;
    uint64_t tot = 0ULL;
    gsm_state_init(&g_st);
    for (f = 0; f < 5u; ++f) {
#if GSM_MODE == 0
        gsm_bm_memcpy(g_pcm, SUITE_PCM[f], sizeof(g_pcm));
        if (f == 0u) cy_perf_win_start();
        uint64_t c0 = cy_read_cycle64();
        gsm_encode(&g_st, g_pcm, g_gsm);
        uint64_t c1 = cy_read_cycle64();
        if (f == 0u) cy_perf_win_stop();
        tot += (c1 - c0);
        uint32_t chk = fnv1a_bytes(g_gsm, 33u);
        if (chk != SUITE_ENC_FNV[f]) fail++;
#else
        gsm_bm_memcpy(g_gsm, SUITE_GSM[f], 33u);
        if (f == 0u) cy_perf_win_start();
        uint64_t c0 = cy_read_cycle64();
        int rc = gsm_decode(&g_st, g_gsm, g_pcm);
        uint64_t c1 = cy_read_cycle64();
        if (f == 0u) cy_perf_win_stop();
        tot += (c1 - c0);
        uint32_t chk = fnv1a_bytes((const uint8_t *)g_pcm, 320u);
        if (rc != 0 || chk != SUITE_DEC_FNV[f]) fail++;
#endif
        agg ^= chk; agg *= 16777619u;
    }
    cy_report_result(GSM_MODE ? 16u : 15u, fail == 0u, agg, tot, 5u, 0u);
    return fail ? 1 : 0;
}
'''
    (WORK / "src" / "gsm_suite_driver.c").write_text(suite_c, encoding="utf-8")

    # 3. Same-input historical LPC-only comparison driver
    hist_cmp_c = r'''
#include "cy63300_runtime_v2.h"
#include "gsm_common.h"
#define GSM_INCLUDE_PCM_IN
#include "gsm_vectors_50f.h"

static int32_t g_in[GSM_FRAME];
static int32_t g_res[GSM_FRAME];
static int32_t g_rec[GSM_FRAME];
static int32_t g_rc[GSM_ORDER];

int main(void) {
    uint32_t i;
    for (i = 0; i < GSM_FRAME; ++i) g_in[i] = (int32_t)GSM_VOICE_PCM_50F[0][i];
#if HIST_MODE == 0
    cy_perf_win_start();
    uint64_t c0 = cy_read_cycle64();
    gsm_autocorr_lpc(g_in, g_rc);
    gsm_analysis_filter(g_in, g_rc, g_res);
    uint64_t c1 = cy_read_cycle64();
    cy_perf_win_stop();
    uint32_t chk = cy_fnv1a_words((const uint32_t *)g_res, GSM_FRAME);
#else
    gsm_autocorr_lpc(g_in, g_rc);
    gsm_analysis_filter(g_in, g_rc, g_res);
    cy_perf_win_start();
    uint64_t c0 = cy_read_cycle64();
    gsm_synthesis_filter(g_res, g_rc, g_rec);
    uint64_t c1 = cy_read_cycle64();
    cy_perf_win_stop();
    uint32_t chk = cy_fnv1a_words((const uint32_t *)g_rec, GSM_FRAME);
#endif
    cy_report_result(HIST_MODE ? 16u : 15u, 1u, chk, c1 - c0, 1u, 0u);
    return 0;
}
'''
    (WORK / "src" / "gsm_hist_same_input.c").write_text(hist_cmp_c, encoding="utf-8")


def build_rv32_generic(bdir: Path, ldir: Path, name: str, main_c: Path, lib_inc: Path, lib_src: Path,
                       use_lib: bool, extra_inc: list, defs: list, opt: str = "-O2"):
    bdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)
    start_o = bdir / "start_clean.o"
    if not start_o.exists():
        subprocess.run([GCC_RV, "-march=rv32im", "-mabi=ilp32", "-c",
                        str(WORK / "common" / "start_clean.S"), "-o", str(start_o)], check=True)
    objs = []
    if use_lib:
        lib_tag = f"{lib_src.parent.name}_{opt.strip('-')}"
        for f in LIB_FILES:
            o = bdir / f"{lib_tag}_{f[:-2]}.o"
            if not o.exists():
                c = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-fno-tree-loop-distribute-patterns",
                     "-ffunction-sections", "-fdata-sections",
                     "-DSASR", "-DNeedFunctionPrototypes=1", "-DNDEBUG",
                     f"-I{WORK / 'common'}", f"-I{lib_inc}", "-c", str(lib_src / f), "-o", str(o)]
                r = subprocess.run(c, capture_output=True, text=True)
                assert r.returncode == 0, f"Lib compile fail {f} ({opt}): {r.stderr}"
            objs.append(str(o))

    main_o = bdir / f"{name}.o"
    elf = bdir / f"{name}.elf"
    binp = bdir / f"{name}.bin"
    memp = bdir / f"{name}.mem"
    mapp = bdir / f"{name}.map"

    inc_flags = [f"-I{WORK / 'common'}", f"-I{WORK / 'src'}", f"-I{lib_inc}"] + [f"-I{p}" for p in extra_inc]
    c1 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-fno-tree-loop-distribute-patterns",
          "-ffunction-sections", "-fdata-sections",
          "-DSASR", "-DNeedFunctionPrototypes=1", "-DNDEBUG", "-DENABLE_RTL_PERF_WIN"] + inc_flags + defs + [
        "-c", str(main_c), "-o", str(main_o)]
    r1 = subprocess.run(c1, capture_output=True, text=True)
    if r1.returncode != 0:
        return {"name": name, "build_ok": False, "error": r1.stderr}

    c2 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-nostdlib",
          "-T", str(WORK / "common" / "link_cy63300.lds"), "-Wl,--gc-sections",
          f"-Wl,-Map={mapp}", str(start_o), str(main_o)] + objs + ["-lgcc", "-o", str(elf)]
    r2 = subprocess.run(c2, capture_output=True, text=True)
    if r2.returncode != 0:
        return {"name": name, "build_ok": False, "error": r2.stderr}

    rsz = subprocess.run([SIZE_RV, str(elf)], capture_output=True, text=True)
    subprocess.run([OBJCOPY_RV, "-O", "binary", str(elf), str(binp)], check=True)
    nwords = bin_to_hex32(binp, memp)
    rdis = subprocess.run([OBJDUMP_RV, "-d", str(elf)], capture_output=True, text=True)
    sb_cnt = len(re.findall(r"\tsb\t", rdis.stdout))
    sh_cnt = len(re.findall(r"\tsh\t", rdis.stdout))
    parts = rsz.stdout.strip().splitlines()[-1].split()
    text_b, data_b, bss_b = int(parts[0]), int(parts[1]), int(parts[2])
    (ldir / f"{name}_build.log").write_text(f"$ {' '.join(c1)}\n$ {' '.join(c2)}\n{rsz.stdout}\nsb={sb_cnt} sh={sh_cnt}\n", encoding="utf-8")
    return {
        "name": name, "build_ok": True, "opt": opt,
        "text": text_b, "data": data_b, "bss": bss_b,
        "flash_ok": (text_b + data_b) <= 65536, "sram_ok": (data_b + bss_b + 64) <= 65536,
        "sb": sb_cnt, "sh": sh_cnt,
        "sym_prof_enc": parse_elf_symbol(elf, "g_prof_enc"),
        "sym_prof_dec": parse_elf_symbol(elf, "g_prof_dec"),
        "elf": str(elf), "mem": str(memp),
    }


def run_rtl(job: dict):
    ldir = Path(job["ldir"])
    rid = job["run_id"]
    cmd = [VVP, str(VVP_PATH), f"+HEX={job['mem']}", f"+MAXCYC={job.get('maxcyc', 10000000)}"]
    if job.get("dump1_addr"):
        cmd += [f"+DUMP_ADDR={job['dump1_addr']:08x}", f"+DUMP_WORDS={job['dump1_words']}", f"+DUMP_FILE={job['dump1_file']}"]
    t0 = time.perf_counter()
    sr = subprocess.run(cmd, capture_output=True, text=True, env=SIM_ENV, timeout=1200)
    dt = time.perf_counter() - t0
    (ldir / f"{rid}_rtl.log").write_text(f"$ {' '.join(cmd)}\nrc={sr.returncode} elapsed_s={dt:.3f}\n{sr.stdout}\n{sr.stderr}\n", encoding="utf-8")
    m = re.search(r"RTL_DONE status=(0x[0-9a-fA-F]+) bench_id=(\d+) pass=(\d+) checksum=(0x[0-9a-fA-F]+) cycles=(\d+) units=(\d+) aux0=(0x[0-9a-fA-F]+) sim_total_cyc=(\d+)", sr.stdout)
    mh = re.search(r"RTL_HEALTH oob=(\d+) xz=(\d+) traps=(\d+)", sr.stdout)
    mp_w = re.search(r"RTL_PERF scope=window cycles=(\d+) instret=(\d+) mul=(\d+) div=(\d+) div_stall=(\d+) load=(\d+) store=(\d+) rib_stall=(\d+) br_taken=(\d+)", sr.stdout)
    pw = {}
    if mp_w:
        cyc, ins = int(mp_w.group(1)), int(mp_w.group(2))
        pw = {
            "cycles": cyc, "instret": ins, "cpi": round(cyc / ins, 4) if ins else 0.0,
            "mul": int(mp_w.group(3)), "div": int(mp_w.group(4)), "div_stall": int(mp_w.group(5)),
            "load": int(mp_w.group(6)), "store": int(mp_w.group(7)),
            "rib_stall": int(mp_w.group(8)), "br_taken": int(mp_w.group(9)),
        }
    out = dict(job)
    out.update({
        "elapsed_s": round(dt, 3), "done": bool(m),
        "pass": int(m.group(3)) if m else 0,
        "checksum": m.group(4) if m else "",
        "cycles_total": int(m.group(5)) if m else -1,
        "units": int(m.group(6)) if m else -1,
        "cycles_per_unit": round(int(m.group(5)) / max(1, int(m.group(6))), 2) if m else -1,
        "sim_total_cyc": int(m.group(8)) if m else -1,
        "oob": int(mh.group(1)) if mh else -1,
        "xz": int(mh.group(2)) if mh else -1,
        "traps": int(mh.group(3)) if mh else -1,
        "perf_win": pw,
    })
    print(f"[GSM-AB] {rid:28s} done={out['done']} pass={out['pass']} cyc/fr={out['cycles_per_unit']:10.1f} "
          f"cpi={pw.get('cpi',0):.3f} mul={pw.get('mul',0):5d} div={pw.get('div',0):3d} rib={pw.get('rib_stall',0):6d} "
          f"text={out['text']:5d} oob={out['oob']} xz={out['xz']} dt={dt:.1f}s", flush=True)
    return out


def main():
    create_instrumented_libgsm_prof()
    suite_names = generate_6suite_header()
    write_ablation_drivers()

    bdir = WORK / "build" / "ablations_rv32"
    ldir = WORK / "logs" / "ablations_rv32"
    bdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)

    jobs = []

    # 1. Stage-by-stage instrumented profiling (1f & 5f for Encode and Decode)
    for mode, mname in [(0, "enc"), (1, "dec")]:
        for nf in (1, 5):
            nm = f"prof_{mname}_f{nf}"
            b = build_rv32_generic(
                bdir, ldir, nm, WORK / "src" / "gsm_prof_driver.c",
                PROF_DIR / "inc", PROF_DIR / "src", True, [],
                [f"-DGSM_MODE={mode}", f"-DGSM_FRAMES={nf}u"], opt="-O2"
            )
            assert b["build_ok"], f"Prof build failed {nm}: {b.get('error')}"
            sym = b["sym_prof_enc"] if mode == 0 else b["sym_prof_dec"]
            assert sym != 0
            jobs.append(dict(
                b, run_id=nm, ldir=str(ldir), category="stage_prof", mode=mname, frames=nf,
                maxcyc=10000000, dump1_addr=sym, dump1_words=8, dump1_file=str(ldir / f"{nm}_stages.hex")
            ))

    # 2. Compiler optimization sweep (-O0, -O1, -O2, -O3, -Os) on 1-frame Encode & Decode
    for opt in ("-O0", "-O1", "-O2", "-O3", "-Os"):
        for mode, mname in [(0, "enc"), (1, "dec")]:
            nm = f"opt_{opt.strip('-')}_{mname}_f1"
            b = build_rv32_generic(
                bdir, ldir, nm, WORK / "src" / "gsm_full_bench.c",
                PORT_INC, PORT_SRC, True, [],
                [f"-DGSM_MODE={mode}", "-DGSM_FRAMES=1u", "-DGSM_ROUNDS=1u", "-DGSM_RESET_PER_ROUND=1u"],
                opt=opt
            )
            if b["build_ok"] and b["flash_ok"]:
                jobs.append(dict(b, run_id=nm, ldir=str(ldir), category="opt_sweep", mode=mname, maxcyc=10000000))
            else:
                print(f"[SKIP/OVERFLOW] {nm}: build_ok={b['build_ok']} text={b.get('text')} flash_ok={b.get('flash_ok')}", flush=True)

    # 3. 6-suite input sensitivity (5 frames each x Encode & Decode)
    for sid, sname in enumerate(suite_names):
        for mode, mname in [(0, "enc"), (1, "dec")]:
            nm = f"suite{sid}_{sname}_{mname}_f5"
            b = build_rv32_generic(
                bdir, ldir, nm, WORK / "src" / "gsm_suite_driver.c",
                PORT_INC, PORT_SRC, True, [],
                [f"-DGSM_MODE={mode}", f"-DGSM_SUITE_ID={sid}"], opt="-O2"
            )
            assert b["build_ok"], f"Suite build failed {nm}: {b.get('error')}"
            jobs.append(dict(b, run_id=nm, ldir=str(ldir), category="input_suite", suite=sname, mode=mname, maxcyc=10000000))

    # 4. Same-input historical LPC-only kernel comparison (Frame 0 of voice)
    for hm, mname in [(0, "enc"), (1, "dec")]:
        nm = f"hist_lpc_same_in_{mname}"
        b = build_rv32_generic(
            bdir, ldir, nm, WORK / "src" / "gsm_hist_same_input.c",
            PORT_INC, PORT_SRC, False, [OLD_SUITE / "s1_mibench"],
            [f"-DHIST_MODE={hm}"], opt="-O2"
        )
        assert b["build_ok"], f"Hist cmp build failed {nm}: {b.get('error')}"
        jobs.append(dict(b, run_id=nm, ldir=str(ldir), category="hist_same_in", mode=mname, maxcyc=5000000))

    print(f"\nRunning {len(jobs)} GSM ablation & stage-profiling RTL runs across 4 workers...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(run_rtl, jobs))

    # Parse stage breakdowns
    enc_stage_names = [
        "Preprocess", "LPC_Analysis", "Short_Term_Analysis_Filter",
        "Long_Term_Predictor_4x", "RPE_Encoding_4x", "ResidualUpdate_dp0Shift",
        "BitPack", "Total_gsm_encode_inst"
    ]
    dec_stage_names = [
        "BitUnpack", "RPE_Decoding_4x", "Long_Term_Synthesis_4x",
        "WtCopy_4x", "Short_Term_Synthesis_Filter", "Postprocessing",
        "Total_Gsm_Decoder_inst", "Total_gsm_decode_inst"
    ]
    stage_summary = {}
    for r in results:
        if r["category"] == "stage_prof" and r["done"]:
            vals = read_hex_words(Path(r["dump1_file"]))
            nf = r["frames"]
            names = enc_stage_names if r["mode"] == "enc" else dec_stage_names
            tot_inst = vals[7]
            stage_summary[r["run_id"]] = {
                "frames": nf,
                "total_outer_cyc": r["cycles_total"],
                "outer_per_frame": r["cycles_per_unit"],
                "stages_total_cyc": dict(zip(names, vals)),
                "stages_per_frame_cyc": {k: round(v / nf, 2) for k, v in zip(names, vals)},
                "stages_pct_of_inst_total": {k: round(100.0 * v / max(1, tot_inst), 2) for k, v in zip(names, vals)},
            }

    summary = {"stage_breakdown": stage_summary, "runs": results}
    (WORK / "logs" / "gsm_ablations_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print("\n=== GSM STAGE BREAKDOWN (PER FRAME, 5-FRAME AVERAGE) ===", flush=True)
    for k in ("prof_enc_f5", "prof_dec_f5"):
        if k in stage_summary:
            print(f"\n[{k}] outer={stage_summary[k]['outer_per_frame']:.1f} cyc/fr:")
            for st, cyc in stage_summary[k]["stages_per_frame_cyc"].items():
                pct = stage_summary[k]["stages_pct_of_inst_total"][st]
                print(f"  {st:30s}: {cyc:9.1f} cyc/fr ({pct:5.2f}%)")


if __name__ == "__main__":
    main()
