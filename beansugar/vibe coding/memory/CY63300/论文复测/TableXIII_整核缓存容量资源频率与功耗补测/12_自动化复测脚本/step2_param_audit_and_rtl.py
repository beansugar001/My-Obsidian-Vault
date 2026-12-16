import difflib
import json
import os
import pathlib
import shutil
import subprocess as sp
import zipfile

os.environ["PATH"] = (
    r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;"
    r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin;"
    + os.environ.get("PATH", "")
)

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")
T56  = pathlib.Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")
T14_ZIP = pathlib.Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableXIV_等频访问顺序对照\完整证据.zip")
IV   = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe"
VVP  = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\vvp.exe"

BUG_TB = r"""`timescale 1ns/1ps
module tb_cap_bug_check;
    reg clk=0, rst=0, en=0, hat_found=0, ready_in=1;
    reg [31:0] qaddr=0, hbase=0;
    reg [15:0] hsize=16, hgen=1;
    reg [3:0] tag_in=4'h8;
    wire mc_hit, mc_stall, mc_refill_done, mc_freed, mc_life;
    wire [31:0] mc_base, mc_hit_cnt, mc_miss_cnt;
    wire [15:0] mc_size, mc_gen;
    always #5 clk = ~clk;
    metacache_t4 dut(
        .ready_in(ready_in), .tag_in(tag_in), .clk(clk), .rst(rst),
        .en_i(en), .is_ldmeta_i(1'b1), .query_addr_i(qaddr),
        .inv_en_i(1'b0), .inv_addr_i(32'd0),
        .realloc_inv_en_i(1'b0), .realloc_inv_addr_i(32'd0),
        .hat_found_i(hat_found), .hat_base_i(hbase), .hat_size_i(hsize),
        .hat_gen_i(hgen), .hat_freed_i(1'b0), .hat_life_i(1'b1),
        .mc_hit_o(mc_hit), .mc_stall_o(mc_stall), .mc_refill_done_o(mc_refill_done),
        .mc_base_o(mc_base), .mc_size_o(mc_size), .mc_gen_o(mc_gen),
        .mc_freed_o(mc_freed), .mc_life_o(mc_life),
        .mc_hit_cnt_o(mc_hit_cnt), .mc_miss_cnt_o(mc_miss_cnt)
    );
    integer k, hits_r1, hits_ws8, hits_ws4, timeout_cnt;
    task access_obj;
        input integer idx;
        begin
            qaddr = 32'h20000000 + (idx << 6);
            hbase = qaddr;
            hat_found = 1'b1;
            en = 1'b1;
            timeout_cnt = 0;
            @(posedge clk); #1;
            while (mc_stall === 1'b1 && timeout_cnt < 20) begin
                @(posedge clk); #1;
                timeout_cnt = timeout_cnt + 1;
            end
            en = 1'b0;
            @(posedge clk); #1;
        end
    endtask
    initial begin
        rst = 0; repeat(3) @(posedge clk); rst = 1; @(posedge clk); #1;
        // Phase A: Fill 4 objects and re-access 4 objects (all CAP>=4 must hit 4/4)
        for (k = 0; k < 4; k = k + 1) access_obj(k);
        hits_ws4 = mc_hit_cnt;
        for (k = 0; k < 4; k = k + 1) access_obj(k);
        hits_ws4 = mc_hit_cnt - hits_ws4;

        // Reset and Phase B: Fill 8 objects and re-access 8 objects (CAP=4 -> 0/8, CAP=8/16 -> 8/8)
        rst = 0; repeat(3) @(posedge clk); rst = 1; @(posedge clk); #1;
        for (k = 0; k < 8; k = k + 1) access_obj(k);
        hits_ws8 = mc_hit_cnt;
        for (k = 0; k < 8; k = k + 1) access_obj(k);
        hits_ws8 = mc_hit_cnt - hits_ws8;

        // Reset and Phase C: Fill 16 objects and re-access 16 objects (CAP=4/8 -> 0/16, CAP=16 -> 16/16)
        rst = 0; repeat(3) @(posedge clk); rst = 1; @(posedge clk); #1;
        for (k = 0; k < 16; k = k + 1) access_obj(k);
        hits_r1 = mc_hit_cnt;
        for (k = 0; k < 16; k = k + 1) access_obj(k);
        $display("CAP=%0d ws4_reaccess_hits=%0d/4 ws8_reaccess_hits=%0d/8 ws16_reaccess_hits=%0d/16 mc_hit_is_x=%0d",
            `CAP, hits_ws4, hits_ws8, mc_hit_cnt - hits_r1, (mc_hit === 1'bx ? 1 : 0));
        $finish;
    end
endmodule
"""

