module combined #(parameter H=256)(
 input clk,rst,op,access,input [2:0] action,input [31:0] addr,input [15:0] bytes,input [3:0] tag,input [9:0] oid,
 output [31:0] allocated,output done,err,hit,stall,output [31:0] result,output [15:0] extent,version,output alive,freed,
 output [31:0] hits,misses,output refill);
wire found,l,f;wire [3:0] qt;wire [31:0] b;wire [15:0] s,g;
hat_core_param #(.HAT_ENTRIES(H),.POOL_BLOCK_SIZE(64),.POOL_SHIFT(6),.ALLOC_MODE(3),.MATCH_MODE(2),.ENABLE_COMB_QUERY(0)) hat(
.clk(clk),.rst_n(rst),.enable_i(op),.operation_i(action),.addr_i(addr),.size_i(bytes),.tag_i(tag),.stack_ptr_i(32'd0),.oid_valid_i(1'b1),.oid_i(oid),
.alloc_addr_o(allocated),.valid_o(done),.error_o(err),.ptr_query_addr_i(addr),.ptr_query_en_i(access && !hit),.ptr_query_oid_en_i(1'b1),.ptr_query_oid_i(oid),
.hat_q_found_o(found),.qtag(qt),.hat_q_base_o(b),.hat_q_size_o(s),.ptr_gen_o(g),.life(l),.ptr_freed_o(f));
metacache_t4 cache(.clk(clk),.rst(rst),.tag_in(qt),.en_i(access),.is_ldmeta_i(1'b1),.query_addr_i(addr),
.inv_en_i(done && action==2),.inv_addr_i(addr),.realloc_inv_en_i(done && action==1),.realloc_inv_addr_i(allocated),
.hat_found_i(found),.hat_base_i(b),.hat_size_i(s),.hat_gen_i(g),.hat_freed_i(f),.hat_life_i(l),
.mc_hit_o(hit),.mc_stall_o(stall),.mc_refill_done_o(refill),.mc_base_o(result),.mc_size_o(extent),.mc_gen_o(version),.mc_freed_o(freed),.mc_life_o(alive),.mc_hit_cnt_o(hits),.mc_miss_cnt_o(misses));
endmodule
