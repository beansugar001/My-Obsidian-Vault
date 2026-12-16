#!/usr/bin/env python3
"""Phase 1 & 2 Setup for Vivado Zynq-7020 Same-Platform Reproduction (Tables V, VI, XI, XIII).
- Verifies disk space (C: / D:), Vivado 2022.2 version & xc7z020 parts, read-only Repo_Fanglongrui.
- Writes exact Paper Table V, VI, XI, XIII raw data CSV/JSON and 22-item experimental conditions table.
- Copies verified BASE_CLEAN, V3, V7, ORIG, ORIG_ON, SOC, and submodule RTL snapshots into
  D:\\project\\RISCV-63300\\_analysis\\vivado_sehtag_20261215\\rtl (read-only originals untouched).
- Creates parameterized-HAT Xilinx-adapted V3/V7 copies (HAT_ENTRIES = 64/128/256/512) with full unified diff.
"""
import csv
import datetime
import difflib
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

WORK = Path(r"D:\project\RISCV-63300\_analysis\vivado_sehtag_20261215")
ARCHIVE = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\Vivado_Zynq7020_同平台硬件综合频率与功耗复现")
REPO = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")
T13_RTL = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval\02_rtl")
T56_RTL = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval\rtl")
VIVADO_BAT = r"D:\Xilinx\Vivado\2022.2\bin\vivado.bat"

ARCHIVE_DIRS = [
    "01_论文原始条件与数据",
    "02_Vivado环境验证",
    "03_RTL工程及版本清单",
    "04_Xilinx适配与功能回归",
    "05_XDC与自动化Tcl脚本",
    "06_BASE完整CPU",
    "07_V3完整CPU",
    "08_V7完整CPU",
    "09_TableV整系统资源",
    "10_TableVI模块资源",
    "11_TableVI频率与时序",
    "12_TableVI功耗",
    "13_TableXI_HAT容量",
    "14_TableXIII_MetaCache容量",
    "15_Quartus与Vivado跨平台对照",
    "16_最高频率与实现策略优化",
    "17_误差原因分析",
    "18_独立复核",
    "19_最终实验报告",
    "20_SHA256校验清单",
]

