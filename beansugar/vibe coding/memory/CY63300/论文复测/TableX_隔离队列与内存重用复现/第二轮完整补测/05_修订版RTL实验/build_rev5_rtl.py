#!/usr/bin/env python3
"""Generate Round 2 Rev5 RTL variants in independent workspace + unified diffs against Rev3 & V0.
Strictly separated from V0 (untouched Repo_Fanglongrui) and Historical Rev1-Rev4.
  - rev5a_hat_eq9_gen_check/mcu_memory_security_rev5.v:
      Adds Paper Eq. 9 explicit ptr_gen_i / gen_check_en_i checking to OP_VALIDATE_PTR & ptr_query
      so HAT itself raises ERR_GEN_MISMATCH (4'b1100, already defined in defines.v:247) and
      combinational ptr_gen_mismatch_o without changing any halloc/hfree cycle count!
  - rev5b_bnbcache_comb_check/bnbcache_rev5.v:
      Fixes untouched bnbcache.v:326 1-cycle registered check_valid_o delay by providing
      combinational same-cycle check_valid_o + gen_mismatch_o to suppress invalid writes in Cycle 0!
"""
import difflib
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_x_round2")
R1_OBS = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现")
REPO_RTL = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core")
OUT = ROOT / "05_修订版RTL实验"


def write_diff(old_t, new_t, old_n, new_n, path: Path):
    diff = "".join(difflib.unified_diff(
        old_t.splitlines(keepends=True), new_t.splitlines(keepends=True),
        fromfile=old_n, tofile=new_n,
    ))
    path.write_text(diff, encoding="utf-8")


