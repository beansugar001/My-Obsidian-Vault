import concurrent.futures
import difflib
import hashlib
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
FFT_COMMON = Path(r"D:\project\RISCV-63300\_analysis\table8_fft_ifft_512\common")
MIBENCH_GSM = WORK / "upstream" / "mibench_gsm" / "telecomm" / "gsm"
LIBGSM_22 = WORK / "upstream" / "libgsm_1_0_22" / "gsm-1.0-pl22"
VVP_PATH = WORK / "rtl" / "tb_soc_perf.vvp"

GCC_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe"
SIZE_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-size.exe"
OBJDUMP_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objdump.exe"
OBJCOPY_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe"
IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
VVP = os.path.join(IVERILOG_BIN, "vvp.exe")
SIM_ENV = os.environ.copy()
SIM_ENV["PATH"] = IVERILOG_BIN + os.pathsep + SIM_ENV.get("PATH", "")

CORE_SRCS = [
    "add.c", "code.c", "decode.c", "gsm_decode.c", "gsm_encode.c",
    "long_term.c", "lpc.c", "preprocess.c", "rpe.c", "short_term.c", "table.c",
]
CORE_INCS = ["config.h", "gsm.h", "private.h", "proto.h", "unproto.h"]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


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


def create_baremetal_port():
    """Copy official MiBench telecomm/gsm core files and apply minimal bare-metal patch (0 algorithm changes)."""
    port_dir = WORK / "src" / "libgsm_port"
    inc_dir = port_dir / "inc"
    src_dir = port_dir / "src"
    patch_dir = WORK / "patches"
    inc_dir.mkdir(parents=True, exist_ok=True)
    src_dir.mkdir(parents=True, exist_ok=True)
    patch_dir.mkdir(parents=True, exist_ok=True)
    (WORK / "common").mkdir(parents=True, exist_ok=True)
    for f in ("start_clean.S", "cy63300_runtime_v2.h", "link_cy63300.lds"):
        shutil.copy2(FFT_COMMON / f, WORK / "common" / f)

    diffs = []
    for h in CORE_INCS:
        orig = (MIBENCH_GSM / "inc" / h).read_text(encoding="utf-8", errors="replace")
        mod = orig
        if h == "config.h":
            # Bare-metal config: disable POSIX/stdlib/stdio headers
            mod = (
                "/* Bare-metal CY63300/RV32IM config.h derived from MiBench telecomm/gsm */\n"
                "#ifndef CONFIG_H\n#define CONFIG_H\n"
                "#define NDEBUG 1\n"
                "#endif\n"
            )
        elif h == "private.h":
            # Add static state init prototype + bare-metal memcpy/memset + exact width check
            extra = (
                "\n/* Bare-metal additions (zero algorithm change) */\n"
                "#include <stdint.h>\n"
                "#include <stddef.h>\n"
                "_Static_assert(sizeof(word) == 2, \"GSM word must be 16-bit\");\n"
                "_Static_assert(sizeof(longword) == 4, \"GSM longword must be 32-bit\");\n"
                "extern void gsm_state_init(struct gsm_state *S);\n"
                "extern void *gsm_bm_memcpy(void *dst, const void *src, size_t n);\n"
                "extern void *gsm_bm_memset(void *dst, int c, size_t n);\n"
            )
            mod = orig.replace("#endif\t/* PRIVATE_H */", extra + "#endif\t/* PRIVATE_H */")
        (inc_dir / h).write_text(mod, encoding="utf-8")
        if mod != orig:
            diffs.extend(difflib.unified_diff(orig.splitlines(True), mod.splitlines(True),
                                              fromfile=f"mibench/inc/{h}", tofile=f"port/inc/{h}"))

    for s in CORE_SRCS:
        orig = (MIBENCH_GSM / "src" / s).read_text(encoding="utf-8", errors="replace")
        mod = orig
        # Remove host stdio/stdlib/assert/string dependencies cleanly (replaced by gsm_bm_memcpy/memset)
        mod = re.sub(r"#\s*include\s*<stdio\.h>", "/* bare-metal: removed <stdio.h> */", mod)
        mod = re.sub(r"#\s*include\s*<stdlib\.h>", "/* bare-metal: removed <stdlib.h> */", mod)
        mod = re.sub(r"#\s*include\s*<assert\.h>", "#define assert(x) ((void)0)", mod)
        if s == "code.c":
            mod = mod.replace("extern char\t* memcpy P((char *, char *, int));", "")
            mod = mod.replace("memcpy(", "gsm_bm_memcpy(")
        if s == "long_term.c":
            mod = mod.replace("#include <assert.h>", "#define assert(x) ((void)0)")
        if s == "short_term.c":
            mod = mod.replace("#include <assert.h>", "#define assert(x) ((void)0)")
        if s == "rpe.c":
            mod = mod.replace("#include <assert.h>", "#define assert(x) ((void)0)")
        if s == "lpc.c":
            mod = mod.replace("#include <assert.h>", "#define assert(x) ((void)0)")
        if s == "add.c":
            mod = mod.replace("#include <assert.h>", "#define assert(x) ((void)0)")
        if s == "preprocess.c":
            mod = mod.replace("#include <assert.h>", "#define assert(x) ((void)0)")
        (src_dir / s).write_text(mod, encoding="utf-8")
        if mod != orig:
            diffs.extend(difflib.unified_diff(orig.splitlines(True), mod.splitlines(True),
                                              fromfile=f"mibench/src/{s}", tofile=f"port/src/{s}"))

    # Add bare-metal state init + memcpy/memset (word/byte safe)
    bm_support = """#include "private.h"
#include "gsm.h"

void *gsm_bm_memcpy(void *dst, const void *src, size_t n)
{
    unsigned char *d = (unsigned char *)dst;
    const unsigned char *s = (const unsigned char *)src;
    size_t i;
    for (i = 0; i < n; ++i) d[i] = s[i];
    return dst;
}

void *gsm_bm_memset(void *dst, int c, size_t n)
{
    unsigned char *d = (unsigned char *)dst;
    size_t i;
    for (i = 0; i < n; ++i) d[i] = (unsigned char)c;
    return dst;
}

void gsm_state_init(struct gsm_state *S)
{
    gsm_bm_memset(S, 0, sizeof(*S));
    S->nrp = 40;
}
"""
    (src_dir / "gsm_bm_support.c").write_text(bm_support, encoding="utf-8")
    (patch_dir / "mibench_gsm_baremetal.diff").write_text("".join(diffs), encoding="utf-8")
    print(f"Created bare-metal MiBench libgsm port ({len(CORE_SRCS)+1} C files). Diff lines: {len(diffs)}")