PARAM_MC = r"""`ifndef CAP
`define CAP 8
`endif
`ifndef POL
`define POL 4
`endif
`ifndef PIPE
`define PIPE 0
`endif
module metacache_t4 #(parameter N=`CAP,P=`POL,PIPE=`PIPE,W=1)(input wire ready_in,input wire [3:0] tag_in,
    input  wire        clk,
    input  wire        rst,
    input  wire        en_i,           /* 1 on LDMeta or checked load/store */
    input  wire        is_ldmeta_i,    /* 1 on LDMeta instruction */
    input  wire [31:0] query_addr_i,   /* effective address or pointer base */
    input  wire        inv_en_i,       /* 1 on hfree completion to mark cached line freed */
    input  wire [31:0] inv_addr_i,
    input  wire        realloc_inv_en_i,   /* 1 on halloc completion to invalidate stale freed line for reused addr */
    input  wire [31:0] realloc_inv_addr_i,

    /* Direct Eq. 4 / HAT lookup port from u_hat */
    input  wire        hat_found_i,
    input  wire [31:0] hat_base_i,
    input  wire [15:0] hat_size_i,
    input  wire [15:0] hat_gen_i,
    input  wire        hat_freed_i,
    input  wire        hat_life_i,

    output wire        mc_hit_o,
    output wire        mc_stall_o,
    output reg         mc_refill_done_o,
    output wire [31:0] mc_base_o,
    output wire [15:0] mc_size_o,
    output wire [15:0] mc_gen_o,
    output wire        mc_freed_o,
    output wire        mc_life_o,
    output reg  [31:0] mc_hit_cnt_o,
    output reg  [31:0] mc_miss_cnt_o
);
reg [N-1:0] valid;
reg [31:0] base[0:N-1];
reg [15:0] size[0:N-1],gen[0:N-1];
reg [3:0] tag[0:N-1],age[0:N-1];
reg [5:0] idle[0:N-1];
reg [N-1:0] life,freed;
reg [3:0] rr,victim;
reg [1:0] state;
reg [69:0] saved;
integer i,j;
// Parameterized N-way (N=4, 8, 16) P4 W=1 (and P3 ordinary LRU). Aligned non-overlapping objects of 1..64 bytes.
wire [N-1:0] match_n,win_n;
wire [69:0] lane[0:N-1];
reg [5:0] rank_n[0:N-1];
genvar k,m;
generate for(k=0;k<N;k=k+1) begin:ways
 assign match_n[k]=valid[k] && query_addr_i[31:6]==base[k][31:6] && {1'b0,query_addr_i[5:0]}<size[k][6:0];
 assign lane[k]={70{match_n[k]}} & {base[k],size[k],gen[k],life[k],freed[k]};
 // rank captured on miss, winner selected in existing refill state 1.
 always @(posedge clk) rank_n[k]<=!valid[k]?6'd32:(P==3)?(6'd8+{2'b0,age[k]}):(6'd8+{2'b0,age[k]}-{4'b0,tag[k][1:0]}-{5'b0,tag[k][2]});
 wire [N-1:0] dominates;
 for(m=0;m<N;m=m+1) begin:duel
  assign dominates[m]=(k==m)?1'b1:(k<m)?(rank_n[k]>=rank_n[m]):(rank_n[k]>rank_n[m]);
 end
 assign win_n[k]=&dominates;
end endgenerate
function [3:0] encode_n;
 input [N-1:0] x;
 integer ei;
 reg [3:0] res;
 begin
  res = 4'd0;
  for(ei=0; ei<N; ei=ei+1) begin
   if(x[ei]) res = res | ei[3:0];
  end
  encode_n = res;
 end
endfunction
wire [3:0] hitidx=encode_n(match_n),sel=encode_n(win_n);
wire hit=|match_n;
reg [69:0] selected;
always @* begin
 selected = 70'd0;
 for(i=0; i<N; i=i+1) selected = selected | lane[i];
end
assign mc_hit_o=hit;
assign mc_stall_o=en_i && (state!=0 || (!hit && (!ready_in || hat_found_i)));
assign {mc_base_o,mc_size_o,mc_gen_o,mc_life_o,mc_freed_o}=hit?selected:{hat_base_i,hat_size_i,hat_gen_i,hat_life_i,hat_freed_i};

wire touch=en_i && state==0 && hit && !mc_refill_done_o;
wire install=state==2;
wire [3:0] updated=install?victim:hitidx;
always @(posedge clk) begin
 if(!rst)begin
 valid<=0;rr<=0;state<=0;life<=0;freed<=0;mc_hit_cnt_o<=0;mc_miss_cnt_o<=0;mc_refill_done_o<=0;victim<=0;saved<=0;
 for(j=0;j<N;j=j+1)begin age[j]<=j[3:0];idle[j]<=0;base[j]<=0;size[j]<=0;gen[j]<=0;tag[j]<=0;end
 end else begin
 mc_refill_done_o<=0;
 for(j=0;j<N;j=j+1)begin
 if(inv_en_i && base[j]==inv_addr_i)begin life[j]<=0;freed[j]<=1;end
 if(realloc_inv_en_i && base[j]==realloc_inv_addr_i)valid[j]<=0;
 if(install||touch)begin
 if(j==updated)idle[j]<=0;else if(idle[j]<63)idle[j]<=idle[j]+1'b1;
 if(install||P>2)begin
 if(j==updated)age[j]<=0;else if(age[j]<age[updated])age[j]<=age[j]+1'b1;
 end end end
 case(state)
 0:if(touch)mc_hit_cnt_o<=mc_hit_cnt_o+1'b1;
 else if(en_i && !hit && hat_found_i)begin
 mc_miss_cnt_o<=mc_miss_cnt_o+1'b1;

 state<=1;end
 1:begin
 victim<=sel;
 saved<={hat_base_i,hat_size_i,hat_gen_i,tag_in,hat_life_i,hat_freed_i};
 state<=2;end
 2:begin
 {base[victim],size[victim],gen[victim],tag[victim],life[victim],freed[victim]}<=saved;
 valid[victim]<=1;rr<=(victim+4'd1)&(N-1);state<=0;mc_refill_done_o<=1;end
 endcase end end
endmodule
"""


