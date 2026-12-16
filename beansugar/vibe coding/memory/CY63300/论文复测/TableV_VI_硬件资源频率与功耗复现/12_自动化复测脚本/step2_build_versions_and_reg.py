import concurrent.futures as cf
import difflib
import json
import os
import re
import shutil
import struct
import subprocess as sp
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")
REPO_CORE = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core")
V3T = Path(r"C:\Users\24796\Documents\组\V3Timing")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")

GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")

ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")


def make_base_clean(dst: Path):
    """Build pure baseline RV32IM tinyriscv (ZERO SEHTAG modules, ZERO tag registers)."""
    dst.mkdir(parents=True, exist_ok=True)
    # Copy pure core modules from v3 (clean, verified RV32IM pipeline)
    core_files = [
        "defines.v", "gen_dff.v", "pc_reg.v", "if_id.v", "id.v", "id_ex.v",
        "ex.v", "div.v", "regs.v", "csr_reg.v", "ctrl.v", "clint.v", "rib.v", "ram.v"
    ]
    for fn in core_files:
        shutil.copy2(V3T / "v3" / fn, dst / fn)

    # Pure baseline tinyriscv.v with identical external port signature (for fair drop-in synthesis & TB!)
    tiny_clean = r"""`include "defines.v"

// Pure Baseline RV32IM tinyriscv core (ZERO SEHTAG hardware: no TCU, no SIEU/SEU,
// no BNBCache, no LDPTR/FNST/FNLD, no HAT, no MetaCache, no 4-bit register tags).
module tinyriscv(
    output reg fault_o, output reg [3:0] fault_code_o, output reg [31:0] fault_pc_o,

    input wire clk,
    input wire rst,

    output wire[`MemAddrBus] rib_ex_addr_o,
    input wire[`MemBus] rib_ex_data_i,
    output wire[`MemBus] rib_ex_data_o,
    output wire rib_ex_req_o,
    output wire rib_ex_we_o,

    output wire[`ExtTagBus] rib_ex_tag_o,
    input wire[`ExtTagBus] rib_ex_tag_i,
    output wire rib_ex_tag_we_o,

    output wire[`MemAddrBus] rib_pc_addr_o,
    input wire[`MemBus] rib_pc_data_i,

    input wire[`RegAddrBus] jtag_reg_addr_i,
    input wire[`RegBus] jtag_reg_data_i,
    input wire jtag_reg_we_i,
    output wire[`RegBus] jtag_reg_data_o,

    input wire rib_hold_flag_i,
    input wire jtag_halt_flag_i,
    input wire jtag_reset_flag_i,

    input wire[`INT_BUS] int_i
);
    wire[`InstAddrBus] pc_pc_o;
    wire[`InstBus]     if_inst_o;
    wire[`InstAddrBus] if_inst_addr_o;
    wire[`INT_BUS]     if_int_flag_o;

    wire[`RegAddrBus]  id_reg1_raddr_o, id_reg2_raddr_o, id_reg_waddr_o;
    wire[`InstBus]     id_inst_o;
    wire[`InstAddrBus] id_inst_addr_o;
    wire[`RegBus]      id_reg1_rdata_o, id_reg2_rdata_o, id_csr_rdata_o;
    wire               id_reg_we_o, id_csr_we_o;
    wire[`MemAddrBus]  id_csr_raddr_o, id_csr_waddr_o;
    wire[`MemAddrBus]  id_op1_o, id_op2_o, id_op1_jump_o, id_op2_jump_o;

    wire[`InstBus]     ie_inst_o;
    wire[`InstAddrBus] ie_inst_addr_o;
    wire               ie_reg_we_o, ie_csr_we_o;
    wire[`RegAddrBus]  ie_reg_waddr_o;
    wire[`RegBus]      ie_reg1_rdata_o, ie_reg2_rdata_o, ie_csr_rdata_o;
    wire[`MemAddrBus]  ie_csr_waddr_o, ie_op1_o, ie_op2_o, ie_op1_jump_o, ie_op2_jump_o;

    wire[`MemBus]      ex_mem_wdata_o;
    wire[`MemAddrBus]  ex_mem_raddr_o, ex_mem_waddr_o, ex_csr_waddr_o;
    wire               ex_mem_we_o, ex_mem_req_o, ex_reg_we_o, ex_csr_we_o;
    wire               ex_hold_flag_o, ex_jump_flag_o, ex_div_start_o;
    wire[`RegBus]      ex_reg_wdata_o, ex_csr_wdata_o, ex_div_dividend_o, ex_div_divisor_o;
    wire[`RegAddrBus]  ex_reg_waddr_o, ex_div_reg_waddr_o;
    wire[`InstAddrBus] ex_jump_addr_o;
    wire[2:0]          ex_div_op_o;

    wire[`RegBus]      regs_rdata1_o, regs_rdata2_o;
    wire[`RegBus]      csr_data_o, csr_clint_data_o, csr_clint_csr_mtvec, csr_clint_csr_mepc, csr_clint_csr_mstatus;
    wire               csr_global_int_en_o;

    wire[`Hold_Flag_Bus] ctrl_hold_flag_o;
    wire                 ctrl_jump_flag_o;
    wire[`InstAddrBus]   ctrl_jump_addr_o;

    wire[`RegBus]      div_result_o;
    wire               div_ready_o, div_busy_o;
    wire[`RegAddrBus]  div_reg_waddr_o;

    wire               clint_we_o, clint_int_assert_o, clint_hold_flag_o;
    wire[`MemAddrBus]  clint_waddr_o, clint_raddr_o;
    wire[`RegBus]      clint_data_o;
    wire[`InstAddrBus] clint_int_addr_o;

    assign rib_ex_addr_o   = (ex_mem_we_o == `WriteEnable) ? ex_mem_waddr_o : ex_mem_raddr_o;
    assign rib_ex_data_o   = ex_mem_wdata_o;
    assign rib_ex_req_o    = ex_mem_req_o;
    assign rib_ex_we_o     = ex_mem_we_o;
    assign rib_ex_tag_o    = 4'h0;
    assign rib_ex_tag_we_o = 1'b0;
    assign rib_pc_addr_o   = pc_pc_o;

    always @(posedge clk) begin
        if (!rst) begin
            fault_o <= 1'b0; fault_code_o <= 4'h0; fault_pc_o <= 32'h0;
        end else begin
            fault_o <= 1'b0; fault_code_o <= 4'h0; fault_pc_o <= 32'h0;
        end
    end

    pc_reg u_pc_reg(
        .clk(clk), .rst(rst), .jtag_reset_flag_i(jtag_reset_flag_i),
        .pc_o(pc_pc_o), .hold_flag_i(ctrl_hold_flag_o),
        .jump_flag_i(ctrl_jump_flag_o), .jump_addr_i(ctrl_jump_addr_o)
    );

    ctrl u_ctrl(
        .rst(rst), .jump_flag_i(ex_jump_flag_o), .jump_addr_i(ex_jump_addr_o),
        .hold_flag_ex_i(ex_hold_flag_o), .hold_flag_rib_i(rib_hold_flag_i),
        .hold_flag_o(ctrl_hold_flag_o), .hold_flag_clint_i(clint_hold_flag_o),
        .jump_flag_o(ctrl_jump_flag_o), .jump_addr_o(ctrl_jump_addr_o),
        .jtag_halt_flag_i(jtag_halt_flag_i), .hold_flag_seu_i(1'b0)
    );

    regs u_regs(
        .clk(clk), .rst(rst),
        .we_i(ex_reg_we_o), .waddr_i(ex_reg_waddr_o), .wdata_i(ex_reg_wdata_o),
        .raddr1_i(id_reg1_raddr_o), .rdata1_o(regs_rdata1_o),
        .raddr2_i(id_reg2_raddr_o), .rdata2_o(regs_rdata2_o),
        .jtag_we_i(jtag_reg_we_i), .jtag_addr_i(jtag_reg_addr_i),
        .jtag_data_i(jtag_reg_data_i), .jtag_data_o(jtag_reg_data_o),
        .tag_we_i(1'b0), .tag_addr_i(5'd0), .ext_tag_i(4'h0),
        .rdata1_tag_o(), .rdata2_tag_o(),
        .rdata1_sec_level_o(), .rdata2_sec_level_o(),
        .rdata1_trust_o(), .rdata2_trust_o(),
        .raddr3_i(5'd0), .rdata3_o(), .rdata3_tag_o(),
        .rdata3_sec_level_o(), .rdata3_trust_o()
    );

    csr_reg u_csr_reg(
        .clk(clk), .rst(rst),
        .we_i(ex_csr_we_o), .raddr_i(id_csr_raddr_o), .waddr_i(ex_csr_waddr_o),
        .data_i(ex_csr_wdata_o), .data_o(csr_data_o),
        .global_int_en_o(csr_global_int_en_o),
        .clint_we_i(clint_we_o), .clint_raddr_i(clint_raddr_o),
        .clint_waddr_i(clint_waddr_o), .clint_data_i(clint_data_o),
        .clint_data_o(csr_clint_data_o),
        .clint_csr_mtvec(csr_clint_csr_mtvec),
        .clint_csr_mepc(csr_clint_csr_mepc),
        .clint_csr_mstatus(csr_clint_csr_mstatus),
        .plbr_o(), .bnbsp_o(), .alloc_new_ptr_i(1'b0), .safety_check_en_o()
    );

    if_id u_if_id(
        .freeze(1'b0), .clk(clk), .rst(rst),
        .inst_i(rib_pc_data_i), .inst_addr_i(pc_pc_o),
        .int_flag_i(int_i), .int_flag_o(if_int_flag_o),
        .hold_flag_i(ctrl_hold_flag_o),
        .inst_o(if_inst_o), .inst_addr_o(if_inst_addr_o)
    );

    id u_id(
        .rst(rst), .inst_i(if_inst_o), .inst_addr_i(if_inst_addr_o),
        .reg1_rdata_i(regs_rdata1_o), .reg2_rdata_i(regs_rdata2_o),
        .ex_jump_flag_i(ex_jump_flag_o),
        .reg1_raddr_o(id_reg1_raddr_o), .reg2_raddr_o(id_reg2_raddr_o),
        .inst_o(id_inst_o), .inst_addr_o(id_inst_addr_o),
        .reg1_rdata_o(id_reg1_rdata_o), .reg2_rdata_o(id_reg2_rdata_o),
        .reg_we_o(id_reg_we_o), .reg_waddr_o(id_reg_waddr_o),
        .op1_o(id_op1_o), .op2_o(id_op2_o),
        .op1_jump_o(id_op1_jump_o), .op2_jump_o(id_op2_jump_o),
        .csr_rdata_i(csr_data_o), .csr_raddr_o(id_csr_raddr_o),
        .csr_we_o(id_csr_we_o), .csr_rdata_o(id_csr_rdata_o), .csr_waddr_o(id_csr_waddr_o),
        .is_security_inst_o(),
        .reg1_tag_i(1'b0), .reg2_tag_i(1'b0),
        .reg1_sec_level_i(2'b00), .reg2_sec_level_i(2'b00),
        .reg1_trust_i(1'b0), .reg2_trust_i(1'b0),
        .reg1_tag_o(), .reg2_tag_o(),
        .reg1_sec_level_o(), .reg2_sec_level_o(),
        .reg1_trust_o(), .reg2_trust_o(),
        .tag_we_o(), .ext_tag_o(), .tag_addr_o(),
        .reg3_rdata_i(32'h0), .reg3_tag_i(1'b0),
        .reg3_sec_level_i(2'b00), .reg3_sec_level_o(),
        .reg3_trust_i(1'b0), .reg3_trust_o(),
        .reg3_raddr_o(), .reg3_rdata_o(), .reg3_tag_o(), .op3_o()
    );

    id_ex u_id_ex(
        .freeze(1'b0), .clk(clk), .rst(rst),
        .inst_i(id_inst_o), .inst_addr_i(id_inst_addr_o),
        .reg_we_i(id_reg_we_o), .reg_waddr_i(id_reg_waddr_o),
        .reg1_rdata_i(id_reg1_rdata_o), .reg2_rdata_i(id_reg2_rdata_o),
        .hold_flag_i(ctrl_hold_flag_o),
        .inst_o(ie_inst_o), .inst_addr_o(ie_inst_addr_o),
        .reg_we_o(ie_reg_we_o), .reg_waddr_o(ie_reg_waddr_o),
        .reg1_rdata_o(ie_reg1_rdata_o), .reg2_rdata_o(ie_reg2_rdata_o),
        .op1_i(id_op1_o), .op2_i(id_op2_o),
        .op1_jump_i(id_op1_jump_o), .op2_jump_i(id_op2_jump_o),
        .op1_o(ie_op1_o), .op2_o(ie_op2_o),
        .op1_jump_o(ie_op1_jump_o), .op2_jump_o(ie_op2_jump_o),
        .csr_we_i(id_csr_we_o), .csr_waddr_i(id_csr_waddr_o), .csr_rdata_i(id_csr_rdata_o),
        .csr_we_o(ie_csr_we_o), .csr_waddr_o(ie_csr_waddr_o), .csr_rdata_o(ie_csr_rdata_o),
        .reg1_tag_i(1'b0), .reg2_tag_i(1'b0),
        .reg1_sec_level_i(2'b00), .reg2_sec_level_i(2'b00),
        .reg1_trust_i(1'b0), .reg2_trust_i(1'b0),
        .tag_we_i(1'b0), .tag_addr_i(5'd0), .ext_tag_i(4'h0),
        .is_security_inst_i(1'b0), .is_security_inst_o(),
        .reg1_tag_o(), .reg2_tag_o(),
        .reg1_sec_level_o(), .reg2_sec_level_o(),
        .reg1_trust_o(), .reg2_trust_o(),
        .tag_we_o(), .ext_tag_o(), .tag_addr_o(),
        .reg3_rdata_i(32'h0), .reg3_tag_i(1'b0), .op3_i(32'h0),
        .reg3_rdata_o(), .reg3_sec_level_i(2'b00), .reg3_trust_i(1'b0),
        .reg3_sec_level_o(), .reg3_trust_o(), .reg3_tag_o(), .op3_o()
    );

    ex u_ex(
        .rst(rst), .inst_i(ie_inst_o), .inst_addr_i(ie_inst_addr_o),
        .reg_we_i(ie_reg_we_o), .reg_waddr_i(ie_reg_waddr_o),
        .reg1_rdata_i(ie_reg1_rdata_o), .reg2_rdata_i(ie_reg2_rdata_o),
        .op1_i(ie_op1_o), .op2_i(ie_op2_o),
        .op1_jump_i(ie_op1_jump_o), .op2_jump_i(ie_op2_jump_o),
        .mem_rdata_i(rib_ex_data_i),
        .mem_wdata_o(ex_mem_wdata_o), .mem_raddr_o(ex_mem_raddr_o),
        .mem_waddr_o(ex_mem_waddr_o), .mem_we_o(ex_mem_we_o), .mem_req_o(ex_mem_req_o),
        .reg_wdata_o(ex_reg_wdata_o), .reg_we_o(ex_reg_we_o), .reg_waddr_o(ex_reg_waddr_o),
        .hold_flag_o(ex_hold_flag_o), .jump_flag_o(ex_jump_flag_o), .jump_addr_o(ex_jump_addr_o),
        .int_assert_i(clint_int_assert_o), .int_addr_i(clint_int_addr_o),
        .div_ready_i(div_ready_o), .div_result_i(div_result_o),
        .div_busy_i(div_busy_o), .div_reg_waddr_i(div_reg_waddr_o),
        .div_start_o(ex_div_start_o), .div_dividend_o(ex_div_dividend_o),
        .div_divisor_o(ex_div_divisor_o), .div_op_o(ex_div_op_o), .div_reg_waddr_o(ex_div_reg_waddr_o),
        .csr_we_i(ie_csr_we_o), .csr_waddr_i(ie_csr_waddr_o), .csr_rdata_i(ie_csr_rdata_o),
        .csr_wdata_o(ex_csr_wdata_o), .csr_we_o(ex_csr_we_o), .csr_waddr_o(ex_csr_waddr_o),
        .reg1_tag_i(1'b0), .reg2_tag_i(1'b0),
        .bnb_check_valid_i(1'b1), .bnb_check_en_o(),
        .seu_ready_i(1'b0), .seu_result_i(32'h0), .is_security_inst_i(1'b0),
        .tcu_result_i(32'h0), .tcu_result_tag_i(1'b0), .tcu_illegal_op_i(1'b0),
        .reg_tag_o(), .tag_we_o(), .tag_addr_o(),
        .safety_check_en_i(1'b0),
        .reg1_sec_level_i(2'b00), .reg2_sec_level_i(2'b00),
        .reg1_trust_i(1'b0), .reg2_trust_i(1'b0),
        .tcu_result_sec_level_i(2'b00), .tcu_result_trust_i(1'b0),
        .ext_tag_o(), .csr_mtvec_i(csr_clint_csr_mtvec)
    );

    div u_div(
        .clk(clk), .rst(rst),
        .dividend_i(ex_div_dividend_o), .divisor_i(ex_div_divisor_o),
        .start_i(ex_div_start_o), .op_i(ex_div_op_o), .reg_waddr_i(ex_div_reg_waddr_o),
        .result_o(div_result_o), .ready_o(div_ready_o), .busy_o(div_busy_o),
        .reg_waddr_o(div_reg_waddr_o)
    );

    clint u_clint(
        .clk(clk), .rst(rst),
        .int_flag_i(if_int_flag_o), .inst_i(id_inst_o), .inst_addr_i(id_inst_addr_o),
        .jump_flag_i(ex_jump_flag_o), .jump_addr_i(ex_jump_addr_o),
        .hold_flag_i(ctrl_hold_flag_o), .div_started_i(ex_div_start_o),
        .data_i(csr_clint_data_o), .csr_mtvec(csr_clint_csr_mtvec),
        .csr_mepc(csr_clint_csr_mepc), .csr_mstatus(csr_clint_csr_mstatus),
        .we_o(clint_we_o), .waddr_o(clint_waddr_o), .raddr_o(clint_raddr_o), .data_o(clint_data_o),
        .hold_flag_o(clint_hold_flag_o), .global_int_en_i(csr_global_int_en_o),
        .int_addr_o(clint_int_addr_o), .int_assert_o(clint_int_assert_o)
    );
endmodule
"""
    (dst / "tinyriscv.v").write_text(tiny_clean, encoding="utf-8")


