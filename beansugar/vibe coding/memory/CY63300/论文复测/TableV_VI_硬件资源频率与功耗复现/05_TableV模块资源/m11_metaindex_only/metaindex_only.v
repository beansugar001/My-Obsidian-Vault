// Standalone 32-register MetaIndex & Per-Register Shadow Metadata (matching v3/tinyriscv.v:1331-1464)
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
