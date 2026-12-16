module tb;
parameter H=256;
reg clk=0,rst=0,op=0,acc=0;
reg [9:0] id=0;
reg [3:0] label_in=0;
wire [31:0] addr=32'h20000000+id*64;wire [31:0] alloc,res,hits,misses;
wire done,err,hit,stall,alive,freed,refill;
wire [15:0] extent,version;
combined #(.H(H)) u(clk,rst,op,acc,3'd1,addr,16'd16,label_in,id,alloc,done,err,hit,stall,res,extent,version,alive,freed,hits,misses,refill);
always #5 clk=!clk;
integer i,j,t=0,count,num,k,first,idx,prev,fd,rc,tot,ev,tagmode;
reg [1023:0] path;
always @(posedge clk) t<=t+1;
initial begin
 if(!$value$plusargs("file=%s",path)) $fatal;
 fd=$fopen(path,"r");if(!fd)$fatal;
 if($test$plusargs("wave"))begin $dumpfile("cache.vcd");$dumpvars(1,tb);$dumpvars(1,u.cache);end
 if(!$value$plusargs("tags=%d",tagmode))tagmode=0;
 rc=$fscanf(fd,"%d %d",num,count);
 repeat(3)@(negedge clk);rst=1;repeat(H+5)@(negedge clk);
 for(i=0;i<num;i=i+1)begin
 id=i;label_in=tagmode==1?8:(i<2?(tagmode==2?15:11):8);
 op=1;@(negedge clk);op=0;k=0;
 while(done!==1)begin @(negedge clk);k=k+1;if(k>1000)$fatal(1,"alloc timeout");end
 if(err!==0||alloc!==addr)$fatal(1,"alloc %d %h",i,alloc);
 @(negedge clk);
 end
 for(j=0;j<count;j=j+1)begin
 rc=$fscanf(fd,"%d",idx);if(rc!=1||idx>=num)$fatal;
 id=idx;acc=1;#1;first=hit;prev=t;ev=-1;
 if((^{hit,stall})===1'bx)$fatal;
 if(!hit)begin
 if(u.found!==1||u.b!==addr||u.qt!==(tagmode==1?4'd8:(idx<2?(tagmode==2?4'd15:4'd11):4'd8)))$fatal(1,"tag or HAT mismatch %d %h",idx,u.qt);
 if(u.cache.valid[u.cache.sel])ev=(u.cache.base[u.cache.sel]-32'h20000000)>>6;
 end
 while(stall===1)begin @(negedge clk);if(t-prev>20)$fatal;end
 if(res!==addr||extent!==16||alive!==1||freed!==0||hit!==1||stall!==0||(^version)===1'bx)$fatal(1,"metadata %d %h %d %d",j,res,alive,freed);
 @(negedge clk);acc=0;
 if(hits+misses!==j+1)$fatal;
 $display("%0d,%0d,%0d,%0d,%0d,%0d,%0d",idx,first,ev,prev,t,version,u.cache.valid);
 if($test$plusargs("detail"))begin
 $write("STATE");for(k=0;k<`CAP;k=k+1)$write(",%0d:%0d",u.cache.valid[k]?((u.cache.base[k]-32'h20000000)>>6):-1,u.cache.age[k]);$display("");
 end
 end
 $display("OK,%0d,%0d",hits,misses);$finish;
end endmodule

