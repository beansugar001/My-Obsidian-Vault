
    function [3:0] calc_chk;
        input [31:0] a;
        input [15:0] sz;
        input [3:0]  tg;
        input [15:0] cnt;
        begin
            calc_chk = (a[3:0] ^ a[11:8]) ^ (sz[3:0] ^ sz[11:8]) ^ tg ^ cnt[3:0];
        end
    endfunction

    task apply_layout;
        input [511:0] mask;
        begin
            first_free = -1;
            n_live_actual = 0;
            for (k = 0; k < CAP; k = k + 1) begin
                addr_tmp = 32'h20000000 + (k << 4);
                if (mask[k]) begin
                    chk_tmp = calc_chk(addr_tmp, 16'd16, 4'd5, 16'd1);
                    dut.u_hat.u_hat_par.hat_table[k]        = {addr_tmp, 16'd16, `MEM_ALLOC, 4'd5, chk_tmp};
                    dut.u_hat.u_hat_par.avail_bitmap[k]     = 1'b0;
                    dut.u_hat.u_hat_par.memory_pool_bitmap[k] = 1'b1;
                    dut.u_hat.u_hat_par.ptr_magic_table[k]  = `PTR_MAGIC;
                    dut.u_hat.u_hat_par.ptr_alloc_count[k]  = 16'd1;
                    dut.u_hat.u_hat_par.ptr_free_count[k]   = 16'd0;
                    saved_hat_snapshot[k]                   = {addr_tmp, 16'd16, `MEM_ALLOC, 4'd5, chk_tmp};
                    n_live_actual = n_live_actual + 1;
                end else begin
                    if (first_free < 0) first_free = k;
                    dut.u_hat.u_hat_par.hat_table[k]        = 58'd0;
                    dut.u_hat.u_hat_par.avail_bitmap[k]     = 1'b1;
                    dut.u_hat.u_hat_par.memory_pool_bitmap[k] = 1'b0;
                    dut.u_hat.u_hat_par.ptr_magic_table[k]  = 8'd0;
                    dut.u_hat.u_hat_par.ptr_alloc_count[k]  = 16'd0;
                    dut.u_hat.u_hat_par.ptr_free_count[k]   = 16'd0;
                    saved_hat_snapshot[k]                   = 58'd0;
                end
            end
            dut.u_hat.u_hat_par.live_count       = n_live_actual;
            dut.u_hat.u_hat_par.quarantine_count = 4'd0;
            dut.u_hat.u_hat_par.quarantine_head  = 3'd0;
            dut.u_hat.u_hat_par.quarantine_tail  = 3'd0;
            dut.u_hat.u_hat_par.search_index     = 0;
            dut.u_hat.u_hat_par.group_cursor     = 10'd0;
            dut.u_hat.u_hat_par.last_freed_addrs[0] = 32'h0;
            dut.u_hat.u_hat_par.last_freed_addrs[1] = 32'h0;
            dut.u_hat.u_hat_par.last_freed_addrs[2] = 32'h0;
            dut.u_hat.u_hat_par.last_freed_addrs[3] = 32'h0;
        end
    endtask