def main():
    rev3_src = (R1_OBS / "revised_rtl" / "rev3_clear_df_cache_on_realloc" / "mcu_memory_security.v").read_text(encoding="utf-8")
    bnb_orig = (REPO_RTL / "bnbcache.v").read_text(encoding="utf-8")

    # 1. Build Rev5a (mcu_memory_security_rev5.v) from Historical Rev3
    rev5a = rev3_src.replace(
        "module mcu_memory_security (",
        "module mcu_memory_security_rev5 (",
        1,
    ).replace(
        "    input wire ptr_query_en_i\n);",
        "    input wire ptr_query_en_i,\n"
        "    /* REV5 (Paper Eq. 9): Explicit versioned generation check inputs & outputs */\n"
        "    input wire [`GEN_WIDTH-1:0] ptr_gen_i,\n"
        "    input wire gen_check_en_i,\n"
        "    output reg ptr_gen_mismatch_o\n"
        ");",
        1,
    ).replace(
        "    always @ (*) begin\n"
        "        ptr_freed_o = 1'b0;\n"
        "        ptr_gen_o = 16'h0000;\n\n"
        "        if (ptr_query_en_i) begin\n\n"
        "            for (i = 0; i < `HAT_ENTRIES; i = i + 1) begin\n"
        "                if (hat_table[i][57:26] <= ptr_query_addr_i &&\n"
        "                    ptr_query_addr_i < (hat_table[i][57:26] + {16'h0, hat_table[i][25:10]})) begin\n\n"
        "                    if (hat_table[i][9:8] == `MEM_FREED ||\n"
        "                        hat_table[i][9:8] == `MEM_QUARANTINE) begin\n"
        "                        ptr_freed_o = 1'b1;\n"
        "                    end\n\n"
        "                    if (ptr_magic_table[i] == `PTR_FREED_MAGIC) begin\n"
        "                        ptr_freed_o = 1'b1;\n"
        "                    end\n"
        "                    ptr_gen_o = ptr_alloc_count[i];\n"
        "                end\n"
        "            end\n"
        "        end\n"
        "    end",
        "    always @ (*) begin\n"
        "        ptr_freed_o = 1'b0;\n"
        "        ptr_gen_o = 16'h0000;\n"
        "        ptr_gen_mismatch_o = 1'b0;\n\n"
        "        if (ptr_query_en_i) begin\n"
        "            for (i = 0; i < `HAT_ENTRIES; i = i + 1) begin\n"
        "                if (hat_table[i][25:10] != 16'h0 &&\n"
        "                    hat_table[i][57:26] <= ptr_query_addr_i &&\n"
        "                    ptr_query_addr_i < (hat_table[i][57:26] + {16'h0, hat_table[i][25:10]})) begin\n"
        "                    if (hat_table[i][9:8] == `MEM_FREED ||\n"
        "                        hat_table[i][9:8] == `MEM_QUARANTINE ||\n"
        "                        ptr_magic_table[i] == `PTR_FREED_MAGIC) begin\n"
        "                        ptr_freed_o = 1'b1;\n"
        "                    end else if (gen_check_en_i && hat_table[i][9:8] == `MEM_ALLOC &&\n"
        "                                 (ptr_gen_i != ptr_alloc_count[i] || !(ptr_alloc_count[i] > ptr_free_count[i]))) begin\n"
        "                        ptr_gen_mismatch_o = 1'b1;\n"
        "                    end\n"
        "                    ptr_gen_o = ptr_alloc_count[i];\n"
        "                end\n"
        "            end\n"
        "        end\n"
        "    end",
        1,
    ).replace(
        "                        else if (hat_table[search_index][9:8] == `MEM_ALLOC &&\n"
        "                                 ptr_magic_table[search_index] == `PTR_MAGIC) begin\n"
        "                            valid_o <= 1'b1;\n"
        "                        end",
        "                        else if (hat_table[search_index][9:8] == `MEM_ALLOC &&\n"
        "                                 ptr_magic_table[search_index] == `PTR_MAGIC) begin\n"
        "                            /* REV5 (Paper Eq. 9): check C_alloc > C_free and gen_snapshot == gen_HAT */\n"
        "                            if (gen_check_en_i && (ptr_gen_i != ptr_alloc_count[search_index] ||\n"
        "                                !(ptr_alloc_count[search_index] > ptr_free_count[search_index]))) begin\n"
        "                                error_o <= 1'b1;\n"
        "                                error_type_o <= `ERR_GEN_MISMATCH;\n"
        "                            end else begin\n"
        "                                valid_o <= 1'b1;\n"
        "                            end\n"
        "                        end",
        1,
    )
    assert "ERR_GEN_MISMATCH" in rev5a and "ptr_gen_mismatch_o" in rev5a, "Rev5a substitution failed!"

    d5a = OUT / "rev5a_hat_eq9_gen_check"
    d5a.mkdir(parents=True, exist_ok=True)
    (d5a / "mcu_memory_security_rev5.v").write_text(rev5a, encoding="utf-8")
    write_diff(rev3_src, rev5a, "rev3/mcu_memory_security.v", "rev5a/mcu_memory_security_rev5.v", OUT / "rev3_to_rev5a.diff")

    # 2. Build Rev5b (bnbcache_rev5.v):
    #    (a) Load pointer's captured generation snapshot lookup_gen_i instead of blind slot++ (fixes bnbcache.v:109 bug on 9th object A8!)
    #    (b) Combinational same-cycle check_valid_o + gen_mismatch_o (fixes bnbcache.v:326 1-cycle stale write leak!)
    rev5b = bnb_orig.replace(
        "module bnbcache(",
        "module bnbcache_rev5(",
        1,
    ).replace(
        "    output reg[7:0] lookup_freed_o\n\n);",
        "    output reg[7:0] lookup_freed_o,\n"
        "    input wire[`GEN_WIDTH-1:0] lookup_gen_i,\n"
        "    output reg gen_mismatch_o\n"
        ");",
        1,
    ).replace(
        "                    bnb_lookup_gen[lookup_addr_we_i] <= bnb_lookup_gen[lookup_addr_we_i] + 1'b1;",
        "                    /* REV5b: Store pointer's captured generation snapshot (Paper p.6 Eq.5/9), not blind slot++ */\n"
        "                    bnb_lookup_gen[lookup_addr_we_i] <= lookup_gen_i;",
        1,
    ).replace(
        "always @ (posedge clk) begin\n"
        "    if (rst == `RstEnable) begin\n"
        "        check_valid_o <= `True;\n"
        "    end else begin\n"
        "        check_valid_o <= `True;\n\n"
        "        if (check_en_i == `True) begin\n"
        "            if (index_valid_o == `True) begin\n"
        "                if (bnb_lookup_valid[index_value_o] == `True) begin\n\n"
        "                    if (bnb_lookup_freed[index_value_o] == 1'b1) begin\n"
        "                        check_valid_o <= `False;\n"
        "                    end\n\n"
        "                    else if (ptr_gen_i != 16'h0 &&\n"
        "                             bnb_lookup_gen[index_value_o] != 16'h0 &&\n"
        "                             ptr_gen_i != bnb_lookup_gen[index_value_o]) begin\n"
        "                        check_valid_o <= `False;\n"
        "                    end\n\n"
        "                    else if (check_addr_i < bnb_lookup_base[index_value_o] ||\n"
        "                        check_addr_i > bnb_lookup_bound[index_value_o]) begin\n"
        "                        check_valid_o <= `False;\n"
        "                    end\n"
        "                end else begin\n"
        "                    check_valid_o <= `False;\n"
        "                end\n"
        "            end\n"
        "        end\n"
        "    end\n"
        "end",
        "/* REV5b: Same-cycle combinational bounds/UAF/generation check to suppress invalid write commits in Cycle 0 */\n"
        "always @ (*) begin\n"
        "    check_valid_o = `True;\n"
        "    gen_mismatch_o = `False;\n"
        "    if (rst != `RstEnable && check_en_i == `True) begin\n"
        "        if (index_valid_o == `True) begin\n"
        "            if (bnb_lookup_valid[index_value_o] == `True) begin\n"
        "                if (bnb_lookup_freed[index_value_o] == 1'b1 || ptr_freed_i == 1'b1) begin\n"
        "                    check_valid_o = `False;\n"
        "                end else if (ptr_gen_i != 16'h0 &&\n"
        "                             bnb_lookup_gen[index_value_o] != 16'h0 &&\n"
        "                             ptr_gen_i != bnb_lookup_gen[index_value_o]) begin\n"
        "                    check_valid_o = `False;\n"
        "                    gen_mismatch_o = `True;\n"
        "                end else if (check_addr_i < bnb_lookup_base[index_value_o] ||\n"
        "                             check_addr_i > bnb_lookup_bound[index_value_o]) begin\n"
        "                    check_valid_o = `False;\n"
        "                end\n"
        "            end else begin\n"
        "                check_valid_o = `False;\n"
        "            end\n"
        "        end\n"
        "    end\n"
        "end",
        1,
    )
    assert "gen_mismatch_o = `True;" in rev5b, "Rev5b substitution failed!"

    d5b = OUT / "rev5b_bnbcache_comb_check"
    d5b.mkdir(parents=True, exist_ok=True)
    (d5b / "bnbcache_rev5.v").write_text(rev5b, encoding="utf-8")
    write_diff(bnb_orig, rev5b, "v0_orig/bnbcache.v", "rev5b/bnbcache_rev5.v", OUT / "v0_to_rev5b_bnbcache.diff")

    print("Generated Rev5a (Eq.9 HAT) and Rev5b (same-cycle bnbcache) + unified diffs successfully.")


if __name__ == "__main__":
    main()