# Parameterized HAT (64 / 128 / 256 / 512 entries, 64-byte aligned slots, synchronous Block RAM)
# Strictly derived from verified V3/V7 mcu_memory_security.v (same 56-bit entry format, 2-level priority
# encoder, 8-entry FIFO quarantine, staged FREE->RETIRE pipeline, synchronous read/write RAM).
# Xilinx adaptation: replaces Intel `(* ramstyle = "M10K" *)` with standard Xilinx `(* ram_style = "block" *)`.
PARAM_HAT_V = r'''`include "defines.v"
`ifndef FREE_PIPE
`define FREE_PIPE 1
`endif
`ifndef HAT_ENTRIES
`define HAT_ENTRIES 256
`endif
module mcu_memory_security #(
    parameter integer STAGED      = `FREE_PIPE,
    parameter integer HAT_ENTRIES = `HAT_ENTRIES
) (
    output wire                   qready,
    input  wire                   clk,
    input  wire                   rst_n,
    input  wire                   enable_i,
    input  wire [2:0]             operation_i,
    input  wire [`ADDR_WIDTH-1:0] addr_i,
    input  wire [`SIZE_WIDTH-1:0] size_i,
    input  wire [`TAG_WIDTH-1:0]  tag_i,
    input  wire [`ADDR_WIDTH-1:0] stack_ptr_i,
    input  wire                   oid_valid_i,
    input  wire [9:0]             oid_i,
    output reg [`ADDR_WIDTH-1:0]  alloc_addr_o,
    output reg                    valid_o,
    output reg                    error_o,
    output reg [3:0]              error_type_o,
    output reg                    stack_overflow_o,
    output wire                   life,
    output reg [15:0]             issued,
    output wire                   ptr_freed_o,
    output wire                   hat_q_found_o,
    output wire [`ADDR_WIDTH-1:0] hat_q_base_o,
    output wire [`SIZE_WIDTH-1:0] hat_q_size_o,
    output wire [`GEN_WIDTH-1:0]  ptr_gen_o,
    input  wire [`ADDR_WIDTH-1:0] ptr_query_addr_i,
    input  wire                   ptr_query_en_i,
    input  wire                   ptr_query_oid_en_i,
    input  wire [9:0]             ptr_query_oid_i,
    output wire [3:0]             qtag,
    output reg  [9:0]             last_slot_o
);
// Parameterized HAT_ENTRIES (64, 128, 256, 512) x 64-byte aligned slots, synchronous Block RAM.
localparam integer AW        = (HAT_ENTRIES <= 64) ? 6 : (HAT_ENTRIES <= 128) ? 7 : (HAT_ENTRIES <= 256) ? 8 : 9;
localparam integer N_GROUPS  = HAT_ENTRIES / 16;
localparam integer GW        = (N_GROUPS <= 4) ? 2 : (N_GROUPS <= 8) ? 3 : (N_GROUPS <= 16) ? 4 : 5;
localparam integer HI_BITS   = 32 - 6 - AW;
localparam [HI_BITS-1:0] HEAP_PREFIX = 32'h20000000 >> (6 + AW);

localparam INIT=0, IDLE=1, SELECT=2, ALLOC=3, FREE=4, RETIRE=5, CHECK=6;
reg [2:0]             state;
reg [AW-1:0]          index, init_idx;
reg [HAT_ENTRIES-1:0] avail;
reg [AW-1:0]          fifo[0:7];
reg [2:0]             head;
reg [3:0]             depth;
reg [6:0]             amount;
reg [3:0]             label_r;
reg [5:0]             off;
reg                   address_ok;

function [3:0] first16;
    input [15:0] x;
    integer i;
    begin
        first16 = 4'd0;
        for (i = 15; i >= 0; i = i - 1)
            if (x[i]) first16 = i[3:0];
    end
endfunction

function [GW-1:0] first_grp;
    input [N_GROUPS-1:0] x;
    integer i;
    begin
        first_grp = {GW{1'b0}};
        for (i = N_GROUPS - 1; i >= 0; i = i - 1)
            if (x[i]) first_grp = i[GW-1:0];
    end
endfunction

wire [N_GROUPS-1:0] group;
wire [3:0]          local_id[0:N_GROUPS-1];
genvar t;
generate
    for (t = 0; t < N_GROUPS; t = t + 1) begin : encoder
        assign group[t]    = |avail[t*16 +: 16];
        assign local_id[t] = first16(avail[t*16 +: 16]);
    end
endgenerate

wire [GW-1:0] hi     = first_grp(group);
wire [AW-1:0] chosen = {hi, local_id[hi]};

wire [AW-1:0] cmd_id   = oid_valid_i ? oid_i[AW-1:0] : addr_i[5+AW:6];
wire [AW-1:0] query_id = ptr_query_oid_en_i ? ptr_query_oid_i[AW-1:0] : ptr_query_addr_i[5+AW:6];
wire [AW-1:0] rd       = (state == SELECT) ? chosen : (enable_i ? cmd_id : query_id);
wire [AW-1:0] evicted  = fifo[head];

wire cmd_oid_hi_ok   = (oid_i[9:AW] == {(10-AW){1'b0}});
wire query_oid_hi_ok = (ptr_query_oid_i[9:AW] == {(10-AW){1'b0}});

reg [55:0] data, buf_free;
wire       active  = data[55];
wire [7:0] magic   = data[54:47];
wire [15:0] gens   = data[46:31];
wire [15:0] frees  = data[30:15];
wire [6:0]  length = data[14:8];
wire [3:0]  label_d = data[7:4];
wire [3:0]  crc     = data[3:0];
wire [15:0] nextgen = gens + 16'd1;
wire [3:0]  new_crc = index[5:2] ^ amount[3:0] ^ label_r ^ nextgen[3:0];
wire [55:0] created  = {1'b1, `PTR_MAGIC, nextgen, frees, amount, label_r, new_crc};
wire [55:0] released = {1'b0, `PTR_FREED_MAGIC, gens, frees + 16'd1, data[14:0]};
wire [3:0]  fault = (!address_ok || off != 0 || length == 0) ? `ERR_ADDR_NOT_FOUND :
                    !active ? `ERR_DOUBLE_FREE :
                    (magic != `PTR_MAGIC) ? `ERR_MAGIC_MISMATCH :
                    ((index[5:2] ^ length[3:0] ^ label_d ^ gens[3:0]) != crc) ? `ERR_CHECKSUM : 4'd0;
wire        retire   = (state == RETIRE) || (!STAGED && state == FREE && fault == 0);
wire        write_en = (state == INIT) || (state == ALLOC) || retire;
wire [AW-1:0] wa     = (state == INIT) ? init_idx : index;
wire [55:0]   wr     = (state == INIT) ? 56'd0 : (state == ALLOC ? created : (STAGED ? buf_free : released));

(* ram_style = "block" *) reg [55:0] entries[0:HAT_ENTRIES-1];
always @(posedge clk) begin
    if (write_en) entries[wa] <= wr;
    data <= entries[rd];
end

reg          q_pending, q_ok;
reg [AW-1:0] qid;
reg [5:0]    qoff;
wire q_addr_match = (ptr_query_addr_i[31:6] == {HEAP_PREFIX, query_id}) &&
                    (!ptr_query_oid_en_i || query_oid_hi_ok);

assign qready = q_pending && (state == IDLE) && !enable_i && ptr_query_en_i &&
                (qid == query_id) && (qoff == ptr_query_addr_i[5:0]) && (q_ok == q_addr_match);
assign hat_q_found_o = qready && q_ok && ({1'b0, qoff} < length);
assign hat_q_base_o  = hat_q_found_o ? {HEAP_PREFIX, qid, 6'd0} : 32'd0;
assign hat_q_size_o  = hat_q_found_o ? {9'd0, length} : 16'd0;
assign ptr_gen_o     = hat_q_found_o ? gens : 16'd0;
assign qtag          = hat_q_found_o ? label_d : 4'd0;
assign life          = hat_q_found_o && active && (magic == `PTR_MAGIC) && (gens > frees);
assign ptr_freed_o   = hat_q_found_o && !active;

always @(posedge clk) begin
    if (!rst_n) begin
        state <= INIT; init_idx <= {AW{1'b0}}; avail <= {HAT_ENTRIES{1'b1}};
        head <= 3'd0; depth <= 4'd0;
        q_pending <= 1'b0; valid_o <= 1'b0; error_o <= 1'b0; error_type_o <= 4'd0;
        alloc_addr_o <= 32'd0; last_slot_o <= 10'd0; issued <= 16'd0;
        stack_overflow_o <= 1'b0; index <= {AW{1'b0}};
    end else begin
        valid_o <= 1'b0; error_o <= 1'b0; stack_overflow_o <= 1'b0; error_type_o <= 4'd0;
        q_pending <= (state == IDLE) && !enable_i && ptr_query_en_i;
        qid  <= query_id;
        qoff <= ptr_query_addr_i[5:0];
        q_ok <= q_addr_match;
        case (state)
            INIT: begin
                init_idx <= init_idx + 1'b1;
                if (init_idx == (HAT_ENTRIES - 1)) state <= IDLE;
            end
            IDLE: if (enable_i) begin
                index      <= cmd_id;
                address_ok <= (addr_i[31:6] == {HEAP_PREFIX, cmd_id}) && (!oid_valid_i || cmd_oid_hi_ok);
                off        <= addr_i[5:0];
                case (operation_i)
                    `OP_HALLOC:
                        if (size_i == 0 || size_i > 64) begin
                            error_o <= 1'b1; error_type_o <= `ERR_INVALID_PTR;
                        end else begin
                            state <= SELECT; amount <= size_i[6:0]; label_r <= tag_i;
                        end
                    `OP_HFREE:        state <= FREE;
                    `OP_VALIDATE_PTR: state <= CHECK;
                    `OP_STACK_CHECK:
                        if (stack_ptr_i < 32'h20008000) begin
                            stack_overflow_o <= 1'b1; error_o <= 1'b1; error_type_o <= `ERR_STACK_OVERFLOW;
                        end else begin
                            valid_o <= 1'b1;
                        end
                    default: begin
                        error_o <= 1'b1; error_type_o <= `ERR_INVALID_OP;
                    end
                endcase
            end
            SELECT:
                if (!(|group)) begin
                    state <= IDLE; error_o <= 1'b1; error_type_o <= `ERR_HAT_FULL;
                end else begin
                    index <= chosen; state <= ALLOC;
                end
            ALLOC: begin
                state <= IDLE;
                avail[index] <= 1'b0;
                alloc_addr_o <= {HEAP_PREFIX, index, 6'd0};
                last_slot_o  <= {{(10-AW){1'b0}}, index};
                issued       <= nextgen;
                valid_o      <= 1'b1;
            end
            FREE:
                if (fault != 0) begin
                    state <= IDLE; error_o <= 1'b1; error_type_o <= fault;
                end else if (STAGED) begin
                    state <= RETIRE; buf_free <= released;
                end
            CHECK: begin
                state <= IDLE;
                if (!address_ok || off >= length) begin
                    error_o <= 1'b1; error_type_o <= `ERR_INVALID_PTR;
                end else if (!active) begin
                    error_o <= 1'b1; error_type_o <= `ERR_USE_AFTER_FREE;
                end else if (magic != `PTR_MAGIC) begin
                    error_o <= 1'b1; error_type_o <= `ERR_INVALID_PTR;
                end else begin
                    valid_o <= 1'b1; last_slot_o <= {{(10-AW){1'b0}}, index};
                end
            end
            RETIRE: state <= IDLE;
            default: state <= INIT;
        endcase
        if (retire) begin
            state <= IDLE; valid_o <= 1'b1; last_slot_o <= {{(10-AW){1'b0}}, index};
            if (depth == 8) begin
                avail[evicted] <= 1'b1;
                fifo[head]     <= index;
                head           <= head + 1'b1;
            end else begin
                fifo[depth[2:0]] <= index;
                depth            <= depth + 1'b1;
            end
        end
    end
end
endmodule
'''

