`include "defines.v"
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
