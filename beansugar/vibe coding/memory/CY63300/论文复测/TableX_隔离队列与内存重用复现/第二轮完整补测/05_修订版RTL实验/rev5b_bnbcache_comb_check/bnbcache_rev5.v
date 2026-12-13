`include "defines.v"

module bnbcache_rev5(
    input wire clk,
    input wire rst,


    input wire[4:0] index_addr_i,
    output reg[2:0] index_value_o,
    output reg index_valid_o,
    input wire index_we_i,
    input wire[2:0] index_value_i,
    input wire[4:0] index_addr_we_i,


    input wire[2:0] lookup_addr_i,
    output reg[`RegBus] lookup_base_o,
    output reg[`RegBus] lookup_bound_o,
    output reg[`RegBus] lookup_ptr_id_o,
    output reg lookup_valid_o,
    input wire lookup_we_i,
    input wire[2:0] lookup_addr_we_i,
    input wire[`RegBus] lookup_base_i,
    input wire[`RegBus] lookup_bound_i,
    input wire[`RegBus] lookup_ptr_id_i,
    input wire bnb_lookup_wt,


    input wire stack_push_i,
    input wire stack_pop_i,
    input wire[`RegBus] stack_ptr_id_i,
    output reg[`RegBus] stack_ptr_id_o,


    input wire[`RegBus] check_addr_i,
    input wire check_en_i,
    output reg check_valid_o,

    input wire[4:0] exec_index_addr_i,
    output reg[2:0] exec_index_value_o,
    output reg exec_index_valid_o,


    input wire alloc_req_i,
    input wire[`RegBus] alloc_ptr_id_i,
    output reg[2:0] alloc_addr_o,
    output reg alloc_valid_o,


    input wire ptr_freed_i,
    input wire[`GEN_WIDTH-1:0] ptr_gen_i,
    input wire ptr_query_en_i,


    output reg ptr_valid_o,
    output reg ptr_freed_o,
    output reg[`GEN_WIDTH-1:0] ptr_gen_o,


    output reg[7:0] lookup_freed_o,
    input wire[`GEN_WIDTH-1:0] lookup_gen_i,
    output reg gen_mismatch_o
);


    reg[2:0] bnb_index[31:0];
    reg[31:0] bnb_index_valid;


    reg[`RegBus] bnb_lookup_base[7:0];
    reg[`RegBus] bnb_lookup_bound[7:0];
    reg[`RegBus] bnb_lookup_ptr_id[7:0];
    reg[7:0] bnb_lookup_valid;


    reg[`RegBus] bnb_stack[15:0];
    reg[3:0] bnb_stack_ptr;


    reg[2:0] round_robin_counter;


    reg[1:0] entry_state[7:0];


    reg[7:0] bnb_lookup_freed;

    reg[`GEN_WIDTH-1:0] bnb_lookup_gen[7:0];


    integer i;
    always @ (posedge clk) begin
        if (rst == `RstEnable) begin
            round_robin_counter <= 3'h0;
            bnb_lookup_freed <= 8'h0;

            for (i = 0; i < 8; i = i + 1) begin
                entry_state[i] <= 2'b00;
                bnb_lookup_gen[i] <= 16'h0000;
            end
        end else begin

            if (lookup_we_i == `WriteEnable) begin
                if (bnb_lookup_wt == 1'b0) begin

                    entry_state[lookup_addr_we_i] <= 2'b01;

                    bnb_lookup_freed[lookup_addr_we_i] <= 1'b0;

                    /* REV5b: Store pointer's captured generation snapshot (Paper p.6 Eq.5/9), not blind slot++ */
                    bnb_lookup_gen[lookup_addr_we_i] <= lookup_gen_i;
                end else begin

                    entry_state[lookup_addr_we_i] <= 2'b11;


                    if (lookup_addr_we_i == round_robin_counter) begin
                        round_robin_counter <= round_robin_counter + 1'b1;
                    end
                end
            end


            if (ptr_query_en_i && ptr_freed_i && exec_index_valid_o) begin
                if (bnb_lookup_valid[exec_index_value_o] == `True) begin
                    bnb_lookup_freed[exec_index_value_o] <= 1'b1;
                end
            end
        end
    end


    always @ (*) begin
        alloc_addr_o = 3'h0;
        alloc_valid_o = `False;

        if (alloc_req_i == `True) begin

            if (bnb_lookup_valid[0] && bnb_lookup_ptr_id[0] == alloc_ptr_id_i && entry_state[0] == 2'b01) begin
                alloc_addr_o = 3'h0;
                alloc_valid_o = `True;
            end else if (bnb_lookup_valid[1] && bnb_lookup_ptr_id[1] == alloc_ptr_id_i && entry_state[1] == 2'b01) begin
                alloc_addr_o = 3'h1;
                alloc_valid_o = `True;
            end else if (bnb_lookup_valid[2] && bnb_lookup_ptr_id[2] == alloc_ptr_id_i && entry_state[2] == 2'b01) begin
                alloc_addr_o = 3'h2;
                alloc_valid_o = `True;
            end else if (bnb_lookup_valid[3] && bnb_lookup_ptr_id[3] == alloc_ptr_id_i && entry_state[3] == 2'b01) begin
                alloc_addr_o = 3'h3;
                alloc_valid_o = `True;
            end else if (bnb_lookup_valid[4] && bnb_lookup_ptr_id[4] == alloc_ptr_id_i && entry_state[4] == 2'b01) begin
                alloc_addr_o = 3'h4;
                alloc_valid_o = `True;
            end else if (bnb_lookup_valid[5] && bnb_lookup_ptr_id[5] == alloc_ptr_id_i && entry_state[5] == 2'b01) begin
                alloc_addr_o = 3'h5;
                alloc_valid_o = `True;
            end else if (bnb_lookup_valid[6] && bnb_lookup_ptr_id[6] == alloc_ptr_id_i && entry_state[6] == 2'b01) begin
                alloc_addr_o = 3'h6;
                alloc_valid_o = `True;
            end else if (bnb_lookup_valid[7] && bnb_lookup_ptr_id[7] == alloc_ptr_id_i && entry_state[7] == 2'b01) begin
                alloc_addr_o = 3'h7;
                alloc_valid_o = `True;
            end

            else if (!bnb_lookup_valid[0] || entry_state[0] == 2'b00) begin
                alloc_addr_o = 3'h0;
                alloc_valid_o = `True;
            end else if (!bnb_lookup_valid[1] || entry_state[1] == 2'b00) begin
                alloc_addr_o = 3'h1;
                alloc_valid_o = `True;
            end else if (!bnb_lookup_valid[2] || entry_state[2] == 2'b00) begin
                alloc_addr_o = 3'h2;
                alloc_valid_o = `True;
            end else if (!bnb_lookup_valid[3] || entry_state[3] == 2'b00) begin
                alloc_addr_o = 3'h3;
                alloc_valid_o = `True;
            end else if (!bnb_lookup_valid[4] || entry_state[4] == 2'b00) begin
                alloc_addr_o = 3'h4;
                alloc_valid_o = `True;
            end else if (!bnb_lookup_valid[5] || entry_state[5] == 2'b00) begin
                alloc_addr_o = 3'h5;
                alloc_valid_o = `True;
            end else if (!bnb_lookup_valid[6] || entry_state[6] == 2'b00) begin
                alloc_addr_o = 3'h6;
                alloc_valid_o = `True;
            end else if (!bnb_lookup_valid[7] || entry_state[7] == 2'b00) begin
                alloc_addr_o = 3'h7;
                alloc_valid_o = `True;
            end

            else begin

                if (entry_state[round_robin_counter] == 2'b11) begin
                    alloc_addr_o = round_robin_counter;
                    alloc_valid_o = `True;
                end else if (entry_state[(round_robin_counter + 1) % 8] == 2'b11) begin
                    alloc_addr_o = (round_robin_counter + 1) % 8;
                    alloc_valid_o = `True;
                end else if (entry_state[(round_robin_counter + 2) % 8] == 2'b11) begin
                    alloc_addr_o = (round_robin_counter + 2) % 8;
                    alloc_valid_o = `True;
                end else if (entry_state[(round_robin_counter + 3) % 8] == 2'b11) begin
                    alloc_addr_o = (round_robin_counter + 3) % 8;
                    alloc_valid_o = `True;
                end else if (entry_state[(round_robin_counter + 4) % 8] == 2'b11) begin
                    alloc_addr_o = (round_robin_counter + 4) % 8;
                    alloc_valid_o = `True;
                end else if (entry_state[(round_robin_counter + 5) % 8] == 2'b11) begin
                    alloc_addr_o = (round_robin_counter + 5) % 8;
                    alloc_valid_o = `True;
                end else if (entry_state[(round_robin_counter + 6) % 8] == 2'b11) begin
                    alloc_addr_o = (round_robin_counter + 6) % 8;
                    alloc_valid_o = `True;
                end else if (entry_state[(round_robin_counter + 7) % 8] == 2'b11) begin
                    alloc_addr_o = (round_robin_counter + 7) % 8;
                    alloc_valid_o = `True;
                end else begin


                    alloc_addr_o = round_robin_counter;
                    alloc_valid_o = `True;

                end
            end
        end
    end


    always @ (*) begin
        if (index_addr_i == `ZeroReg) begin
            index_value_o = 3'b0;
            index_valid_o = `False;
        end else begin
            index_value_o = bnb_index[index_addr_i];
            index_valid_o = bnb_index_valid[index_addr_i];
        end
    end

always @ (*) begin
    if (exec_index_addr_i == `ZeroReg) begin
        exec_index_value_o = 3'b0;
        exec_index_valid_o = `False;
    end else begin
        exec_index_value_o = bnb_index[exec_index_addr_i];
        exec_index_valid_o = bnb_index_valid[exec_index_addr_i];
    end
end


    always @ (posedge clk) begin
        if (rst == `RstEnable) begin

            for (i = 0; i < 32; i = i + 1) begin
                bnb_index[i] <= 3'h0;
            end
            bnb_index_valid <= 32'h0;
        end else if (index_we_i == `WriteEnable) begin
            bnb_index[index_addr_we_i] <= index_value_i;
            bnb_index_valid[index_addr_we_i] <= `True;
        end
    end


    always @ (*) begin
        if (bnb_lookup_valid[lookup_addr_i] == `False) begin
            lookup_base_o = `ZeroWord;
            lookup_bound_o = `ZeroWord;
            lookup_ptr_id_o = `ZeroWord;
            lookup_valid_o = `False;
        end else begin
            lookup_base_o = bnb_lookup_base[lookup_addr_i];
            lookup_bound_o = bnb_lookup_bound[lookup_addr_i];
            lookup_ptr_id_o = bnb_lookup_ptr_id[lookup_addr_i];
            lookup_valid_o = bnb_lookup_valid[lookup_addr_i];
        end
    end


    always @ (posedge clk) begin
        if (rst == `RstEnable) begin


            for (i = 0; i < 8; i = i + 1) begin
                bnb_lookup_base[i] <= `ZeroWord;
                bnb_lookup_bound[i] <= `ZeroWord;
                bnb_lookup_ptr_id[i] <= `ZeroWord;
            end
            bnb_lookup_valid <= 8'h0;
        end else if (lookup_we_i == `WriteEnable) begin
            if(!bnb_lookup_wt) begin
                bnb_lookup_base[lookup_addr_we_i] <= lookup_base_i;
            end else begin
                bnb_lookup_bound[lookup_addr_we_i] <= lookup_bound_i;

            end
            bnb_lookup_ptr_id[lookup_addr_we_i] <= lookup_ptr_id_i;
            bnb_lookup_valid[lookup_addr_we_i] <= `True;
        end
    end


    always @ (posedge clk) begin
        if (rst == `RstEnable) begin
            bnb_stack_ptr <= 4'h0;

            for (i = 0; i < 16; i = i + 1) begin
                bnb_stack[i] <= `ZeroWord;
            end
        end else if (stack_push_i == `True) begin
            if (bnb_stack_ptr < 4'hF) begin
                bnb_stack[bnb_stack_ptr] <= stack_ptr_id_i;
                bnb_stack_ptr <= bnb_stack_ptr + 1'b1;
            end
        end else if (stack_pop_i == `True && bnb_stack_ptr > 4'h0) begin
            bnb_stack_ptr <= bnb_stack_ptr - 1'b1;
        end
    end


    always @ (*) begin
        if (bnb_stack_ptr == 4'h0) begin
            stack_ptr_id_o = `ZeroWord;
        end else begin
            stack_ptr_id_o = bnb_stack[bnb_stack_ptr - 1'b1];
        end
    end

/* REV5b: Same-cycle combinational bounds/UAF/generation check to suppress invalid write commits in Cycle 0 */
always @ (*) begin
    check_valid_o = `True;
    gen_mismatch_o = `False;
    if (rst != `RstEnable && check_en_i == `True) begin
        if (index_valid_o == `True) begin
            if (bnb_lookup_valid[index_value_o] == `True) begin
                if (bnb_lookup_freed[index_value_o] == 1'b1 || ptr_freed_i == 1'b1) begin
                    check_valid_o = `False;
                end else if (ptr_gen_i != 16'h0 &&
                             bnb_lookup_gen[index_value_o] != 16'h0 &&
                             ptr_gen_i != bnb_lookup_gen[index_value_o]) begin
                    check_valid_o = `False;
                    gen_mismatch_o = `True;
                end else if (check_addr_i < bnb_lookup_base[index_value_o] ||
                             check_addr_i > bnb_lookup_bound[index_value_o]) begin
                    check_valid_o = `False;
                end
            end else begin
                check_valid_o = `False;
            end
        end
    end
end


    always @ (*) begin

        ptr_valid_o = `False;
        ptr_freed_o = `False;
        ptr_gen_o = 16'h0000;
        lookup_freed_o = bnb_lookup_freed;


        if (exec_index_valid_o == `True) begin
            if (bnb_lookup_valid[exec_index_value_o] == `True) begin
                ptr_valid_o = ~bnb_lookup_freed[exec_index_value_o];
                ptr_freed_o = bnb_lookup_freed[exec_index_value_o];
                ptr_gen_o = bnb_lookup_gen[exec_index_value_o];
            end
        end
    end
endmodule