def main():
    # 1. Copy RTL snapshots
    for src_name, dst_name in [
        ("base_clean", "base_clean"),
        ("v3", "v3_orig_snapshot"),
        ("v3", "v3"),
        ("v7", "v7"),
    ]:
        dst = ROOT / "02_rtl" / dst_name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(T56 / "rtl" / src_name, dst)

    # 2. Prove BEFORE-FIX bug
    bug_tb = ROOT / "02_rtl" / "tb_cap_bug_check.v"
    bug_tb.write_text(BUG_TB, encoding="utf-8")

    logs = ["=== BEFORE-FIX ORIGINAL metacache_t4.v (from t56_hw_eval/rtl/v3) ==="]
    audit = {"before_fix": {}, "after_fix": {}}
    for cap in [4, 8, 16]:
        vvp_out = ROOT / "02_rtl" / f"orig_cap{cap}.vvp"
        c = sp.run(
            [IV, "-g2012", f"-DCAP={cap}", "-DPOL=4", "-s", "tb_cap_bug_check", "-o", str(vvp_out),
             str(ROOT / "02_rtl" / "v3_orig_snapshot" / "metacache_t4.v"), str(bug_tb)],
            stdout=sp.PIPE, stderr=sp.STDOUT, text=True,
        )
        logs.append(f"--- orig CAP={cap} compile rc={c.returncode} ---\n{c.stdout.strip()}")
        sim_out = ""
        sim_rc = None
        if c.returncode == 0:
            r = sp.run([VVP, str(vvp_out)], stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=30)
            sim_rc = r.returncode
            sim_out = r.stdout.strip()
            logs.append(f"--- orig CAP={cap} sim rc={sim_rc} ---\n{sim_out}")
        audit["before_fix"][str(cap)] = {"compile_rc": c.returncode, "compile_out": c.stdout.strip(), "sim_rc": sim_rc, "sim_out": sim_out}

    # 3. Apply clean parameterization fix to 02_rtl/v3 and 02_rtl/v7
    for v in ["v3", "v7"]:
        (ROOT / "02_rtl" / v / "metacache_t4.v").write_text(PARAM_MC, encoding="utf-8")

    # Diffs
    orig_mc = (ROOT / "02_rtl" / "v3_orig_snapshot" / "metacache_t4.v").read_text(encoding="utf-8").splitlines(keepends=True)
    new_mc = PARAM_MC.splitlines(keepends=True)
    (ROOT / "02_rtl" / "metacache_param_fix.diff").write_text(
        "".join(difflib.unified_diff(orig_mc, new_mc, fromfile="v3_orig/metacache_t4.v", tofile="v3_param/metacache_t4.v")),
        encoding="utf-8",
    )
    v3_v7_diffs = []
    for fn in ["ex.v", "tinyriscv.v"]:
        a = (ROOT / "02_rtl" / "v3" / fn).read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True)
        b = (ROOT / "02_rtl" / "v7" / fn).read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True)
        v3_v7_diffs.append("".join(difflib.unified_diff(a, b, fromfile=f"v3/{fn}", tofile=f"v7/{fn}")))
    (ROOT / "02_rtl" / "v3_vs_v7.diff").write_text("\n".join(v3_v7_diffs), encoding="utf-8")

    # 4. Verify AFTER-FIX parameterized metacache_t4.v
    logs.append("\n=== AFTER-FIX PARAMETERIZED metacache_t4.v ===")
    for cap in [4, 8, 16]:
        vvp_out = ROOT / "02_rtl" / f"fixed_cap{cap}.vvp"
        c = sp.run(
            [IV, "-g2012", f"-DCAP={cap}", "-DPOL=4", "-s", "tb_cap_bug_check", "-o", str(vvp_out),
             str(ROOT / "02_rtl" / "v3" / "metacache_t4.v"), str(bug_tb)],
            stdout=sp.PIPE, stderr=sp.STDOUT, text=True,
        )
        logs.append(f"--- fixed CAP={cap} compile rc={c.returncode} ---\n{c.stdout.strip()}")
        sim_out = ""
        sim_rc = None
        if c.returncode == 0:
            r = sp.run([VVP, str(vvp_out)], stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=30)
            sim_rc = r.returncode
            sim_out = r.stdout.strip()
            logs.append(f"--- fixed CAP={cap} sim rc={sim_rc} ---\n{sim_out}")
        audit["after_fix"][str(cap)] = {"compile_rc": c.returncode, "compile_out": c.stdout.strip(), "sim_rc": sim_rc, "sim_out": sim_out}

    # 5. Extract archived TableXIV equal-frequency firmware & inputs + copy t56 bench firmware
    t14_dir = ROOT / "fw" / "t14_orders"
    t14_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(T14_ZIP) as z:
        for order in ["round", "cluster", "pairs", "shuffle"]:
            for ext in ["S", "elf", "bin", "hex", "dis"]:
                member = f"cpu/{order}.{ext}"
                if member in z.namelist():
                    (t14_dir / f"{order}.{ext}").write_bytes(z.read(member))
        if "cpu_tb.v" in z.namelist():
            (ROOT / "tb" / "tb_t14_orig_ref.v").write_bytes(z.read("cpu_tb.v"))

    for fn in ["bench.c", "crt0.S", "link.lds"]:
        shutil.copy2(T56 / "fw" / fn, ROOT / "fw" / fn)

    (ROOT / "02_rtl" / "cap_param_verification.log").write_text("\n".join(logs) + "\n", encoding="utf-8")
    (ROOT / "02_rtl" / "cap_param_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n".join(logs))


if __name__ == "__main__":
    main()
