from pathlib import Path
p=Path("tb_table_xii_alloc_fullcpu.v")
s=p.read_text(encoding="utf-8-sig")
def add(old,new):
    global s
    assert old in s, old
    s=s.replace(old,new,1)
add("    wire [31:0] x31_val", """    integer t_wb, freeze_edges, mc_stall_edges, rib_hold_edges, overlap_edges, trace_flag;
    reg [31:0] wb_data;
    reg edge_alloc, edge_freeze, edge_mc, edge_rib, edge_write;
    always @(posedge clk) begin
        edge_alloc = dut.alloc_ex;
        edge_freeze = dut.freeze;
        edge_mc = dut.mc_stall;
        edge_rib = rib_hold;
        edge_write = dut.alloc_ex && dut.final_reg_we && dut.final_reg_waddr == 5'd8;
        if (edge_write) wb_data = dut.final_reg_wdata;
    end

    wire [31:0] x31_val""")
add("        vcd_active = 0;", """        trace_flag = $test$plusargs("TRACE");
        vcd_active = 0;""")
add("t1_hat_lat,ret_addr\\n", "t1_hat_lat,ret_addr,wb_edge,freeze_edges,mc_stall_edges,rib_hold_edges,freeze_rib_overlap,wb_addr\\n")
add("                /* Wait for HALLOC execution & commit (x31==3) */", """                t_wb = -1; freeze_edges = 0; mc_stall_edges = 0; rib_hold_edges = 0; overlap_edges = 0;
                /* Wait for HALLOC execution & commit (x31==3) */""")
add("                    if (seen_done && x28_val !== prev_x28) begin", """                    if (edge_alloc && t_wb < 0) begin
                        if ((^{edge_freeze,edge_mc,edge_rib,edge_write}) === 1'bx) xz_cnt = xz_cnt + 1;
                        if (edge_freeze) freeze_edges = freeze_edges + 1;
                        if (edge_mc) mc_stall_edges = mc_stall_edges + 1;
                        if (edge_rib) rib_hold_edges = rib_hold_edges + 1;
                        if (edge_freeze && edge_rib) overlap_edges = overlap_edges + 1;
                        if (edge_write) t_wb = cyc;
                    end
                    if (trace_flag && seen_ex && t_commit < 0)
                        $display("EDGE idx=%0d cyc=%0d pre_alloc=%0b pre_freeze=%0b pre_mc=%0b pre_rib=%0b pre_wb=%0b post_alloc=%0b post_req=%0b post_hat_valid=%0b post_finish=%0b x28=%0d",
                        idx,cyc,edge_alloc,edge_freeze,edge_mc,edge_rib,edge_write,dut.alloc_ex,dut.hat_enable,dut.hat_valid,dut.finish_op,x28_val);
                    if (seen_done && x28_val !== prev_x28) begin""")
add("                    if (x8_val !== ret_addr_latched) op_ok = 0;", """                    if (x8_val !== ret_addr_latched) op_ok = 0;
                    if (t_wb < 0 || wb_data !== ret_addr_latched) op_ok = 0;""")
add("0x%08x\\n\",\n                    idx,", "0x%08x,%0d,%0d,%0d,%0d,%0d,0x%08x\\n\",\n                    idx,")
add("                    ret_addr_latched);", "                    ret_addr_latched,t_wb,freeze_edges,mc_stall_edges,rib_hold_edges,overlap_edges,wb_data);")
Path("tb_measure.v").write_text(s,encoding="utf-8")

