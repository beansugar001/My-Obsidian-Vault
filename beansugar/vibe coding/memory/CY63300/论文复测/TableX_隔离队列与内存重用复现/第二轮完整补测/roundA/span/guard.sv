// R6. Synthetic one-word-per-block endpoint for known, aligned allocated handles only.
// Uses actual HAT query outputs, no allocator state changes. Table X, pp.8,12,13.
module guard(input clk,rst_n,req,wr,freed,input life,capture,oldref,input [31:0] allocated,input [15:0] issued,current,
 input [31:0] addr,wd,output reg done,commit,wen,output reg [3:0] fault,output reg [31:0] rd);
 reg [31:0] ram[0:127];
 integer j;
 reg [15:0] first[0:31],latest[0:31];
 reg [31:0] seen;
 integer b;
 always @(posedge clk) begin
  if(!rst_n)begin
   seen<=0;
   for(b=0;b<32;b=b+1)begin first[b]<=0;latest[b]<=0;end
  end else if(capture)begin
   latest[allocated[12:8]]<=issued;
   if(!seen[allocated[12:8]]) first[allocated[12:8]]<=issued;
   seen[allocated[12:8]]<=1;
  end
 end
 wire [15:0] snapshot=oldref?first[addr[12:8]]:latest[addr[12:8]];
 wire mismatch = snapshot != current;
 wire [3:0] reason = (freed || !life) ? 4'h9 : mismatch ? 4'hc : 0;
 wire allow = req && (reason==0);
 always @(posedge clk) begin
   if(!rst_n) begin
    for(j=0;j<128;j=j+1) ram[j]<=0;
    done<=0; commit<=0; wen<=0; fault<=0; rd<=0;
   end else begin
    done<=req; commit<=allow; wen<=allow && wr; fault<=req ? reason : 0;
    rd<=allow && !wr ? ram[{addr[12:8],addr[3:2]}] : 0;
    if(allow && wr) ram[{addr[12:8],addr[3:2]}]<=wd;
   end
 end
endmodule