def make_orig_and_orig_on(orig_dst: Path, orig_on_dst: Path):
    """Copy exact untouched Repo_Fanglongrui/rtl/core -> orig, and create live-wired HAT orig_on."""
    orig_dst.mkdir(parents=True, exist_ok=True)
    orig_on_dst.mkdir(parents=True, exist_ok=True)
    for f in REPO_CORE.glob("*.v"):
        shutil.copy2(f, orig_dst / f.name)
        shutil.copy2(f, orig_on_dst / f.name)
    # Also copy ram.v for TB simulation only (not included in core synthesis)
    shutil.copy2(V3T / "v3/ram.v", orig_dst / "ram.v")
    shutil.copy2(V3T / "v3/ram.v", orig_on_dst / "ram.v")
    # Also copy gen_dff.v from v3 ONLY to orig_on so held_dff freeze works cleanly for HALLOC/HFREE!
    shutil.copy2(V3T / "v3/gen_dff.v", orig_on_dst / "gen_dff.v")
    shutil.copy2(V3T / "v3/if_id.v", orig_on_dst / "if_id.v")
    shutil.copy2(V3T / "v3/id_ex.v", orig_on_dst / "id_ex.v")
    # Note: orig/ needs Repo's own utils/gen_dff.v! Check where gen_dff.v lives in Repo_Fanglongrui
    repo_utils = REPO_CORE.parent / "utils"
    for f in repo_utils.glob("*.v"):
        shutil.copy2(f, orig_dst / f.name)

    # Patch orig_on/tinyriscv.v to connect ORIGINAL mcu_memory_security (register-array HAT) +
    # memory_security_instruction_handler to live custom-0 opcode 0x0b (HALLOC/HFREE), freeze, and reg writeback!
    t = (orig_on_dst / "tinyriscv.v").read_text(encoding="utf-8", errors="replace")
    # 1. Add freeze to pc_reg, if_id, id_ex, and final_reg writeback
    t = t.replace(
        "    assign final_reg_we = (fnld_busy && fnld_reg_we) ? fnld_reg_we :",
        "    assign final_reg_we = orig_lifecycle ? (orig_finish_op && orig_alloc_ex && !orig_hfailed) : (fnld_busy && fnld_reg_we) ? fnld_reg_we :"
    )
    t = t.replace(
        "    assign final_reg_waddr = (fnld_busy && fnld_reg_we) ? fnld_reg_waddr :",
        "    assign final_reg_waddr = orig_lifecycle ? ie_inst_o[11:7] : (fnld_busy && fnld_reg_we) ? fnld_reg_waddr :"
    )
    t = t.replace(
        "    assign final_reg_wdata = (fnld_busy && fnld_reg_we) ? fnld_reg_wdata :",
        "    assign final_reg_wdata = orig_lifecycle ? orig_hresult : (fnld_busy && fnld_reg_we) ? fnld_reg_wdata :"
    )
    t = t.replace(
        "        .hold_flag_i(ctrl_hold_flag_o),",
        "        .hold_flag_i(orig_freeze ? `Hold_Pc : ctrl_hold_flag_o),", 1
    )
    t = t.replace("    if_id u_if_id(", "    if_id u_if_id(.freeze(orig_freeze),")
    t = t.replace("    id_ex u_id_ex(", "    id_ex u_id_ex(.freeze(orig_freeze),")

    # 2. Replace hardcoded hat_enable = 1'b0 block with live memory_security_instruction_handler wiring
    old_block = """    assign hat_enable = 1'b0;
    assign hat_operation = 3'b000;
    assign hat_addr = 32'h0;
    assign hat_size = 16'h0;
    assign hat_tag = 4'h0;"""
    new_block = """    // ORIGINAL-ON: Live wiring of original register-array u_hat + handler (no constant hat_enable=0!)
    wire orig_alloc_ex  = (ie_inst_o[6:0] == 7'h0b && ie_inst_o[14:12] == 3'd1);
    wire orig_free_ex   = (ie_inst_o[6:0] == 7'h0b && ie_inst_o[14:12] == 3'd2);
    wire orig_lifecycle = orig_alloc_ex || orig_free_ex;
    reg  orig_pending;
    wire orig_hdone, orig_hfailed;
    wire [31:0] orig_hresult;
    wire orig_start     = rst && orig_lifecycle && !orig_pending;
    wire orig_finish_op = orig_lifecycle && orig_pending && orig_hdone;
    wire orig_freeze    = orig_lifecycle && !orig_finish_op;

    always @(posedge clk) begin
        if (!rst) orig_pending <= 1'b0;
        else begin
            if (orig_start)     orig_pending <= 1'b1;
            if (orig_finish_op) orig_pending <= 1'b0;
        end
    end

    memory_security_instruction_handler u_orig_bridge(
        .clk(clk), .rst_n(rst),
        .instruction_i(ie_inst_o), .instruction_valid_i(orig_start),
        .rs1_data_i(ie_reg1_rdata_o), .rs2_data_i(ie_reg2_rdata_o),
        .rs1_tag_i(4'h0), .rs2_tag_i(4'h0),
        .security_enable_o(hat_enable), .security_operation_o(hat_operation),
        .security_addr_o(hat_addr), .security_size_o(hat_size), .security_tag_o(hat_tag),
        .security_valid_i(hat_valid), .security_error_i(hat_error), .security_alloc_addr_i(hat_alloc_addr),
        .result_o(orig_hresult), .result_valid_o(orig_hdone), .exception_o(orig_hfailed)
    );"""
    assert old_block in t, "Could not locate hardcoded hat_enable=0 block in Repo tinyriscv.v"
    t = t.replace(old_block, new_block)
    (orig_on_dst / "tinyriscv.v").write_text(t, encoding="utf-8")

    # Save diff for auditability
    a = (orig_dst / "tinyriscv.v").read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    b = t.splitlines(keepends=True)
    (ROOT / "rtl/orig_on.patch.diff").write_text("".join(difflib.unified_diff(a, b, "orig/tinyriscv.v", "orig_on/tinyriscv.v")), encoding="utf-8")


