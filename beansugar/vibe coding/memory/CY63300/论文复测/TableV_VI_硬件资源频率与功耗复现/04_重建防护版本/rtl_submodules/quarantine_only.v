// Standalone 8-entry FIFO Quarantine Queue + 4-entry Recent-Free Table (matching Paper Section VI-F & V3 HAT)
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
