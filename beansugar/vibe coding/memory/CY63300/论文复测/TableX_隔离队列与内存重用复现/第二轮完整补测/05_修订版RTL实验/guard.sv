// R5. Synthetic one-word-per-block endpoint for known, aligned allocated handles only.
// Uses actual HAT query outputs, no allocator state changes. Table X, pp.8,12,13.
module guard(input clk,rst_n,req,wr,freed,input [15:0] snapshot,current,
 input [31:0] addr,wd,output reg done,commit,wen,output reg [3:0] fault,output reg [31:0] rd);
 reg [31:0] ram[0:31];
 integer j;
 wire mismatch = snapshot != current;
 wire [3:0] reason = freed ? 4'h9 : mismatch ? 4'hc : 0;
 wire allow = req && (reason==0);
 always @(posedge clk) begin
   if(!rst_n) begin
    for(j=0;j<32;j=j+1) ram[j]<=0;
    done<=0; commit<=0; wen<=0; fault<=0; rd<=0;
   end else begin
    done<=req; commit<=allow; wen<=allow && wr; fault<=req ? reason : 0;
    rd<=allow && !wr ? ram[addr[12:8]] : 0;
    if(allow && wr) ram[addr[12:8]]<=wd;
   end
 end
endmodule