def make_submodules_and_soc():
    """Create standalone Quarantine & MetaIndex extraction modules (Table V) and Whole-System SoC wrappers."""
    sub = ROOT / "rtl/submodules"
    sub.mkdir(parents=True, exist_ok=True)

    # 1. Standalone 8-entry FIFO Quarantine + 4-entry Recent-Free module (matching v3/mcu_memory_security.v)
    (sub / "quarantine_only.v").write_text(r"""// Standalone 8-entry FIFO Quarantine Queue + 4-entry Recent-Free Table (matching Paper Section VI-F & V3 HAT)
module quarantine_only(
    input  wire        clk,
    input  wire        rst_n,
    input  wire        enq_i,
    input  wire [31:0] enq_addr_i,
    input  wire [9:0]  enq_slot_i,
    input  wire [15:0] enq_gen_i,
    input  wire        query_en_i,
    input  wire [31:0] query_addr_i,
    output reg         evict_valid_o,
    output reg  [9:0]  evict_slot_o,
    output reg  [3:0]  q_count_o,
    output wire        in_quarantine_o,
    output wire        in_recent_free_o
);
    reg [31:0] q_addr [0:7];
    reg [9:0]  q_slot [0:7];
    reg [15:0] q_gen  [0:7];
    reg [7:0]  q_valid;
    reg [2:0]  q_head, q_tail;

    reg [31:0] rf_addr [0:3];
    reg [3:0]  rf_valid;
    reg [1:0]  rf_ptr;

    wire [7:0] q_hit;
    wire [3:0] rf_hit;
    genvar i;
    generate
        for (i = 0; i < 8; i = i + 1) begin : g_q
            assign q_hit[i] = q_valid[i] && (q_addr[i] == query_addr_i);
        end
        for (i = 0; i < 4; i = i + 1) begin : g_rf
            assign rf_hit[i] = rf_valid[i] && (rf_addr[i] == query_addr_i);
        end
    endgenerate
    assign in_quarantine_o  = query_en_i && (|q_hit);
    assign in_recent_free_o = query_en_i && (|rf_hit);

    integer k;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            q_valid <= 8'h0; q_head <= 3'd0; q_tail <= 3'd0; q_count_o <= 4'd0;
            rf_valid <= 4'h0; rf_ptr <= 2'd0;
            evict_valid_o <= 1'b0; evict_slot_o <= 10'd0;
            for (k = 0; k < 8; k = k + 1) begin q_addr[k] <= 32'h0; q_slot[k] <= 10'd0; q_gen[k] <= 16'h0; end
            for (k = 0; k < 4; k = k + 1) begin rf_addr[k] <= 32'h0; end
        end else begin
            evict_valid_o <= 1'b0;
            if (enq_i) begin
                rf_addr[rf_ptr]  <= enq_addr_i;
                rf_valid[rf_ptr] <= 1'b1;
                rf_ptr           <= rf_ptr + 2'd1;
                if (q_count_o == 4'd8) begin
                    evict_valid_o  <= 1'b1;
                    evict_slot_o   <= q_slot[q_head];
                    q_addr[q_head] <= enq_addr_i;
                    q_slot[q_head] <= enq_slot_i;
                    q_gen[q_head]  <= enq_gen_i;
                    q_valid[q_head]<= 1'b1;
                    q_head         <= q_head + 3'd1;
                    q_tail         <= q_tail + 3'd1;
                end else begin
                    q_addr[q_tail] <= enq_addr_i;
                    q_slot[q_tail] <= enq_slot_i;
                    q_gen[q_tail]  <= enq_gen_i;
                    q_valid[q_tail]<= 1'b1;
                    q_tail         <= q_tail + 3'd1;
                    q_count_o      <= q_count_o + 4'd1;
                end
            end
        end
    end
endmodule
""", encoding="utf-8")

    # 2. Standalone 32-entry Register MetaIndex + Shadow Metadata table (matching v3/tinyriscv.v:1331-1341)
    (sub / "metaindex_only.v").write_text(r"""// Standalone 32-register MetaIndex & Per-Register Shadow Metadata (matching v3/tinyriscv.v:1331-1464)
module metaindex_only(
    input  wire        clk,
    input  wire        rst,
    input  wire        we_i,
    input  wire        is_alloc_i,
    input  wire        is_copy_i,
    input  wire [4:0]  waddr_i,
    input  wire [4:0]  raddr_i,
    input  wire [31:0] origin_i,
    input  wire [15:0] extent_i,
    input  wire [15:0] version_i,
    input  wire [9:0]  slot_id_i,
    output wire        has_pid_o,
    output wire [31:0] origin_o,
    output wire [15:0] extent_o,
    output wire [15:0] version_o,
    output wire [9:0]  slot_id_o
);
    reg [31:0] has_pid;
    reg [31:0] origin  [0:31];
    reg [15:0] extent  [0:31];
    reg [15:0] version [0:31];
    reg [9:0]  slot_id [0:31];

    assign has_pid_o = has_pid[raddr_i];
    assign origin_o  = origin[raddr_i];
    assign extent_o  = extent[raddr_i];
    assign version_o = version[raddr_i];
    assign slot_id_o = slot_id[raddr_i];

    integer i;
    always @(posedge clk) begin
        if (!rst) begin
            has_pid <= 32'h0;
            for (i = 0; i < 32; i = i + 1) begin
                origin[i] <= 32'h0; extent[i] <= 16'h0; version[i] <= 16'h0; slot_id[i] <= 10'd0;
            end
        end else if (we_i && waddr_i != 5'd0) begin
            if (is_alloc_i) begin
                has_pid[waddr_i] <= 1'b1;
                origin[waddr_i]  <= origin_i;
                extent[waddr_i]  <= extent_i;
                version[waddr_i] <= version_i;
                slot_id[waddr_i] <= slot_id_i;
            end else if (is_copy_i && has_pid[raddr_i]) begin
                has_pid[waddr_i] <= 1'b1;
                origin[waddr_i]  <= origin[raddr_i];
                extent[waddr_i]  <= extent[raddr_i];
                version[waddr_i] <= version[raddr_i];
                slot_id[waddr_i] <= slot_id[raddr_i];
            end else begin
                has_pid[waddr_i] <= 1'b0;
                origin[waddr_i]  <= 32'h0;
                extent[waddr_i]  <= 16'h0;
                version[waddr_i] <= 16'h0;
                slot_id[waddr_i] <= 10'd0;
            end
        end
    end
endmodule
""", encoding="utf-8")

    # 3. Synthesizable Whole-System SoC wrapper (tinyriscv + rib + 16KB synchronous ROM + 64KB synchronous RAM)
    soc = ROOT / "rtl/soc"
    soc.mkdir(parents=True, exist_ok=True)
    (soc / "soc_top.v").write_text(r"""`include "defines.v"

// Synthesizable Whole-System SoC Top (tinyriscv + RIB + 16KB ROM + 64KB RAM) for Table V Whole-System ablation
module soc_top(
    input  wire        clk,
    input  wire        rst,
    input  wire [7:0]  int_i,
    input  wire        rom_we_i,
    input  wire [11:0] rom_waddr_i,
    input  wire [31:0] rom_wdata_i,
    output wire        fault_o,
    output wire [3:0]  fault_code_o,
    output wire [31:0] fault_pc_o,
    output wire [31:0] gpio_out_o
);
    wire [31:0] m0_addr, m0_wdata, m0_rdata, m1_addr, m1_rdata;
    wire        m0_req, m0_we, m0_tag_we, rib_hold;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] s0_addr, s0_wdata, s1_addr, s1_wdata, s2_addr, s2_wdata;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s0_we, s1_we, s1_tag_we, s2_we, s3_we, s4_we, s5_we, s6_we, s6_clr;
    wire [3:0]  s1_tag_o;

    // 16 KB M10K Instruction ROM (4096 x 32b)
    reg [31:0] rom_mem [0:4095];
    reg [31:0] s0_rdata_r;
    always @(posedge clk) begin
        if (rom_we_i) rom_mem[rom_waddr_i] <= rom_wdata_i;
        s0_rdata_r <= rom_mem[s0_addr[13:2]];
    end

    // 64 KB M10K Data RAM (16384 x 32b)
    reg [31:0] ram_mem [0:16383];
    reg [31:0] s2_rdata_r;
    always @(posedge clk) begin
        if (s2_we) ram_mem[s2_addr[15:2]] <= s2_wdata;
        s2_rdata_r <= ram_mem[s2_addr[15:2]];
    end

    reg [31:0] gpio_reg;
    always @(posedge clk) begin
        if (!rst) gpio_reg <= 32'h0;
        else if (s3_we) gpio_reg <= s3_wdata;
    end
    assign gpio_out_o = gpio_reg;

    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata_r), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(32'h0), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(4'h0), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata_r), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(gpio_reg), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(32'h0), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(32'h0), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold),
        .s6_addr_o(s6_addr), .s6_data_o(s6_wdata), .s6_data_i(32'h0), .s6_we_o(s6_we),
        .s6_clear_o(s6_clr), .s6_ptr_id_o(s6_pid)
    );

    tinyriscv u_cpu (
        .clk(clk), .rst(rst),
        .fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0),
        .int_i(int_i)
    );
endmodule
""", encoding="utf-8")


