import concurrent.futures as cf
import json
import os
import pathlib
import re
import struct
import subprocess as sp
import time

os.environ["PATH"] = (
    r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;"
    + os.environ.get("PATH", "")
)

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214")
CRC_DIR = ROOT / "crc32"
VER_DIR = CRC_DIR / "offline_verify"
RTL_STD = pathlib.Path(r"D:\project\tools\tinyriscv-master\rtl")
RTL_TAG = pathlib.Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl")

ISS_C = r"""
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
"""

TB_SV = r"""`timescale 1ns/1ps
module tb;
    reg clk = 0, rst = 0;
    always #5 clk = ~clk;

    reg [31:0] rom[0:127];
    reg [31:0] ram[0:16383];
    wire [31:0] pc, addr, data, ra;
    wire req, we;
    wire [31:0] rd = ram[addr[15:2]];
    reg [31:0] base_addr, park_off, exp_magic;
    reg [1023:0] hex_path, vcd_path;
    integer is_revc, mode, i, t, wr, dwell, slip_ok, restart_done;
    reg [31:0] pc_off;

    wire in_rom = (pc >= base_addr) && (pc < base_addr + 32'h200);
    wire [31:0] inst_raw = in_rom ? rom[(pc - base_addr) >> 2] : 32'hFFFFFFFF;
    wire [31:0] inst = req ? 32'h00000001 : inst_raw;

    tinyriscv dut(
        .clk(clk), .rst(rst),
        .rib_ex_req_o(req), .rib_ex_we_o(we), .rib_ex_addr_o(addr),
        .rib_ex_data_i(rd), .rib_ex_data_o(data),
        .rib_pc_addr_o(pc), .rib_pc_data_i(inst),
`ifdef TAGGED
        .rib_ex_tag_i(4'b0),
`endif
        .jtag_reg_addr_i(5'd1), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(ra),
        .rib_hold_flag_i(req), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

    initial begin
        if (!$value$plusargs("HEX=%s", hex_path)) $fatal(1, "missing +HEX");
        if (!$value$plusargs("BASE=%h", base_addr)) base_addr = 32'h0;
        if (!$value$plusargs("PARK=%h", park_off)) $fatal(1, "missing +PARK");
        if (!$value$plusargs("MAGIC=%h", exp_magic)) exp_magic = 32'h43524331;
        if (!$value$plusargs("REVC=%d", is_revc)) is_revc = 0;
        if (!$value$plusargs("MODE=%d", mode)) mode = 0; /* 0=normal, 1=slip+4, 2=slip+8, 3=jump_ra, 4=warm_restart */
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(1, tb.clk, tb.rst, tb.pc, tb.inst, tb.req, tb.we, tb.addr, tb.data, tb.ra, tb.dwell, tb.mode);
            $dumpoff;
        end
        $readmemh(hex_path, rom);
        for (i = 0; i < 16384; i = i + 1) ram[i] = 32'hAAAAAAAA;
        t = 0; wr = 0; dwell = 0; slip_ok = 0; restart_done = 0;

        rst = 0;
        force dut.u_pc_reg.pc_o = base_addr;
        repeat(6) @(negedge clk);
        rst = 1;
        @(negedge clk);
        release dut.u_pc_reg.pc_o;
    end

    always @(posedge clk) if (rst) begin
        t = t + 1;
        if (t > 900000 || (^pc) === 1'bx || (^req) === 1'bx) begin
            $display("RTL_FATAL mode=%0d t=%0d pc=0x%08x", mode, t, pc);
            $finish;
        end
        if (!in_rom) begin
            $display("RTL_OUT_OF_RANGE mode=%0d t=%0d pc=0x%08x base=0x%08x", mode, t, pc, base_addr);
            $finish;
        end
        if (inst_raw === 32'hFFFFFFFF && !req) begin
            $display("RTL_HIT_FF mode=%0d t=%0d pc=0x%08x", mode, t, pc);
            $finish;
        end
        if (req) begin
            if ((^{addr, we}) === 1'bx || addr[31:16] != 16'h2000 || addr[1:0] != 0) begin
                $display("RTL_BAD_MEM mode=%0d t=%0d addr=0x%08x", mode, t, addr);
                $finish;
            end
            if (we) begin
                if (dwell > 4 && mode != 4) begin
                    $display("RTL_WRITE_IN_PARK mode=%0d t=%0d dwell=%0d addr=0x%08x data=0x%08x", mode, t, dwell, addr, data);
                    $finish;
                end
                ram[addr[15:2]] <= data;
                wr = wr + 1;
                if (addr == 32'h2000F000 && data == exp_magic && dwell == 0 && restart_done == 0) begin
                    dwell = 1;
                    $dumpon;
                end
            end
        end
        if (dwell > 0) begin
            dwell = dwell + 1;
            if (mode == 0) begin
                if (dwell > 14 && (ra !== (base_addr + park_off) || pc < (base_addr + park_off) || pc > (base_addr + park_off + 8))) begin
                    $display("RTL_BAD_PARK t=%0d pc=0x%08x ra=0x%08x exp=0x%08x", t, pc, ra, base_addr + park_off);
                    $finish;
                end
                if (dwell == 120) begin
                    for (i = 0; i < (is_revc ? 16 : 9); i = i + 1) $display("MB %0d %08x", i, ram[15360 + i]);
                    $display("RTL_PASS mode=0 base=0x%08x t=%0d wr=%0d ra=0x%08x pc=0x%08x", base_addr, t, wr, ra, pc);
                    $finish;
                end
            end else if (mode == 1 || mode == 2) begin
                if (dwell == 20) begin
                    force dut.u_pc_reg.pc_o = base_addr + park_off + (mode == 1 ? 32'd4 : 32'd8);
                    @(negedge clk);
                    release dut.u_pc_reg.pc_o;
                end
                if (dwell == 80) begin
                    $display("RTL_SLIP_PASS mode=%0d pc=0x%08x ra=0x%08x wr=%0d magic=0x%08x", mode, pc, ra, wr, ram[15360]);
                    $finish;
                end
            end else if (mode == 3) begin
                if (dwell == 20) begin
                    force dut.u_pc_reg.pc_o = ra;
                    @(negedge clk);
                    release dut.u_pc_reg.pc_o;
                end
                if (dwell == 80) begin
                    $display("RTL_JUMP_RA_PASS pc=0x%08x ra=0x%08x wr=%0d magic=0x%08x", pc, ra, wr, ram[15360]);
                    $finish;
                end
            end else if (mode == 4) begin
                if (dwell == 20 && restart_done == 0) begin
                    restart_done = 1;
                    rst = 0;
                    force dut.u_pc_reg.pc_o = base_addr;
                    repeat(4) @(negedge clk);
                    rst = 1;
                    @(negedge clk);
                    release dut.u_pc_reg.pc_o;
                end
                if (restart_done == 1 && dwell == 90) begin
                    $display("RTL_RESTART_OBS magic=0x%08x crc=0x%08x delta=%0d boot_seq=0x%08x res_seq=0x%08x stage=%0d",
                        ram[15360], ram[15365], ram[15368], ram[15369], ram[15370], ram[15371]);
                    $finish;
                end
            end
        end
    end
endmodule
"""


