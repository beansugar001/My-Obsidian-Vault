#!/usr/bin/env python3
"""
Independent PC reference verifier for Table VIII 01 CRC32 and 13/14 IMA-ADPCM.
Also verifies exact rational bounds from Section 3 of N8-O1 prompt.
"""
import json, struct
from fractions import Fraction
from pathlib import Path

OUT_DIR = Path(r"D:\CY_SIM\N8O1\20261223_1246\pc_ref")
OUT_DIR.mkdir(parents=True, exist_ok=True)

STEP_TABLE = [
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31,
    34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143,
    157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658,
    724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024,
    3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899,
    15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767
]
INDEX_TABLE = [-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8]

def rol1_xor(words):
    chk = 0
    for w in words:
        chk = (((chk << 1) | (chk >> 31)) & 0xFFFFFFFF) ^ (w & 0xFFFFFFFF)
    return chk

def verify_crc32_ref(rounds=250):
    tbl = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = ((c >> 1) ^ 0xEDB88320) if (c & 1) else (c >> 1)
        tbl.append(c & 0xFFFFFFFF)
    buf_words = []
    t0 = 0
    for _ in range(32768 // 4):
        buf_words.append((t0 ^ 0xA55A1234) & 0xFFFFFFFF)
        t0 = (t0 + 0x04030201) & 0xFFFFFFFF
    buf_bytes = b"".join(struct.pack("<I", w) for w in buf_words)
    crc = 0xFFFFFFFF
    for _ in range(rounds):
        for b in buf_bytes:
            crc = tbl[(crc ^ b) & 0xFF] ^ (crc >> 8)
    final_crc = (~crc) & 0xFFFFFFFF
    return {
        "rounds": rounds,
        "input_words": len(buf_words),
        "input_rol_xor": f"0x{rol1_xor(buf_words):08x}",
        "final_crc": f"0x{final_crc:08x}",
        "final_crc_u32": final_crc
    }

def verify_adpcm_ref():
    # Generate exact 8000 signed 16-bit PCM samples as in adpcm_encdec_revC_r80_n8000.S
    samples = []
    for i in range(8000):
        t3 = i & 63
        if t3 < 16:
            v1 = t3
        elif t3 < 48:
            v1 = 32 - t3
        else:
            v1 = t3 - 64
        a0 = v1 * 300
        t3 = i & 255
        if t3 < 64:
            v2 = t3
        elif t3 < 192:
            v2 = 128 - t3
        else:
            v2 = t3 - 256
        a0 = (a0 + v2 * 96) & 0xFFFF
        if a0 >= 0x8000:
            a0 -= 0x10000
        samples.append(a0)
    pcm_in_words = [((samples[2*k] & 0xFFFF) | ((samples[2*k+1] & 0xFFFF) << 16)) for k in range(4000)]
    in_chk = rol1_xor(pcm_in_words)

    # Encode 1 round (identical every round since state resets each round)
    valpred, index, step = 0, 0, 7
    adpcm_bytes = bytearray()
    for k in range(0, 8000, 2):
        nib = []
        for s in (samples[k], samples[k+1]):
            diff = s - valpred
            delta = 0
            if diff < 0:
                delta = 8
                diff = -diff
            vpdiff = step >> 3
            if diff >= step:
                delta |= 4; diff -= step; vpdiff += step
            if diff >= (step >> 1):
                delta |= 2; diff -= (step >> 1); vpdiff += (step >> 1)
            if diff >= (step >> 2):
                delta |= 1; vpdiff += (step >> 2)
            valpred = (valpred - vpdiff) if (delta & 8) else (valpred + vpdiff)
            if valpred > 32767: valpred = 32767
            elif valpred < -32768: valpred = -32768
            index += INDEX_TABLE[delta]
            if index < 0: index = 0
            elif index > 88: index = 88
            step = STEP_TABLE[index]
            nib.append(delta)
        adpcm_bytes.append((nib[0] << 4) | nib[1])
    enc_valpred, enc_index = valpred, index
    enc_words = [struct.unpack("<I", adpcm_bytes[4*k:4*k+4])[0] for k in range(1000)]
    enc_chk = rol1_xor(enc_words)

    # Decode 1 round from compressed stream
    valpred, index, step = 0, 0, 7
    dec_samples = []
    for b in adpcm_bytes:
        for delta in ((b >> 4) & 0xF, b & 0xF):
            vpdiff = step >> 3
            if delta & 4: vpdiff += step
            if delta & 2: vpdiff += (step >> 1)
            if delta & 1: vpdiff += (step >> 2)
            valpred = (valpred - vpdiff) if (delta & 8) else (valpred + vpdiff)
            if valpred > 32767: valpred = 32767
            elif valpred < -32768: valpred = -32768
            index += INDEX_TABLE[delta]
            if index < 0: index = 0
            elif index > 88: index = 88
            step = STEP_TABLE[index]
            dec_samples.append(valpred)
    dec_valpred, dec_index = valpred, index
    dec_words = [((dec_samples[2*k] & 0xFFFF) | ((dec_samples[2*k+1] & 0xFFFF) << 16)) for k in range(4000)]
    dec_chk = rol1_xor(dec_words)

    (OUT_DIR / "adpcm_ref_words.json").write_text(json.dumps({
        "pcm_in_words": pcm_in_words, "enc_words": enc_words, "dec_words": dec_words
    }), encoding="utf-8")

    return {
        "in_chk": f"0x{in_chk:08x}", "in_chk_u32": in_chk,
        "enc_chk": f"0x{enc_chk:08x}", "enc_chk_u32": enc_chk,
        "dec_chk": f"0x{dec_chk:08x}", "dec_chk_u32": dec_chk,
        "enc_final_valpred": enc_valpred, "enc_final_index": enc_index,
        "dec_final_valpred": dec_valpred, "dec_final_index": dec_index
    }

def check_rational_bounds():
    # Independently verify Section 3 rational bounds
    specs = [
        ("01_CRC32", 8192000, Fraction(8, 1), Fraction(2, 1), 16),          # MB/s = 16 / C
        ("13_ADPCM_enc", 640000, Fraction(45, 1), Fraction(356, 1), 16000), # ksps = 16000 / C
        ("14_ADPCM_dec", 640000, Fraction(42, 1), Fraction(381, 1), 16000), # ksps = 16000 / C
    ]
    out = {}
    for name, units, c_pap, r_pap, num_16m in specs:
        # C in [0.95*c_pap, 1.05*c_pap] AND num_16m/C in [0.95*r_pap, 1.05*r_pap]
        # => C in [num_16m / (1.05*r_pap), num_16m / (0.95*r_pap)]
        c_lo = max(Fraction(19, 20) * c_pap, Fraction(num_16m, 1) / (Fraction(21, 20) * r_pap))
        c_hi = min(Fraction(21, 20) * c_pap, Fraction(num_16m, 1) / (Fraction(19, 20) * r_pap))
        tot_lo = int((c_lo * units).numerator // (c_lo * units).denominator) + (1 if (c_lo * units).numerator % (c_lo * units).denominator else 0)
        tot_hi = int((c_hi * units).numerator // (c_hi * units).denominator)
        out[name] = {
            "units": units,
            "c_lo_approx": round(float(c_lo), 6),
            "c_hi_approx": round(float(c_hi), 6),
            "tot_cyc_lo": tot_lo,
            "tot_cyc_hi": tot_hi
        }
    return out

if __name__ == "__main__":
    crc250 = verify_crc32_ref(250)
    crc2 = verify_crc32_ref(2)
    adpcm = verify_adpcm_ref()
    bounds = check_rational_bounds()
    assert crc250["final_crc"] == "0xa45cbd14", crc250
    assert adpcm["enc_final_valpred"] == 5717 and adpcm["enc_final_index"] == 41, adpcm
    assert adpcm["dec_final_valpred"] == 5717 and adpcm["dec_final_index"] == 41, adpcm
    assert adpcm["enc_chk"] == "0x8e4f1ecd" and adpcm["dec_chk"] == "0xd6e9dcad" and adpcm["in_chk"] == "0x8367a4c3", adpcm
    res = {"crc32_250": crc250, "crc32_2": crc2, "adpcm": adpcm, "rational_bounds": bounds}
    (OUT_DIR / "pc_ref_summary.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))
