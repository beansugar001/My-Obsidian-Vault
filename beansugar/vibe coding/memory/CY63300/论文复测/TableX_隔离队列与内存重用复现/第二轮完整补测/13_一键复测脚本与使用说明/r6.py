from run import *
from run import test
import run as driver
out=Path(sys.argv[1]).resolve()
f=out/'r6';f.mkdir(exist_ok=True,parents=True)
def patch(src,dst,changes):
 a=b=src.read_text()
 for old,new in changes:
  assert old in b,old
  b=b.replace(old,new,1)
 put(dst,b)
 put(dst.with_suffix('.diff'),''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),src.name,dst.name)))
patch(h3,f/hat,[('output reg ptr_freed_o,','output reg life, output reg [15:0] issued, output reg ptr_freed_o,'),('ptr_freed_o = 1','life = 0; ptr_freed_o = 1'),('ptr_gen_o = ptr_alloc_count[i];',"""ptr_gen_o = ptr_alloc_count[i];
                    life = (hat_table[i][9:8] == `MEM_ALLOC) && ptr_magic_table[i]==`PTR_MAGIC &&
                           ptr_alloc_count[i]>ptr_free_count[i];"""),("alloc_addr_o <= 32'h0;","issued <= 0; alloc_addr_o <= 32'h0;"),('ptr_alloc_count[free_index] <=','issued <= ptr_alloc_count[free_index]+1; ptr_alloc_count[free_index] <=')])
patch(core/system,f/system,[('output wire ptr_freed_o,','output wire life,output wire [15:0] issued, output wire ptr_freed_o,'),('.ptr_freed_o(ptr_freed_o)', '.life(life),.issued(issued),.ptr_freed_o(ptr_freed_o)')])
patch(D[5]/'guard.sv',f/'guard.sv',[('R5.','R6.'),('input [15:0] snapshot,current,','input life,capture,oldref,input [31:0] allocated,input [15:0] issued,current,'),(' wire mismatch',""" reg [15:0] first[0:31],latest[0:31];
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
 wire mismatch"""),('freed ?','(freed || !life) ?')])
patch(D[5]/'body.sv',f/'body.sv',[('guard g(clk,rst_n,req,op==4,ptr_freed_o,snap,ptr_gen_o','guard g(clk,rst_n,req,op==4,ptr_freed_o,dut.life,dut.security_valid && dut.security_operation==1,oldref[0],dut.security_alloc_addr,dut.issued,ptr_gen_o'),('snap,ptr_gen_o,ptr_freed_o','g.snapshot,ptr_gen_o,ptr_freed_o'),('latest[addr[12:8]]=dut.mem_security.ptr_alloc_count[addr[12:8]];', 'latest[addr[12:8]]=dut.issued;')])
shutil.copy(h4,f/handler)
shutil.copy(core/'defines.v',f)
driver.core=f;driver.h3=f/hat;driver.h4=f/handler;D[5]=f
for m in ['func','control','stress','perf']:test(m,f)