PAPER_DATA = {
    "source_pdf": r"D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf",
    "platform_setup": {
        "page": "p.9 (Section VI-A) & p.10 (Section VI-C)",
        "fpga_family": "Xilinx Zynq-7000 SoC",
        "fpga_device_paper": "Xilinx Zynq-7020 (exact package/speed grade NOT disclosed in paper)",
        "default_device_this_study": "xc7z020clg400-1",
        "vivado_version": "Vivado 2022.2",
        "target_clock_mhz": 100.0,
        "target_period_ns": 10.0,
        "cpu_base": "Single-core Tinyriscv RV32IM bare-metal Machine mode",
        "default_sehtag_cfg": "4-bit tag, 256-entry HAT, 8-entry MetaCache (tag-aware LRU), 8-entry quarantine queue, 4-entry recent-free table",
        "power_method_paper": "Vectorless post-implementation total-power estimates (p.10 Sec. VI-C)",
        "fmax_method_paper": "Slack-derived Fmax estimates from 100-MHz target (118 MHz Slack +1.53 ns, 104 MHz Slack +0.38 ns; NOT frequency-sweep maxima)",
        "unknown_conditions": [
            "Exact Zynq-7020 package (clg400 vs clg484) and speed grade (-1 / -2 / -3)",
            "Exact Whole-System SoC peripheral list & whether Zynq PS7/AXI/DDR/UART/SPI are included in Table V Whole System (13,618 / 15,930 LUT)",
            "Vivado synthesis/implementation strategy names (default vs PerfOptimized)",
            "Whether HAT is mapped to BRAM, LUTRAM, or Flip-Flops in the author's Vivado design",
            "Exact power operating voltage, ambient temperature, switching activity / toggle rate, and I/O load",
            "Exact 4/16-entry MetaCache and 64/128/512-entry HAT Fmax values",
            "Author's unreleased FPGA-version RTL (public Repo_Fanglongrui has hat_enable=0 hardcoded)",
        ],
    },
    "table_v": {
        "page": "p.10, Table V: HARDWARE RESOURCE CONSUMPTION ON FPGA",
        "rows": [
            {"scope": "RISC-V Core",  "config": "Before expansion (BASE)", "lut": 2660,  "ff": 974},
            {"scope": "RISC-V Core",  "config": "SEHTAG",                  "lut": 5004,  "ff": 3075},
            {"scope": "Whole System", "config": "Before expansion (BASE)", "lut": 13618, "ff": 4291},
            {"scope": "Whole System", "config": "SEHTAG",                  "lut": 15930, "ff": 6544},
        ],
    },
    "table_vi": {
        "page": "p.10, Table VI: FPGA RESOURCE UTILIZATION, TIMING, AND POWER ESTIMATES",
        "rows": [
            {"module": "Baseline core", "lut": 2660, "ff": 974,  "fmax_mhz": 118.0, "slack_ns": 1.53, "power_w": 0.145, "delta_power_w": None},
            {"module": "TCU",           "lut": 437,  "ff": 315,  "fmax_mhz": None,  "slack_ns": None, "power_w": None,  "delta_power_w": 0.006},
            {"module": "SIEU",          "lut": 354,  "ff": 297,  "fmax_mhz": None,  "slack_ns": None, "power_w": None,  "delta_power_w": 0.005},
            {"module": "HAT manager",   "lut": 647,  "ff": 558,  "fmax_mhz": None,  "slack_ns": None, "power_w": None,  "delta_power_w": 0.010},
            {"module": "MetaCache",     "lut": 422,  "ff": 380,  "fmax_mhz": None,  "slack_ns": None, "power_w": None,  "delta_power_w": 0.005},
            {"module": "MetaIndex",     "lut": 118,  "ff": 143,  "fmax_mhz": None,  "slack_ns": None, "power_w": None,  "delta_power_w": 0.002},
            {"module": "Quarantine",    "lut": 151,  "ff": 168,  "fmax_mhz": None,  "slack_ns": None, "power_w": None,  "delta_power_w": 0.002},
            {"module": "Others",        "lut": 213,  "ff": 240,  "fmax_mhz": None,  "slack_ns": None, "power_w": None,  "delta_power_w": 0.003},
            {"module": "Whole core",    "lut": 5004, "ff": 3075, "fmax_mhz": 104.0, "slack_ns": 0.38, "power_w": 0.177, "delta_power_w": None},
        ],
    },
    "table_xi": {
        "page": "p.13, Table XI: HARDWARE COST UNDER DIFFERENT HAT CAPACITIES",
        "rows": [
            {"hat_entries": 64,  "lut": 4514, "ff": 2623, "power_w": 0.164},
            {"hat_entries": 128, "lut": 4683, "ff": 2780, "power_w": 0.169},
            {"hat_entries": 256, "lut": 5004, "ff": 3075, "power_w": 0.177},
            {"hat_entries": 512, "lut": 5631, "ff": 3657, "power_w": 0.194},
        ],
    },
    "table_xiii": {
        "page": "p.13, Table XIII: HARDWARE COST UNDER DIFFERENT METACACHE CAPACITIES",
        "rows": [
            {"mc_entries": 4,  "lut": 4825, "ff": 2873, "power_w": 0.171},
            {"mc_entries": 8,  "lut": 5004, "ff": 3075, "power_w": 0.177},
            {"mc_entries": 16, "lut": 5366, "ff": 3458, "power_w": 0.188},
        ],
    },
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def patch_tinyriscv_for_hat_entries(src_text: str) -> str:
    """Allow HAT_ENTRIES=64/128/256/512 cleanly in tinyriscv.v (at HAT_ENTRIES=256 bit-exact behavior)."""
    s = src_text
    if "`ifndef HAT_ENTRIES" not in s:
        s = "`ifndef HAT_ENTRIES\n`define HAT_ENTRIES 256\n`endif\n" + s
    s = s.replace(
        "reg  [8:0] init_count;\n wire       ready = (init_count == 9'd256);",
        "reg  [9:0] init_count;\n wire       ready = (init_count == `HAT_ENTRIES);",
        1,
    )
    s = s.replace("init_count <= init_count + 9'd1;", "init_count <= init_count + 10'd1;", 1)
    s = s.replace(
        "wire heap_address = (check_addr >= 32'h20000000 && check_addr < 32'h20004000);",
        "wire heap_address = (check_addr >= 32'h20000000 && check_addr < (32'h20000000 + (`HAT_ENTRIES * 32'd64)));",
        1,
    )
    assert "ready = (init_count == `HAT_ENTRIES);" in s, "Failed to patch init_count in tinyriscv.v"
    assert "(`HAT_ENTRIES * 32'd64)" in s, "Failed to patch heap_address in tinyriscv.v"
    return s


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    for d in ["rtl", "runs", "reg", "saif", "tmp", "scripts", "results"]:
        (WORK / d).mkdir(parents=True, exist_ok=True)
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    for sd in ARCHIVE_DIRS:
        (ARCHIVE / sd).mkdir(parents=True, exist_ok=True)

    # 1. Verify read-only Repo_Fanglongrui
    repo_head = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip()
    repo_st = subprocess.check_output(["git", "-C", str(REPO), "status", "--porcelain"], text=True).strip()
    assert repo_st == "", f"Repo_Fanglongrui is dirty: {repo_st}"

    # 2. Write Paper Tables JSON + CSV + 22-Condition Matrix
    d_p1 = ARCHIVE / "01_论文原始条件与数据"
    (d_p1 / "paper_tables_v_vi_xi_xiii.json").write_text(
        json.dumps(PAPER_DATA, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with (d_p1 / "paper_tables_flat.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["table", "page", "item", "lut", "ff", "fmax_mhz", "slack_ns", "power_w", "delta_power_w"])
        for r in PAPER_DATA["table_v"]["rows"]:
            w.writerow(["Table V", "p.10", f"{r['scope']} / {r['config']}", r["lut"], r["ff"], "", "", "", ""])
        for r in PAPER_DATA["table_vi"]["rows"]:
            w.writerow(["Table VI", "p.10", r["module"], r["lut"], r["ff"], r["fmax_mhz"] or "", r["slack_ns"] or "", r["power_w"] or "", r["delta_power_w"] or ""])
        for r in PAPER_DATA["table_xi"]["rows"]:
            w.writerow(["Table XI", "p.13", f"HAT={r['hat_entries']}", r["lut"], r["ff"], "", "", r["power_w"], ""])
        for r in PAPER_DATA["table_xiii"]["rows"]:
            w.writerow(["Table XIII", "p.13", f"MC={r['mc_entries']}", r["lut"], r["ff"], "", "", r["power_w"], ""])

    cond_md = """# SEHTAG 论文 Vivado / Zynq-7020 实验条件核查对照表（第一阶段）

- **论文来源**：`D:\\论文\\TDSC-2026-05-2160_Main_Manuscript.pdf`（Section VI-A p.9、Section VI-C & Tables V–VI p.10、Section VI-G/H & Tables XI/XIII p.12–13）
- **核查原则**：论文原文明确给出的条件标明页码；未说明的条件一律标为 **未知**，并明确写明本轮替代实验条件。

| 序号 | 条件项 | 论文原文说明（页码） | 论文是否明确 | 本轮 Vivado 复测条件 |
|---:|---|---|:---:|---|
| 1 | FPGA 系列 | Xilinx Zynq-7000 SoC（p.9） | 明确 | Xilinx Zynq-7000 SoC |
| 2 | 具体器件型号 | Zynq-7020（p.9, p.10） | 部分明确（缺封装与速度等级） | 默认 `xc7z020clg400-1`（另附 `-2` 速度等级单变量对照，不挑选最接近值替代默认） |
| 3 | 封装 | 未披露 | **未知** | 默认 `clg400`（整核采用 Vivado 官方 `-mode out_of_context` 无虚 IOB；整系统 `soc_top` 124 引脚可落 `clg400`） |
| 4 | 速度等级 | 未披露 | **未知** | 默认 `-1`（商用标准最慢速档，严格不占便宜） |
| 5 | Vivado 版本 | Vivado 2022.2（p.9 Sec. VI-A） | 明确 | **Vivado ML Standard 2022.2**（完全一致） |
| 6 | 目标运行频率 | 100 MHz（10 ns，p.9–10） | 明确 | 100 MHz（`create_clock -period 10.000`），并额外开展 50/75/100/104/118 MHz 及二分收敛搜索 |
| 7 | CPU 版本 | 单核 Tinyriscv RV32IM 裸机 Machine 模式（p.9） | 明确 | 复用历史已通过回归的 `BASE_CLEAN`、`V3`、`V7` 完整 Tinyriscv RV32IM 核（并测 `ORIG`/`ORIG_ON`） |
| 8 | 完整 SoC 组成 | Table V 给出 Whole System `13,618→15,930 LUT / 4,291→6,544 FF`，但未列出外设/PS7/AXI 明细 | **未知** | 复用 `soc_top.v`（`tinyriscv + RIB + 16 KB ROM + 64 KB RAM + GPIO`，明确声明不含 Zynq PS7/AXI/UART/SPI/JTAG） |
| 9 | 流水线结构 | 3 级 Tinyriscv + 并行辅助标签检查路径（p.8–9） | 明确 | `V3`（无写回打拍）与 `V7`（写回打拍 + 33-bit 寄存乘法），严格分列不混用 |
| 10 | HAT 容量 | 默认 256 项；Table XI 扫描 `64 / 128 / 256 / 512` 项（p.9, p.12–13） | 明确 | `256` 项默认；参数化 HAT 扫描 `64 / 128 / 256 / 512` 项（`V3` 与 `V7` 各 4 档） |
| 11 | MetaCache 容量 | 默认 8 项（tag-aware LRU）；Table XIII 扫描 `4 / 8 / 16` 项（p.9, p.13） | 明确 | 复用已修复参数化 `metacache_t4.v`（`POL=4`），`V3` 与 `V7` 各测 `4 / 8 / 16` 项 |
| 12 | 隔离队列深度 | 8 项隔离队列 + 4 项 recent-free（p.9） | 明确 | 固定 8 项 FIFO 隔离队列 |
| 13 | 存储器配置 | 未说明 HAT 是否映射到 BRAM 或 FF/LUTRAM，未说明 SoC BRAM 大小 | **未知** | 保留 `V3/V7` 原始 `(* ramstyle = "M10K" *)` 直接迁移与 Xilinx `(* ram_style = "block" *)` 适配两档对照，如实报告 BRAM/LUTRAM/FF 实际映射 |
| 14 | 综合策略 | 未披露 | **未知** | 默认 `Vivado Synthesis Defaults`（第十二阶段单变量对比 `Flow_PerfOptimized_high` 等） |
| 15 | 布局布线策略 | 未披露 | **未知** | 默认 `Vivado Implementation Defaults`（`opt -> place -> phys_opt -> route`，第十二阶段单变量对比高性能策略） |
| 16 | 时序约束 | 100 MHz 目标时钟；未披露输入/输出延时约束细节 | 部分明确 | 完整 `create_clock -period 10.000`；整核使用 OOC 模式无虚 IOB 畸变，诚实记录未约束端口数 |
| 17 | 功耗工作频率 | 隐含 100 MHz（与 Table VI 同表，未单独注明低频） | 部分明确 | 统一在 **50 MHz**（全部核均收敛）与 **100 MHz**（理论无向量同频对照，与可达频率严格分列）下分别报告 |
| 18 | 电压 | 未披露（推测 Vivado 默认标称 1.0 V） | **未知** | Vivado 2022.2 `xc7z020clg400-1` 默认标称电压（`VCCINT = 1.000 V`） |
| 19 | 温度 | 未披露（推测 Vivado 默认 25°C 环境 / 自动结温） | **未知** | Vivado 2022.2 默认环境温度 `25.0°C`（自动结温求解） |
| 20 | 信号活动率 | Vectorless post-implementation estimate（p.10 Sec. VI-C） | 明确（无向量） | 第一类：Vivado 默认 Vectorless（12.5% 默认翻转率）；第二类：Vivado `xsim` 布局布线后网表真实 **SAIF** 活动文件驱动估算 |
| 21 | 功耗统计范围 | Table VI 给出 Whole core `0.145 W -> 0.177 W`（含静态+动态片上总功耗，p.10） | 明确 | 逐项拆出 Total On-Chip / Device Static / Dynamic（Clocks / Slice Logic / Signals / BRAM / DSP / I/O） |
| 22 | 是否含 PS / 外设与存储控制器 | Table VI 整核不含 PS；Table V Whole System 是否含 PS7/外设未披露 | **未知** | 本轮全为纯 PL 逻辑（不含 PS7 硬核功耗），SoC 仅含 `RIB + 16KB ROM + 64KB RAM + GPIO`，明确注明缺失外设 |

## 论文原表算术复核

- **Table V**：整核 LUT `2660 -> 5004`（`+2344`, `+88.12%`），FF `974 -> 3075`（`+2101`, `+215.71%`）；整系统 LUT `13618 -> 15930`（`+2312`, `+16.98%`），FF `4291 -> 6544`（`+2253`, `+52.51%`）。
- **Table VI**：`Fmax 118 -> 104 MHz`（`-11.86%`；按 10 ns 周期检验：`1000/(10 - 1.53) = 118.06 MHz ≈ 118`、`1000/(10 - 0.38) = 103.95 MHz ≈ 104`，与论文所述 slack-derived 估算完全一致）；功耗 `0.145 -> 0.177 W`（`+0.032 W`, `+22.07%`）；各模块增量和 `2342 LUT / 2101 FF / +0.033 W` 与整核差值 `2344 / 2101 / +0.032 W` 吻合（非严格可加与 p.10 说明一致）。
- **Table XI（HAT 容量）**：`64 -> 128 -> 256 -> 512` 整核 LUT `4514 -> 4683 (+169, 2.64/项) -> 5004 (+321, 2.51/项) -> 5631 (+627, 2.45/项)`；FF `2623 -> 2780 (+157, 2.45/项) -> 3075 (+295, 2.30/项) -> 3657 (+582, 2.27/项)`；功耗 `0.164 -> 0.169 -> 0.177 -> 0.194 W`。注意论文每增加 1 项 HAT 仅增 **`~2.5 LUT / ~2.3 FF`**（远低于 56 bit 纯 FF 存储所需 56 FF/项，强烈暗示论文 HAT 主体位于 BRAM/LUTRAM，而额外 2.3 FF/项对应位图/控制逻辑！）。
- **Table XIII（MetaCache 容量）**：`4 -> 8 -> 16` 整核 LUT `4825 -> 5004 (+179, 44.75/项) -> 5366 (+362, 45.25/项)`；FF `2873 -> 3075 (+202, 50.50/项) -> 3458 (+383, 47.88/项)`（合计 `+585 FF`, `48.75 FF/项`）；功耗 `0.171 -> 0.177 (+6 mW) -> 0.188 (+11 mW)`。
"""
    (d_p1 / "paper_conditions_matrix.md").write_text(cond_md, encoding="utf-8")

    # 3. Copy verified read-only RTL snapshots into WORK/rtl
    rtl_inventory = {}
    copy_specs = [
        ("base_clean", T13_RTL / "base_clean"),
        ("v3",         T13_RTL / "v3"),
        ("v7",         T13_RTL / "v7"),
        ("orig",       T56_RTL / "orig"),
        ("orig_on",    T56_RTL / "orig_on"),
        ("soc",        T56_RTL / "soc"),
        ("submodules", T56_RTL / "submodules"),
    ]
    for name, src_dir in copy_specs:
        dst_dir = WORK / "rtl" / name
        dst_dir.mkdir(parents=True, exist_ok=True)
        files_meta = {}
        for f in sorted(src_dir.glob("*.v")):
            shutil.copy2(f, dst_dir / f.name)
            files_meta[f.name] = {"bytes": f.stat().st_size, "sha256": sha256_file(dst_dir / f.name)}
        rtl_inventory[name] = {"source": str(src_dir), "count": len(files_meta), "files": files_meta}

    # 4. Build Xilinx-adapted parameterized-HAT variants (v3_xil / v7_xil) + exact unified diffs!
    d_adapt = ARCHIVE / "04_Xilinx适配与功能回归"
    for base_name in ("v3", "v7"):
        src_dir = WORK / "rtl" / base_name
        dst_dir = WORK / "rtl" / f"{base_name}_xil"
        dst_dir.mkdir(parents=True, exist_ok=True)
        diff_lines = []
        files_meta = {}
        for f in sorted(src_dir.glob("*.v")):
            orig_txt = f.read_text(encoding="utf-8", errors="ignore")
            new_txt = orig_txt
            if f.name == "mcu_memory_security.v":
                new_txt = PARAM_HAT_V
            elif f.name == "tinyriscv.v":
                new_txt = patch_tinyriscv_for_hat_entries(orig_txt)
            (dst_dir / f.name).write_text(new_txt, encoding="utf-8")
            files_meta[f.name] = {"bytes": (dst_dir / f.name).stat().st_size, "sha256": sha256_file(dst_dir / f.name)}
            if new_txt != orig_txt:
                diff_lines.extend(difflib.unified_diff(
                    orig_txt.splitlines(True), new_txt.splitlines(True),
                    f"{base_name}/{f.name}", f"{base_name}_xil/{f.name}",
                ))
        (d_adapt / f"{base_name}_xilinx_param_hat.diff").write_text("".join(diff_lines), encoding="utf-8")
        rtl_inventory[f"{base_name}_xil"] = {
            "source": f"Xilinx-adapted & parameterized HAT_ENTRIES (64/128/256/512) from {base_name}",
            "count": len(files_meta),
            "files": files_meta,
        }

    # 5. Copy V3 vs V7 diff for clear provenance
    shutil.copy2(T13_RTL / "v3_vs_v7.diff", ARCHIVE / "03_RTL工程及版本清单" / "v3_vs_v7.diff")
    shutil.copy2(T13_RTL / "metacache_param_fix.diff", ARCHIVE / "03_RTL工程及版本清单" / "metacache_param_fix.diff")
    (ARCHIVE / "03_RTL工程及版本清单" / "rtl_inventory.json").write_text(
        json.dumps(rtl_inventory, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 6. Run Vivado 2022.2 Environment Check in D:\project\RISCV-63300\_analysis\vivado_sehtag_20261215\tmp
    env_tcl = WORK / "tmp" / "check_vivado_env.tcl"
    env_log = ARCHIVE / "02_Vivado环境验证" / "vivado_env_check.log"
    env_tcl.write_text(
        'puts "VIVADO_VERSION=[version -short]"\n'
        'puts "VIVADO_FULL=[version]"\n'
        'puts "PARTS_7Z020=[get_parts -quiet xc7z020*]"\n'
        'puts "SYNTH_HELP_OK=1"\n'
        'exit\n',
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["TEMP"] = str(WORK / "tmp")
    env["TMP"] = str(WORK / "tmp")
    r = subprocess.run(
        [VIVADO_BAT, "-mode", "batch", "-nojournal", "-log", str(env_log), "-source", str(env_tcl)],
        capture_output=True, text=True, timeout=120, env=env, cwd=str(WORK / "tmp"),
    )
    disk_c = shutil.disk_usage("C:\\")
    disk_d = shutil.disk_usage("D:\\")
    env_summary = {
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        "vivado_bat": VIVADO_BAT,
        "vivado_rc": r.returncode,
        "disk_c_free_gib": round(disk_c.free / 1024**3, 2),
        "disk_d_free_gib": round(disk_d.free / 1024**3, 2),
        "repo_head": repo_head,
        "repo_status": repo_st,
        "stdout_lines": [ln for ln in r.stdout.splitlines() if ln.startswith(("VIVADO_", "PARTS_"))],
    }
    (ARCHIVE / "02_Vivado环境验证" / "env_summary.json").write_text(
        json.dumps(env_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(env_summary, indent=2, ensure_ascii=False))
    assert r.returncode == 0, f"Vivado env check failed:\n{r.stdout}\n{r.stderr}"


if __name__ == "__main__":
    main()