def run_cmd(cmd, log_p: pathlib.Path, timeout=180):
    r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=timeout)
    log_p.write_text(f"# CMD: {' '.join(cmd)}\n" + r.stdout, encoding="utf-8")
    return r.returncode, r.stdout


def main():
    t0 = time.time()
    VER_DIR.mkdir(parents=True, exist_ok=True)
    iss_c = VER_DIR / "iss_crc32.c"
    iss_exe = VER_DIR / "iss_crc32.exe"
    iss_c.write_text(ISS_C, encoding="utf-8")
    rc, out = run_cmd(["gcc", "-O2", "-Wall", str(iss_c), "-o", str(iss_exe)], VER_DIR / "iss_compile.log")
    assert rc == 0, f"ISS gcc failed: {out}"

    # 1. Run Full 250-round ISS across all 3 bases + perturbations for RevA, RevB, RevC
    iss_results = {}
    specs = [
        ("revA", "158", 0, "43524331"),
        ("revB", "158", 0, "43524331"),
        ("revC", "1f4", 1, "43524332"),
    ]
    print("=== PHASE 2A: FULL 250-ROUND ISS (3 BASES + PERTURBATIONS) ===", flush=True)
    for rev, park_hex, is_revc, _ in specs:
        page_p = CRC_DIR / f"{rev}_r250" / f"candidate_crc32_{rev}_r250.bin"
        rc, out = run_cmd([str(iss_exe), str(page_p), park_hex, str(is_revc)], VER_DIR / f"iss_{rev}_r250.log", timeout=120)
        assert rc == 0, f"ISS failed for {rev}: {out}"
        iss_results[rev] = out.strip().splitlines()
        print(f"--- ISS {rev} ---")
        print(out.strip(), flush=True)

    # 2. Compile dual-RTL testbenches (tinyriscv-master + Repo_Fanglongrui)
    tb_p = VER_DIR / "tb_crc32_dual.sv"
    tb_p.write_text(TB_SV, encoding="utf-8")
    vvps = {}
    for rtl_name, rtl_root in [("tinyriscv_std", RTL_STD), ("fanglongrui_tag", RTL_TAG)]:
        files = sorted((rtl_root / "core").glob("*.v")) + [
            x for x in sorted((rtl_root / "utils").glob("*.v")) if not x.name.startswith("full_handshake")
        ]
        if rtl_name == "fanglongrui_tag":
            files.append(rtl_root / "perips" / "plm.v")
        vvp_p = VER_DIR / f"crc32_{rtl_name}.vvp"
        cmd = [
            "iverilog", "-g2012", "-s", "tb",
            "-I", str(rtl_root / "core"), "-I", str(rtl_root / "utils"),
            *(["-DTAGGED"] if rtl_name == "fanglongrui_tag" else []),
            "-o", str(vvp_p), str(tb_p), *[str(x) for x in files],
        ]
        rc, out = run_cmd(cmd, VER_DIR / f"compile_{rtl_name}.log")
        assert rc == 0, f"iverilog failed for {rtl_name}: {out}"
        vvps[rtl_name] = vvp_p

    # 3. Run Dual-RTL simulations:
    #    - Normal across 3 bases (0x0, 0x80000, 0x100000) for RevA, RevB, RevC on BOTH RTLs (18 runs!)
    #    - Perturbations (modes 1=slip+4, 2=slip+8, 3=jump_ra, 4=warm_restart) at base=0 for RevA, RevB, RevC on BOTH RTLs (24 runs!)
    print("\n=== PHASE 2B: DUAL-RTL 3-BASE + PERTURBATION MATRIX (42 RUNS) ===", flush=True)
    jobs = []
    for rtl_name, vvp_p in vvps.items():
        for rev, park_hex, is_revc, magic_hex in specs:
            hex_p = CRC_DIR / f"{rev}_r1" / f"crc32_{rev}_r1.hex"
            # 3 bases normal mode
            for base_hex in ("00000000", "00080000", "00100000"):
                vcd = (VER_DIR / f"wave_{rtl_name}_{rev}_base{base_hex}.vcd") if (rev == "revC" and base_hex == "00000000") else None
                jobs.append((rtl_name, vvp_p, rev, hex_p, base_hex, park_hex, magic_hex, is_revc, 0, vcd))
            # 4 perturbation modes at base=0
            for mode in (1, 2, 3, 4):
                jobs.append((rtl_name, vvp_p, rev, hex_p, "00000000", park_hex, magic_hex, is_revc, mode, None))

    def run_rtl_job(j):
        rtl_name, vvp_p, rev, hex_p, base_hex, park_hex, magic_hex, is_revc, mode, vcd = j
        cmd = [
            "vvp", str(vvp_p),
            f"+HEX={hex_p}", f"+BASE={base_hex}", f"+PARK={park_hex}",
            f"+MAGIC={magic_hex}", f"+REVC={is_revc}", f"+MODE={mode}",
        ]
        if vcd:
            cmd.append(f"+VCD={vcd}")
        log_p = VER_DIR / f"rtl_{rtl_name}_{rev}_b{base_hex}_m{mode}.log"
        rc, out = run_cmd(cmd, log_p, timeout=120)
        key_line = ""
        mbs = {}
        for l in out.splitlines():
            if l.startswith("MB "):
                parts = l.split()
                mbs[int(parts[1])] = parts[2]
            if l.startswith("RTL_"):
                key_line = l.strip()
        return {
            "rtl": rtl_name, "rev": rev, "base": "0x" + base_hex, "mode": mode,
            "rc": rc, "key_line": key_line, "mb": mbs, "vcd": str(vcd) if vcd else "",
        }

    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        rtl_res = list(pool.map(run_rtl_job, jobs))

    for r in rtl_res:
        print(f"  [{r['rtl']:15s}] {r['rev']} base={r['base']} m={r['mode']} -> {r['key_line']} (mb5={r['mb'].get(5,'-')} mb8={int(r['mb'][8],16) if 8 in r['mb'] else '-'})", flush=True)

    # Strict assertions on all normal runs & RevC protections
    for r in rtl_res:
        if r["mode"] == 0:
            assert "RTL_PASS" in r["key_line"], f"Normal RTL fail: {r}"
            assert r["mb"].get(5) == "db7008ff", f"Bad r=1 CRC: {r}"
        elif r["mode"] in (1, 2):
            if r["rev"] == "revA":
                assert "RTL_HIT_FF" in r["key_line"], f"Expected RevA slip to hit 0xFFFFFFFF: {r}"
            else:
                assert "RTL_SLIP_PASS" in r["key_line"], f"Expected {r['rev']} slip to park safely: {r}"
        elif r["mode"] == 3:
            assert "RTL_JUMP_RA_PASS" in r["key_line"], f"Expected jump_ra pass: {r}"
        elif r["mode"] == 4:
            assert "RTL_RESTART_OBS" in r["key_line"], f"Expected restart obs: {r}"

    summary = {"elapsed_s": round(time.time() - t0, 2), "iss": iss_results, "rtl": rtl_res}
    (VER_DIR / "crc32_offline_verify_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n[DONE] Phase 2 offline verification 100% PASSED in {time.time()-t0:.1f}s (9 ISS + 42 Dual-RTL runs)!", flush=True)


if __name__ == "__main__":
    main()