def setup_all_rtl():
    for v in ("v2", "v3", "v6", "v7"):
        dst = ROOT / "rtl" / v
        dst.mkdir(parents=True, exist_ok=True)
        for f in (V3T / v).glob("*.v"):
            shutil.copy2(f, dst / f.name)
    # base_v3flag is an exact copy of v3 (compiled with -DBASE_MODE)
    dst_bv3 = ROOT / "rtl/base_v3flag"
    dst_bv3.mkdir(parents=True, exist_ok=True)
    for f in (V3T / "v3").glob("*.v"):
        shutil.copy2(f, dst_bv3 / f.name)

    make_base_clean(ROOT / "rtl/base_clean")
    make_orig_and_orig_on(ROOT / "rtl/orig", ROOT / "rtl/orig_on")
    make_submodules_and_soc()
    print("[OK] Created all 8 independent RTL versions + submodules + SoC wrapper")


def write_regression_fw_and_tb():
    fw_dir = ROOT / "fw"
    fw_dir.mkdir(parents=True, exist_ok=True)
    tb_dir = ROOT / "tb"
    tb_dir.mkdir(parents=True, exist_ok=True)

    (fw_dir / "link.lds").write_text("""OUTPUT_ARCH("riscv")
ENTRY(_start)
MEMORY {
    ROM (rx)  : ORIGIN = 0x00000000, LENGTH = 32K
    RAM (rwx) : ORIGIN = 0x20004000, LENGTH = 48K
}
SECTIONS {
    .text : { *(.text.init) *(.text .text.*) *(.rodata .rodata.*) . = ALIGN(4); } > ROM
    .data : { _data_start = .; *(.data .data.*) *(.sdata .sdata.*) . = ALIGN(4); _data_end = .; } > RAM AT > ROM
    _data_lma = LOADADDR(.data);
    .bss (NOLOAD) : { _bss_start = .; *(.bss .bss.*) *(.sbss .sbss.*) *(COMMON) . = ALIGN(4); _bss_end = .; } > RAM
    _stack_top = ORIGIN(RAM) + LENGTH(RAM) - 16;
}
""", encoding="utf-8")

    (fw_dir / "crt0.S").write_text(""".section .text.init, "ax"
.globl _start
_start:
    la sp, _stack_top
    la t0, _data_lma
    la t1, _data_start
    la t2, _data_end
1:  bgeu t1, t2, 2f
    lw t3, 0(t0)
    sw t3, 0(t1)
    addi t0, t0, 4
    addi t1, t1, 4
    j 1b
2:  la t0, _bss_start
    la t1, _bss_end
3:  bgeu t0, t1, 4f
    sw zero, 0(t0)
    addi t0, t0, 4
    j 3b
4:  li t0, 80
5:  addi t0, t0, -1
    bnez t0, 5b
    call main
99: j 99b
""", encoding="utf-8")

    # Unified self-checking benchmark firmware (WORKLOAD: 0=CRC32, 1=AES128, 2=HAT_LIFECYCLE, 3=MC_HIT_MISS)
    (fw_dir / "bench.c").write_text(r"""#include <stdint.h>

#define MMIO_CTRL   (*(volatile uint32_t *)0x30000000u)
#define MMIO_RESULT (*(volatile uint32_t *)0x30000004u)
#define MMIO_EXTRA  (*(volatile uint32_t *)0x30000008u)

#ifndef WORKLOAD
#define WORKLOAD 0
#endif

static inline uint32_t rdcycle(void) {
    uint32_t c;
    asm volatile ("csrr %0, 0xC00" : "=r"(c));
    return c;
}

#if WORKLOAD == 0
/* Standard IEEE 802.3 CRC32 (self-check "123456789" -> 0xCBF43926 + 256-byte stream) */
static uint32_t crc32_calc(const uint8_t *buf, uint32_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < len; i++) {
        crc ^= (uint32_t)buf[i];
        for (int b = 0; b < 8; b++) {
            uint32_t mask = -(crc & 1u);
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return ~crc;
}

int main(void) {
    static const uint8_t vec[9] = {'1','2','3','4','5','6','7','8','9'};
    static uint8_t data[256];
    for (uint32_t i = 0; i < 256u; i++) data[i] = (uint8_t)((i * 37u + 13u) & 0xFFu);
    MMIO_CTRL = 1u; /* start measured window */
    uint32_t c0 = rdcycle();
    uint32_t chk1 = crc32_calc(vec, 9u);
    uint32_t chk2 = 0;
    for (int rep = 0; rep < 4; rep++) chk2 ^= crc32_calc(data, 256u);
    uint32_t c1 = rdcycle();
    MMIO_CTRL = 2u; /* end measured window */
    MMIO_RESULT = chk1;
    MMIO_EXTRA  = c1 - c0;
    MMIO_CTRL   = (chk1 == 0xCBF43926u && chk2 == 0u) ? 0x10u : 0xDEADu;
    return 0;
}

#elif WORKLOAD == 1
/* Standard FIPS-197 AES-128 ECB Encryption (key=2b7e1516..., pt=3243f6a8... -> ct=3925841d02dc09fbdc118597196a0b32) */
static const uint8_t sbox[256] = {
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16
};
static const uint8_t rcon[10] = {0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36};
static inline uint8_t xtime(uint8_t x) { return (uint8_t)((x << 1) ^ ((x & 0x80u) ? 0x1bu : 0u)); }

static void aes_key_exp(const uint8_t key[16], uint8_t rk[176]) {
    for (int i = 0; i < 16; i++) rk[i] = key[i];
    for (int i = 4; i < 44; i++) {
        uint8_t t0 = rk[(i-1)*4+0], t1 = rk[(i-1)*4+1], t2 = rk[(i-1)*4+2], t3 = rk[(i-1)*4+3];
        if ((i & 3) == 0) {
            uint8_t tmp = sbox[t0];
            t0 = sbox[t1] ^ rcon[(i >> 2) - 1]; t1 = sbox[t2]; t2 = sbox[t3]; t3 = tmp;
        }
        rk[i*4+0] = rk[(i-4)*4+0] ^ t0; rk[i*4+1] = rk[(i-4)*4+1] ^ t1;
        rk[i*4+2] = rk[(i-4)*4+2] ^ t2; rk[i*4+3] = rk[(i-4)*4+3] ^ t3;
    }
}

static void aes_enc_block(const uint8_t rk[176], uint8_t st[16]) {
    for (int i = 0; i < 16; i++) st[i] ^= rk[i];
    for (int r = 1; r <= 10; r++) {
        uint8_t t[16];
        for (int i = 0; i < 16; i++) t[i] = sbox[st[i]];
        st[0]=t[0]; st[4]=t[4]; st[8]=t[8];   st[12]=t[12];
        st[1]=t[5]; st[5]=t[9]; st[9]=t[13];  st[13]=t[1];
        st[2]=t[10];st[6]=t[14];st[10]=t[2];  st[14]=t[6];
        st[3]=t[15];st[7]=t[3]; st[11]=t[7];  st[15]=t[11];
        if (r < 10) {
            for (int c = 0; c < 4; c++) {
                uint8_t a0=st[c*4], a1=st[c*4+1], a2=st[c*4+2], a3=st[c*4+3];
                uint8_t xr = a0 ^ a1 ^ a2 ^ a3;
                st[c*4+0] = a0 ^ xr ^ xtime(a0 ^ a1);
                st[c*4+1] = a1 ^ xr ^ xtime(a1 ^ a2);
                st[c*4+2] = a2 ^ xr ^ xtime(a2 ^ a3);
                st[c*4+3] = a3 ^ xr ^ xtime(a3 ^ a0);
            }
        }
        for (int i = 0; i < 16; i++) st[i] ^= rk[r*16 + i];
    }
}

int main(void) {
    static const uint8_t key[16] = {0x2b,0x7e,0x15,0x16,0x28,0xae,0xd2,0xa6,0xab,0xf7,0x15,0x88,0x09,0xcf,0x4f,0x3c};
    static const uint8_t pt[16]  = {0x32,0x43,0xf6,0xa8,0x88,0x5a,0x30,0x8d,0x31,0x31,0x98,0xa2,0xe0,0x37,0x07,0x34};
    static const uint8_t exp[16] = {0x39,0x25,0x84,0x1d,0x02,0xdc,0x09,0xfb,0xdc,0x11,0x85,0x97,0x19,0x6a,0x0b,0x32};
    uint8_t rk[176], st[16];
    MMIO_CTRL = 1u;
    uint32_t c0 = rdcycle();
    aes_key_exp(key, rk);
    uint32_t ok = 1u;
    for (int rep = 0; rep < 8; rep++) {
        for (int i = 0; i < 16; i++) st[i] = pt[i];
        aes_enc_block(rk, st);
        for (int i = 0; i < 16; i++) if (st[i] != exp[i]) ok = 0u;
    }
    uint32_t c1 = rdcycle();
    MMIO_CTRL = 2u;
    uint32_t w0 = ((uint32_t)st[0] << 24) | ((uint32_t)st[1] << 16) | ((uint32_t)st[2] << 8) | st[3];
    MMIO_RESULT = w0;
    MMIO_EXTRA  = c1 - c0;
    MMIO_CTRL   = ok ? 0x10u : 0xDEADu;
    return 0;
}

#elif WORKLOAD == 2
/* HAT Allocation/Free + Checked Heap R/W (same 64-byte pool & verified sum across BASE and SEHTAG) */
#ifdef FW_BASE
static uint32_t used[8];
static uint32_t hint = 0;
static uint32_t sw_alloc(void) {
    for (uint32_t k = 0; k < 256u; k++) {
        uint32_t idx = (hint + k) & 255u;
        if ((used[idx >> 5] & (1u << (idx & 31u))) == 0u) {
            used[idx >> 5] |= (1u << (idx & 31u));
            hint = (idx + 1u) & 255u;
            return 0x20000000u + (idx << 6);
        }
    }
    return 0u;
}
static void sw_free(uint32_t p) {
    uint32_t idx = (p - 0x20000000u) >> 6;
    used[idx >> 5] &= ~(1u << (idx & 31u));
}
#endif

int main(void) {
    uint32_t sum = 0, expect = 0;
    MMIO_CTRL = 1u;
    uint32_t c0 = rdcycle();
    for (uint32_t i = 0; i < 32u; i++) {
        uint32_t a = 0x1000u + i * 7u;
        uint32_t b = 0x2000u + i * 13u;
        expect += (a + b) ^ (a << 1);
#ifdef FW_BASE
        volatile uint32_t *p = (volatile uint32_t *)sw_alloc();
        p[0] = a; p[1] = b; p[2] = a << 1;
        uint32_t r0 = p[0], r1 = p[1], r2 = p[2];
        sum += (r0 + r1) ^ r2;
        sw_free((uint32_t)p);
#else
        uint32_t res;
        asm volatile (
            "li t4, 64\n\t li t5, 5\n\t"
            ".insn r 0x0b, 1, 0, s2, t4, t5\n\t"
            "sw %1, 0(s2)\n\t sw %2, 4(s2)\n\t slli t4, %1, 1\n\t sw t4, 8(s2)\n\t"
            "lw t4, 0(s2)\n\t lw t5, 4(s2)\n\t add %0, t4, t5\n\t"
            "lw t4, 8(s2)\n\t xor %0, %0, t4\n\t"
            ".insn r 0x0b, 2, 0, x0, s2, x0\n\t"
            : "=&r"(res) : "r"(a), "r"(b) : "s2","t4","t5","memory"
        );
        sum += res;
#endif
    }
    uint32_t c1 = rdcycle();
    MMIO_CTRL = 2u;
    MMIO_RESULT = sum;
    MMIO_EXTRA  = c1 - c0;
    MMIO_CTRL   = (sum == expect) ? 0x10u : 0xDEADu;
    return 0;
}

#elif WORKLOAD == 3
/* MetaCache Hit (4 objects) + Miss (10 objects) mixed checked heap workload */
#ifdef FW_BASE
static uint32_t sw_base_addrs[10] = {
    0x20000000u, 0x20000040u, 0x20000080u, 0x200000C0u, 0x20000100u,
    0x20000140u, 0x20000180u, 0x200001C0u, 0x20000200u, 0x20000240u
};
#endif

int main(void) {
    uint32_t acc = 0;
    MMIO_CTRL = 1u;
    uint32_t c0 = rdcycle();
#ifdef FW_BASE
    for (uint32_t i = 0; i < 10u; i++) *(volatile uint32_t *)sw_base_addrs[i] = i + 1u;
    for (uint32_t r = 0; r < 64u; r++) {
        /* 4-object hit phase */
        for (uint32_t i = 0; i < 4u; i++) acc += *(volatile uint32_t *)sw_base_addrs[i];
        /* 10-object miss phase */
        for (uint32_t i = 0; i < 10u; i++) acc += *(volatile uint32_t *)sw_base_addrs[i];
    }
#else
    register uint32_t p0 asm("s2"), p1 asm("s3"), p2 asm("s4"), p3 asm("s5"), p4 asm("s6");
    register uint32_t p5 asm("s7"), p6 asm("s8"), p7 asm("s9"), p8 asm("s10"), p9 asm("s11");
    asm volatile (
        "li t4, 64\n\t li t5, 5\n\t"
        ".insn r 0x0b, 1, 0, %0, t4, t5\n\t .insn r 0x0b, 1, 0, %1, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %2, t4, t5\n\t .insn r 0x0b, 1, 0, %3, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %4, t4, t5\n\t .insn r 0x0b, 1, 0, %5, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %6, t4, t5\n\t .insn r 0x0b, 1, 0, %7, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %8, t4, t5\n\t .insn r 0x0b, 1, 0, %9, t4, t5\n\t"
        "li t4, 1\n\t sw t4,0(%0)\n\t li t4, 2\n\t sw t4,0(%1)\n\t"
        "li t4, 3\n\t sw t4,0(%2)\n\t li t4, 4\n\t sw t4,0(%3)\n\t"
        "li t4, 5\n\t sw t4,0(%4)\n\t li t4, 6\n\t sw t4,0(%5)\n\t"
        "li t4, 7\n\t sw t4,0(%6)\n\t li t4, 8\n\t sw t4,0(%7)\n\t"
        "li t4, 9\n\t sw t4,0(%8)\n\t li t4, 10\n\t sw t4,0(%9)\n\t"
        : "=r"(p0),"=r"(p1),"=r"(p2),"=r"(p3),"=r"(p4),"=r"(p5),"=r"(p6),"=r"(p7),"=r"(p8),"=r"(p9)
        :: "t4","t5","memory"
    );
    for (uint32_t r = 0; r < 64u; r++) {
        uint32_t t;
        asm volatile (
            "lw t4,0(%1)\n\t lw t5,0(%2)\n\t add %0,t4,t5\n\t"
            "lw t4,0(%3)\n\t lw t5,0(%4)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%1)\n\t lw t5,0(%2)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%3)\n\t lw t5,0(%4)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%5)\n\t lw t5,0(%6)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%7)\n\t lw t5,0(%8)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%9)\n\t lw t5,0(%10)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            : "=&r"(t)
            : "r"(p0),"r"(p1),"r"(p2),"r"(p3),"r"(p4),"r"(p5),"r"(p6),"r"(p7),"r"(p8),"r"(p9)
            : "t4","t5","memory"
        );
        acc += t;
    }
    asm volatile (
        ".insn r 0x0b, 2, 0, x0, %0, x0\n\t .insn r 0x0b, 2, 0, x0, %1, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %2, x0\n\t .insn r 0x0b, 2, 0, x0, %3, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %4, x0\n\t .insn r 0x0b, 2, 0, x0, %5, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %6, x0\n\t .insn r 0x0b, 2, 0, x0, %7, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %8, x0\n\t .insn r 0x0b, 2, 0, x0, %9, x0\n\t"
        :: "r"(p0),"r"(p1),"r"(p2),"r"(p3),"r"(p4),"r"(p5),"r"(p6),"r"(p7),"r"(p8),"r"(p9)
        : "memory"
    );
#endif
    uint32_t c1 = rdcycle();
    MMIO_CTRL = 2u;
    MMIO_RESULT = acc;
    MMIO_EXTRA  = c1 - c0;
    MMIO_CTRL   = (acc == 64u * (10u + 55u)) ? 0x10u : 0xDEADu;
    return 0;
}
#endif
""", encoding="utf-8")

    # Generic regression + VCD-window capture TB (supports both tinyriscv with/without fault_o via `ifdef NO_FAULT_PORTS)
    (tb_dir / "tb_reg_vcd.v").write_text(r"""`timescale 1ns/1ps
`include "defines.v"

module tb_reg_vcd;
    reg clk = 1'b0;
    reg rst = 1'b0;
    integer half_period_ns;
    initial begin
        if (!$value$plusargs("HALF_NS=%d", half_period_ns)) half_period_ns = 10; /* 50 MHz default -> 20ns */
    end
    always #(half_period_ns) clk = ~clk;

    wire [31:0] m0_addr, m0_wdata, m0_rdata, m1_addr, m1_rdata;
    wire        m0_req, m0_we, m0_tag_we, rib_hold;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] s0_addr, s0_wdata, s0_rdata, s1_addr, s1_wdata, s2_addr, s2_wdata, s2_rdata;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s0_we, s1_we, s1_tag_we, s2_we, s3_we, s4_we, s5_we, s6_we, s6_clr;
    wire [3:0]  s1_tag_o, ram_tag_o;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    reg [31:0] rom [0:8191];
    assign s0_rdata = rom[s0_addr[14:2]];

    ram u_ram (
        .clk(clk), .rst(rst),
        .we_i(s2_we), .addr_i(s2_addr - 32'h20000000), .data_i(s2_wdata), .data_o(s2_rdata),
        .tag_we_i(1'b0), .tag_i(4'h0), .tag_o(ram_tag_o)
    );

    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(32'h0), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(4'h0), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(32'h0), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(32'h0), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(32'h0), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold),
        .s6_addr_o(s6_addr), .s6_data_o(s6_wdata), .s6_data_i(32'h0), .s6_we_o(s6_we),
        .s6_clear_o(s6_clr), .s6_ptr_id_o(s6_pid)
    );

    tinyriscv dut (
`ifndef NO_FAULT_PORTS
        .fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),
`endif
        .clk(clk), .rst(rst),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0),
        .int_i(8'b0)
    );
`ifdef NO_FAULT_PORTS
    assign fault_o = 1'b0; assign fault_code_o = 4'h0; assign fault_pc_o = 32'h0;
`endif

    reg [1023:0] rom_path, vcd_path, ver_name, wl_name;
    integer max_cyc, cyc, i, vcd_en, faults;
    reg [31:0] res_val, extra_val;
    reg [63:0] c_start, c_end;

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: +ROM"); $finish; end
        if (!$value$plusargs("VER=%s", ver_name)) ver_name = "v3";
        if (!$value$plusargs("WL=%s", wl_name)) wl_name = "crc32";
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 300000;
        vcd_en = 0;
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            vcd_en = 1;
            $dumpfile(vcd_path);
            $dumpvars(0, dut);
            $dumpoff;
        end
        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);
        res_val = 0; extra_val = 0; c_start = 0; c_end = 0; faults = 0;
        rst = 1'b0; repeat (4) @(negedge clk); rst = 1'b1;

        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;
            if (fault_o === 1'b1) faults = faults + 1;
            if (s3_we == `WriteEnable) begin
                case (s3_addr[7:0])
                    8'h00: begin
                        if (s3_wdata == 32'h1) begin
                            c_start = cyc;
                            if (vcd_en) $dumpon;
                        end else if (s3_wdata == 32'h2) begin
                            c_end = cyc;
                            if (vcd_en) $dumpoff;
                        end else if (s3_wdata == 32'h10 || s3_wdata == 32'hDEAD) begin
                            $display("REG_SUMMARY ver=%0s wl=%0s pass=%0d res=0x%08x csr_cyc=%0d tb_cyc=%0d faults=%0d total_cyc=%0d",
                                ver_name, wl_name, (s3_wdata == 32'h10 ? 1 : 0), res_val, extra_val, (c_end - c_start), faults, cyc);
                            $finish;
                        end
                    end
                    8'h04: res_val   <= s3_wdata;
                    8'h08: extra_val <= s3_wdata;
                endcase
            end
        end
        $display("REG_TIMEOUT ver=%0s wl=%0s pc=0x%08x res=0x%08x faults=%0d total_cyc=%0d",
            ver_name, wl_name, m1_addr, res_val, faults, cyc);
        $finish;
    end
endmodule
""", encoding="utf-8")