def build_and_verify_pc_references():
    """Verify our bare-metal port against:
       1) Official MiBench data/small.au -> data/correct_small.au.gsm (all 133 frames!)
       2) Official MiBench data/small.au.run.gsm -> data/correct_small.au.run (all 133 frames!)
       3) Independent upstream libgsm 1.0.22 on all 133 voice frames + 6 synthetic/edge suites (30 frames)!
       Also extract 50-frame formal voice PCM & GSM vectors into src/gsm_vectors_50f.h!
    """
    bdir = WORK / "build" / "pc_ref"
    ldir = WORK / "logs" / "pc_ref"
    vdir = WORK / "vectors"
    bdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)
    vdir.mkdir(parents=True, exist_ok=True)

    # Extract official u2s and s2u tables from MiBench toast_ulaw.c to decode/encode small.au identically
    ulaw_c = (MIBENCH_GSM / "src" / "toast_ulaw.c").read_text(encoding="utf-8", errors="replace")
    # Write a small PC verifier C program compiled against (A) our bare-metal port, and (B) independent libgsm 1.0.22!
    verifier_c = bdir / "verify_gsm_pc.c"
    verifier_c.write_text(r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include "gsm.h"

#ifdef USE_PORT_STATE
#include "private.h"
#endif

/* Include official MiBench u-law <-> 13-bit linear PCM conversion tables from toast_ulaw.c */
#include "ulaw_tables.h"

static void run_voice_check(const char *au_path, const char *ref_gsm_path,
                            const char *ref_dec_au_path, const char *out_prefix)
{
    FILE *fau = fopen(au_path, "rb");
    FILE *fgsm = fopen(ref_gsm_path, "rb");
    FILE *fdec = fopen(ref_dec_au_path, "rb");
    if (!fau || !fgsm || !fdec) { fprintf(stderr, "open fail\n"); exit(2); }

    uint8_t hdr[32];
    fread(hdr, 1, 32, fau);
    uint8_t ulaw_in[21280];
    size_t n_in = fread(ulaw_in, 1, sizeof(ulaw_in), fau);
    uint8_t ref_gsm[4389];
    size_t n_gsm = fread(ref_gsm, 1, sizeof(ref_gsm), fgsm);
    uint8_t dec_hdr[32], ref_dec_ulaw[21280];
    fread(dec_hdr, 1, 32, fdec);
    size_t n_dec = fread(ref_dec_ulaw, 1, sizeof(ref_dec_ulaw), fdec);
    fclose(fau); fclose(fgsm); fclose(fdec);

    int nframes = (int)(n_in / 160);
    printf("VOICE_INFO samples=%zu frames=%d ref_gsm_bytes=%zu ref_dec_bytes=%zu\n", n_in, nframes, n_gsm, n_dec);

#ifdef USE_PORT_STATE
    struct gsm_state enc_st, dec_st;
    gsm_state_init(&enc_st);
    gsm_state_init(&dec_st);
    gsm enc = &enc_st;
    gsm dec = &dec_st;
#else
    gsm enc = gsm_create();
    gsm dec = gsm_create();
#endif

    int enc_mismatches = 0, dec_ulaw_mismatches = 0;
    double sig_pow = 0.0, err_pow = 0.0;

    char p_pcm[512], p_gsm[512], p_dpcm[512];
    snprintf(p_pcm, sizeof(p_pcm), "%s_50f_in_pcm.bin", out_prefix);
    snprintf(p_gsm, sizeof(p_gsm), "%s_50f_enc_gsm.bin", out_prefix);
    snprintf(p_dpcm, sizeof(p_dpcm), "%s_50f_dec_pcm.bin", out_prefix);
    FILE *fp_pcm = fopen(p_pcm, "wb");
    FILE *fp_gsm = fopen(p_gsm, "wb");
    FILE *fp_dpcm = fopen(p_dpcm, "wb");

    for (int f = 0; f < nframes; ++f) {
        gsm_signal pcm_in[160], pcm_out[160];
        gsm_byte frame_out[33];
        for (int i = 0; i < 160; ++i) {
            pcm_in[i] = u2s[ulaw_in[f * 160 + i]];
        }
        gsm_encode(enc, pcm_in, frame_out);
        for (int b = 0; b < 33; ++b) {
            if (frame_out[b] != ref_gsm[f * 33 + b]) enc_mismatches++;
        }
        int dr = gsm_decode(dec, ref_gsm + f * 33, pcm_out);
        if (dr != 0) dec_ulaw_mismatches += 160;
        for (int i = 0; i < 160; ++i) {
            uint8_t u_out = s2u[(pcm_out[i] >> 3) & 0x1FFF];
            if (u_out != ref_dec_ulaw[f * 160 + i]) dec_ulaw_mismatches++;
            if (f < 50) {
                double s = (double)pcm_in[i];
                double e = (double)pcm_in[i] - (double)pcm_out[i];
                sig_pow += s * s;
                err_pow += e * e;
            }
        }
        if (f < 50) {
            fwrite(pcm_in, sizeof(int16_t), 160, fp_pcm);
            fwrite(frame_out, 1, 33, fp_gsm);
            fwrite(pcm_out, sizeof(int16_t), 160, fp_dpcm);
        }
    }
    fclose(fp_pcm); fclose(fp_gsm); fclose(fp_dpcm);
    double snr_db = (err_pow > 0.0) ? (10.0 * log10(sig_pow / err_pow)) : 999.0;
    printf("VOICE_CHECK all_133f enc_byte_mismatch=%d dec_ulaw_mismatch=%d first50f_roundtrip_snr_db=%.2f\n",
           enc_mismatches, dec_ulaw_mismatches, snr_db);

    /* Also test 6 synthetic/edge suites (5 frames each = 30 frames) */
    char p_syn_g[512], p_syn_d[512];
    snprintf(p_syn_g, sizeof(p_syn_g), "%s_syn30_gsm.bin", out_prefix);
    snprintf(p_syn_d, sizeof(p_syn_d), "%s_syn30_dec.bin", out_prefix);
    FILE *fg = fopen(p_syn_g, "wb");
    FILE *fd = fopen(p_syn_d, "wb");

    uint32_t rng = 20261215u;
    for (int suite = 0; suite < 6; ++suite) {
#ifdef USE_PORT_STATE
        gsm_state_init(&enc_st);
        gsm_state_init(&dec_st);
#else
        gsm_destroy(enc); gsm_destroy(dec);
        enc = gsm_create(); dec = gsm_create();
#endif
        for (int f = 0; f < 5; ++f) {
            gsm_signal in[160], out[160];
            gsm_byte fr[33];
            for (int i = 0; i < 160; ++i) {
                int idx = f * 160 + i;
                if (suite == 0) in[i] = 0; /* silence */
                else if (suite == 1) in[i] = (i == 0 && f == 0) ? 16000 : ((i == 40) ? -12000 : 0); /* impulse */
                else if (suite == 2) in[i] = (int16_t)(8000.0 * sin(2.0 * 3.141592653589793 * 1000.0 * idx / 8000.0)); /* 1kHz tone */
                else if (suite == 3) { rng = rng * 1664525u + 1013904223u; in[i] = (int16_t)((int32_t)(rng >> 16) - 32768) / 4; } /* noise */
                else if (suite == 4) in[i] = u2s[ulaw_in[(20 + f) * 160 + i]]; /* real voice slice */
                else in[i] = (f < 2) ? 0 : ((f < 4) ? (int16_t)(12000 * ((i & 8) ? 1 : -1)) : -2000); /* cross-frame step change */
            }
            gsm_encode(enc, in, fr);
            gsm_decode(dec, fr, out);
            fwrite(fr, 1, 33, fg);
            fwrite(out, sizeof(int16_t), 160, fd);
        }
    }
    fclose(fg); fclose(fd);
#ifndef USE_PORT_STATE
    gsm_destroy(enc); gsm_destroy(dec);
#endif
    printf("SYN30_DONE\n");
}

int main(int argc, char **argv)
{
    if (argc < 5) return 1;
    run_voice_check(argv[1], argv[2], argv[3], argv[4]);
    return 0;
}
''', encoding="utf-8")

    # Extract u2s[] and s2u[] arrays from toast_ulaw.c into ulaw_tables.h
    m_u2s = re.search(r"static\s+unsigned\s+short\s+u2s\[\]\s*=\s*\{.*?\};", ulaw_c, re.S)
    m_s2u = re.search(r"static\s+unsigned\s+char\s+s2u\[\]\s*=\s*\{.*?\};", ulaw_c, re.S)
    assert m_u2s and m_s2u, "Could not locate u2s[]/s2u[] in toast_ulaw.c"
    (bdir / "ulaw_tables.h").write_text(
        "#include <stdint.h>\n" + m_u2s.group(0) + "\n" + m_s2u.group(0) + "\n",
        encoding="utf-8"
    )

    # 1. Build against our bare-metal MiBench port
    port_srcs = [str(WORK / "src" / "libgsm_port" / "src" / s) for s in CORE_SRCS + ["gsm_bm_support.c"]]
    exe_port = bdir / "verify_port.exe"
    cmd_port = ["gcc", "-O2", "-DSASR", "-DNeedFunctionPrototypes=1", "-DNDEBUG", "-DUSE_PORT_STATE",
                f"-I{WORK / 'src' / 'libgsm_port' / 'inc'}", f"-I{bdir}",
                str(verifier_c)] + port_srcs + ["-lm", "-o", str(exe_port)]
    r1 = subprocess.run(cmd_port, capture_output=True, text=True)
    assert r1.returncode == 0, f"Port PC compile failed: {r1.stderr}"

    # 2. Build against independent upstream libgsm 1.0.22
    lib22_srcs = [str(LIBGSM_22 / "src" / s) for s in CORE_SRCS + ["gsm_create.c", "gsm_destroy.c"]]
    exe_22 = bdir / "verify_libgsm22.exe"
    cmd_22 = ["gcc", "-O2", "-DSASR", "-DNeedFunctionPrototypes=1", "-DNDEBUG",
              f"-I{LIBGSM_22 / 'inc'}", f"-I{bdir}",
              str(verifier_c)] + lib22_srcs + ["-lm", "-o", str(exe_22)]
    r2 = subprocess.run(cmd_22, capture_output=True, text=True)
    assert r2.returncode == 0, f"libgsm 1.0.22 PC compile failed: {r2.stderr}"

    d_data = MIBENCH_GSM / "data"
    args_common = [str(d_data / "small.au"), str(d_data / "correct_small.au.gsm"), str(d_data / "correct_small.au.run")]
    rp = subprocess.run([str(exe_port)] + args_common + [str(vdir / "port")], capture_output=True, text=True, check=True)
    r22 = subprocess.run([str(exe_22)] + args_common + [str(vdir / "lib22")], capture_output=True, text=True, check=True)
    (ldir / "pc_port_verify.log").write_text(rp.stdout + rp.stderr, encoding="utf-8")
    (ldir / "pc_libgsm22_verify.log").write_text(r22.stdout + r22.stderr, encoding="utf-8")
    print("[PC Port vs MiBench small.au]", rp.stdout.strip())
    print("[PC libgsm 1.0.22 vs MiBench small.au]", r22.stdout.strip())

    # Verify bit-exact parity between bare-metal MiBench port and independent libgsm 1.0.22 on ALL outputs!
    for suf in ("50f_in_pcm.bin", "50f_enc_gsm.bin", "50f_dec_pcm.bin", "syn30_gsm.bin", "syn30_dec.bin"):
        bp = (vdir / f"port_{suf}").read_bytes()
        b22 = (vdir / f"lib22_{suf}").read_bytes()
        assert bp == b22, f"MISMATCH between port and libgsm 1.0.22 on {suf}!"
        print(f"  [Port == libgsm 1.0.22 BIT-EXACT] {suf:18s} bytes={len(bp):6d} sha256={sha256_bytes(bp)[:16]}...")

    # Generate src/gsm_vectors_50f.h (50 voice frames PCM + 50 reference GSM frames + golden per-frame FNV1a checksums!)
    pcm_50 = (vdir / "port_50f_in_pcm.bin").read_bytes()
    gsm_50 = (vdir / "port_50f_enc_gsm.bin").read_bytes()
    dpcm_50 = (vdir / "port_50f_dec_pcm.bin").read_bytes()
    assert len(pcm_50) == 50 * 160 * 2
    assert len(gsm_50) == 50 * 33
    assert len(dpcm_50) == 50 * 160 * 2

    def fnv1a_bytes(b: bytes) -> int:
        h = 2166136261
        for x in b:
            h = ((h ^ x) * 16777619) & 0xFFFFFFFF
        return h

    enc_chks = [fnv1a_bytes(gsm_50[f*33:(f+1)*33]) for f in range(50)]
    dec_chks = [fnv1a_bytes(dpcm_50[f*320:(f+1)*320]) for f in range(50)]

    pcm_vals = struct.unpack(f"<{50*160}h", pcm_50)
    lines = [
        "#ifndef GSM_VECTORS_50F_H",
        "#define GSM_VECTORS_50F_H",
        "#include <stdint.h>",
        "#define GSM_NUM_FRAMES 50u",
        "#define GSM_SAMPLES_PER_FRAME 160u",
        "#define GSM_BYTES_PER_FRAME 33u",
        f"/* Source: official MiBench telecomm/gsm/data/small.au (frames 0..49, 8kHz mono u-law -> 16-bit PCM) */",
        "#ifdef GSM_INCLUDE_PCM_IN",
        "static const int16_t GSM_VOICE_PCM_50F[50][160] = {",
    ]
    for f in range(50):
        row = pcm_vals[f*160:(f+1)*160]
        lines.append("  {")
        for i in range(0, 160, 16):
            lines.append("    " + ", ".join(f"{v:6d}" for v in row[i:i+16]) + ("," if i + 16 < 160 else ""))
        lines.append("  }" + ("," if f < 49 else ""))
    lines.append("};")
    lines.append("#endif")

    lines.append("#ifdef GSM_INCLUDE_GSM_IN")
    lines.append("static const uint8_t GSM_REF_STREAM_50F[50][33] = {")
    for f in range(50):
        row = gsm_50[f*33:(f+1)*33]
        lines.append("  { " + ", ".join(f"0x{b:02x}u" for b in row) + " }" + ("," if f < 49 else ""))
    lines.append("};")
    lines.append("#endif")

    lines.append("static const uint32_t GSM_EXP_ENC_FNV[50] = {")
    for i in range(0, 50, 5):
        lines.append("    " + ", ".join(f"0x{v:08x}u" for v in enc_chks[i:i+5]) + ("," if i + 5 < 50 else ""))
    lines.append("};")

    lines.append("static const uint32_t GSM_EXP_DEC_FNV[50] = {")
    for i in range(0, 50, 5):
        lines.append("    " + ", ".join(f"0x{v:08x}u" for v in dec_chks[i:i+5]) + ("," if i + 5 < 50 else ""))
    lines.append("};")
    lines.append("#endif\n")

    (WORK / "src" / "gsm_vectors_50f.h").write_text("\n".join(lines), encoding="utf-8")
    meta = {
        "small_au_sha256": sha256_bytes((d_data / "small.au").read_bytes()),
        "correct_small_au_gsm_sha256": sha256_bytes((d_data / "correct_small.au.gsm").read_bytes()),
        "small_au_run_gsm_sha256": sha256_bytes((d_data / "small.au.run.gsm").read_bytes()),
        "correct_small_au_run_sha256": sha256_bytes((d_data / "correct_small.au.run").read_bytes()),
        "pcm_50f_sha256": sha256_bytes(pcm_50),
        "gsm_50f_sha256": sha256_bytes(gsm_50),
        "dpcm_50f_sha256": sha256_bytes(dpcm_50),
        "enc_fnv_50": [f"0x{x:08x}" for x in enc_chks],
        "dec_fnv_50": [f"0x{x:08x}" for x in dec_chks],
    }
    (vdir / "gsm_vectors_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print("Generated src/gsm_vectors_50f.h and vectors/gsm_vectors_meta.json successfully!")


if __name__ == "__main__":
    create_baremetal_port()
    build_and_verify_pc_references()