def compile_fw(wl_id, base_mode, slug):
    bdir = ROOT / "build/fw"
    bdir.mkdir(parents=True, exist_ok=True)
    elf = bdir / f"{slug}.elf"
    binf = bdir / f"{slug}.bin"
    hexf = bdir / f"{slug}.hex"
    defs = [f"-DWORKLOAD={wl_id}"] + (["-DFW_BASE"] if base_mode else [])
    cmd = [GCC, "-nostdlib", "-ffreestanding", "-march=rv32im", "-mabi=ilp32", "-O2",
           "-T", str(ROOT / "fw/link.lds")] + defs + ["-o", str(elf), str(ROOT / "fw/crt0.S"), str(ROOT / "fw/bench.c")]
    sp.run(cmd, check=True, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, env=ENV)
    sp.run([OBJCOPY, "-O", "binary", str(elf), str(binf)], check=True, env=ENV)
    raw = binf.read_bytes()
    if len(raw) % 4 != 0:
        raw += b"\x00" * (4 - len(raw) % 4)
    hexf.write_text("".join(f"{w[0]:08x}\n" for w in struct.iter_unpack("<I", raw)), encoding="utf-8")
    return str(hexf)


def run_regression():
    (ROOT / "build/sim").mkdir(parents=True, exist_ok=True)
    (ROOT / "logs/reg").mkdir(parents=True, exist_ok=True)
    (ROOT / "vcd").mkdir(parents=True, exist_ok=True)

    fws = {
        "crc32":        compile_fw(0, True,  "crc32"),
        "aes128":       compile_fw(1, True,  "aes128"),
        "hat_base":     compile_fw(2, True,  "hat_base"),
        "hat_sehtag":   compile_fw(2, False, "hat_sehtag"),
        "mc_base":      compile_fw(3, True,  "mc_base"),
        "mc_sehtag":    compile_fw(3, False, "mc_sehtag"),
    }
    print("[OK] Compiled all 6 regression & power-workload firmwares")

    vers = [
        ("base_clean",  ROOT / "rtl/base_clean",  []),
        ("base_v3flag", ROOT / "rtl/base_v3flag", ["-DBASE_MODE"]),
        ("orig",        ROOT / "rtl/orig",        ["-DNO_FAULT_PORTS"]),
        ("orig_on",     ROOT / "rtl/orig_on",     ["-DNO_FAULT_PORTS"]),
        ("v2",          ROOT / "rtl/v2",          []),
        ("v3",          ROOT / "rtl/v3",          []),
        ("v6",          ROOT / "rtl/v6",          []),
        ("v7",          ROOT / "rtl/v7",          []),
    ]
    common_defs = ["-g2012", "-DCAP=8", "-DPOL=4", "-DHAT_ALLOC_MODE=3", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16", "-DFREE_PIPE=1", "-s", "tb_reg_vcd"]
    vvps = {}
    for vname, rdir, extra in vers:
        vfiles = [str(p) for p in sorted(rdir.glob("*.v")) if p.name not in ("defines.v", "combined.v")]
        out_vvp = ROOT / "build/sim" / f"{vname}.vvp"
        cmd = [IVERILOG] + common_defs + ["-I", str(rdir)] + extra + ["-o", str(out_vvp), str(ROOT / "tb/tb_reg_vcd.v")] + vfiles
        r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, env=ENV)
        (ROOT / "logs/reg" / f"compile_{vname}.log").write_text(r.stdout, encoding="utf-8")
        if r.returncode != 0:
            raise RuntimeError(f"iverilog failed for {vname}:\n{r.stdout}")
        vvps[vname] = str(out_vvp)
    print(f"[OK] Compiled all {len(vvps)} RTL simulators")

    # Build test matrix: every version runs CRC32, AES128, and HAT lifecycle; V3/V7/base_clean also dump VCDs for PowerPlay!
    jobs = []
    vcd_targets = {
        ("base_clean", "crc32"), ("v3", "crc32"), ("v7", "crc32"),
        ("base_clean", "aes128"), ("v3", "aes128"), ("v7", "aes128"),
        ("base_clean", "hat_base"), ("v3", "hat_sehtag"), ("v7", "hat_sehtag"),
        ("base_clean", "mc_base"), ("v3", "mc_sehtag"), ("v7", "mc_sehtag"),
    }
    for vname, _, _ in vers:
        is_base = vname in ("base_clean", "base_v3flag")
        wls = ["crc32", "aes128", "hat_base" if is_base else "hat_sehtag"]
        if vname in ("base_clean", "base_v3flag", "v2", "v3", "v6", "v7"):
            wls.append("mc_base" if is_base else "mc_sehtag")
        for wl in wls:
            vcd_p = str(ROOT / "vcd" / f"{vname}_{wl}.vcd") if (vname, wl) in vcd_targets else None
            jobs.append((vname, wl, vvps[vname], fws[wl], vcd_p))

    def _run_one(j):
        vname, wl, vvp, hexf, vcd_p = j
        cmd = [VVP, vvp, f"+ROM={hexf}", f"+VER={vname}", f"+WL={wl}", "+MAXCYC=200000", "+HALF_NS=10"]
        if vcd_p:
            cmd.append(f"+VCD={vcd_p}")
        t0 = time.time()
        r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=180, env=ENV)
        dt = time.time() - t0
        (ROOT / "logs/reg" / f"sim_{vname}_{wl}.log").write_text(r.stdout, encoding="utf-8")
        summ = [l for l in r.stdout.splitlines() if l.startswith(("REG_SUMMARY", "REG_TIMEOUT"))]
        return {"ver": vname, "wl": wl, "dt_s": round(dt, 2), "vcd": vcd_p or "", "summary": " | ".join(summ)}

    results = []
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(_run_one, jobs):
            results.append(res)
            print(f"[{res['ver']:11s} | {res['wl']:10s}] ({res['dt_s']:5.2f}s) -> {res['summary']}")

    (ROOT / "logs/reg/regression_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("[OK] Saved logs/reg/regression_results.json")


if __name__ == "__main__":
    setup_all_rtl()
    write_regression_fw_and_tb()
    run_regression()
