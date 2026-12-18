from pathlib import Path as P
import zipfile,sys,os,hashlib,shutil,tempfile,csv,json
a=P('TIV_D6').resolve();e=a/'engine'
z=zipfile.ZipFile('TIV_D5_release.zip')
assert hashlib.sha256(P('TIV_D5_release.zip').read_bytes()).hexdigest()=='08d8d59b13c4d3e5aacc94d7c39e5dc78d87f645faa00a3b6be3d36b8db3d953'
for f in z.namelist():
 if '/control/' in f:continue
 p=a/P(f).relative_to("TIV_D5")
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(f))
(a/'control').mkdir(exist_ok=True)
shutil.copy('TIV_D5_release.zip',a/'control/TIV_D5.zip')
def rd(f):return (e/f).read_text(encoding='utf8')
def wr(f,s):(e/f).write_text(s,encoding='utf8')
def rep(s,x,y):
 assert x in s,x
 return s.replace(x,y,1)
s=rd('rtl/metacache_t4.v')
s=rep(s,'input wire [3:0] tag_in,','''input wire [3:0] tag_in,
 input wire pid_ok, input wire [9:0] oid, new_oid, input wire [15:0] snapshot,new_gen,new_size,input wire [3:0] new_tag,''')
s=rep(s,'reg [N-1:0] valid;', '''reg [N-1:0] valid;
reg [9:0] line_oid[0:N-1];
reg [9:0] saved_oid;
reg saved_pid;
reg [N-1:0] pidline;
integer install_count=0,pid_hits=0,no_pid=0;''')
s=rep(s,'if(valid[i] && query_addr_i','if(valid[i] && pid_ok && pidline[i] && oid==line_oid[i] && gen[i]==snapshot && query_addr_i')
s=rep(s,'valid<=0;rr','pidline<=0;install_count<=0;pid_hits<=0;no_pid<=0;valid<=0;rr')
s=rep(s,'if(install||touch)','if(install||touch||realloc_inv_en_i)')
s=rep(s,'updated=install?victim:hitidx','updated=realloc_inv_en_i?sel:(install?victim:hitidx)')
s=rep(s,' case(state)',''' if(realloc_inv_en_i)begin
  valid[sel]<=1;pidline[sel]<=1;line_oid[sel]<=new_oid;gen[sel]<=new_gen;
  base[sel]<=realloc_inv_addr_i;size[sel]<=new_size;life[sel]<=1;freed[sel]<=0;tag[sel]<=new_tag;
  install_count<=install_count+1;
 end
 if(touch)pid_hits<=pid_hits+1;
 case(state)''')
s=rep(s,'mc_miss_cnt_o<=mc_miss_cnt_o+','if(!pid_ok)no_pid<=no_pid+1; saved_oid<=oid;saved_pid<=pid_ok;mc_miss_cnt_o<=mc_miss_cnt_o+')
s=rep(s,'valid[victim]<=1;', 'line_oid[victim]<=saved_oid;pidline[victim]<=saved_pid;valid[victim]<=1;')
# no-PID requests must complete on refill even though no cache hit
s=rep(s,'(!hit && hat_found_i)','(!hit && hat_found_i && !mc_refill_done_o)')
s=rep(s,'!hit && hat_found_i)begin','!hit && hat_found_i && !mc_refill_done_o)begin')
wr('rtl/metacache_t4.v',s)
s=rep(rd('rtl/tinyriscv.v'),'metacache_t4 u_mc_t4 (','''metacache_t4 u_mc_t4 (
   .pid_ok(src_has_oid),.oid(src_oid),.snapshot(snap),.new_oid(hat_last_slot),.new_gen(issued),
   .new_size(ie_reg1_rdata_o[15:0]),.new_tag(ie_reg2_rdata_o[3:0]),''')
wr('rtl/tinyriscv.v',s)
s=rd('tb.v')
s=rep(s,'integer heap_ops',"""integer ba=0,bf=0,bn=0,fn=0,beg6=0,step6=0,pc6=0,nslot=0,nsum=0,evpending=-1,ordered=0,norm6=0,normsvc=0,normwait=0,oidmiss=0,pidpass=0,memops=0,memspan=0,memfirst=0,near253=0;
integer heap_ops""")
s=rep(s,' prev=dut.d3_addr;',""" prev=dut.d3_addr;
 \u0060ifdef BASE_MODE
 if(k==1 && m0_req && m0_addr==32'h20008004)begin
  if(!m0_we)begin
   if(beg6!=0)$fatal(1,"BASE overlap");
   beg6=c;pc6=dut.ie_inst_addr_o;
  end else begin
   if(!beg6 || !step6)$fatal(1,"BASE unpaired head write");
   if(step6==1)begin ba=ba+c-beg6+1;bn=bn+1;end
   else begin bf=bf+c-beg6+1;fn=fn+1;end
   if(bn<4)$display("B6 op=%0d start=%0d end=%0d pc=%h lastpc=%h",step6,beg6,c,pc6,dut.ie_inst_addr_o);
   beg6=0;step6=0;
  end
 end
 if(k==1 && beg6 && m0_req && m0_addr>=32'h20000000 && m0_addr<32'h20004000)step6=m0_we?2:1;
 \u0060else
 if(k==1 && dut.mc_access_en && !dut.freeze)begin
  memops=memops+1;
  if(!dut.src_has_oid)oidmiss=oidmiss+1;
  if(dut.mc_hit)begin
   if(!dut.src_has_oid || dut.mc_gen!==dut.snap || dut.u_mc_t4.line_oid[dut.u_mc_t4.hitidx]!==dut.src_oid)$fatal(1,"PID mismatch");
   pidpass=pidpass+1;
  end
 end
 \u0060endif""")
s=rep(s,'gen5=dut.u_hat.u_hat_par.ptr_alloc_count[slotid5];',"""gen5=dut.u_hat.u_hat_par.ptr_alloc_count[slotid5];
   if(dut.u_hat.u_hat_par.hat_table[slotid5][9:8]==\u0060MEM_ALLOC)$fatal(1,"overwrite live");
   if(k==1 && dut.u_hat.u_hat_par.hat_table[slotid5][9:8]==\u0060MEM_FREE)begin nslot=nslot+1;nsum=nsum+c-accept5;end
   if(k==1 && live5==253 && oldq5==0)near253=near253+1;
   if(evpending>=0)begin
    if(blk5!=evpending)$fatal(1,"not FIFO");
    if(k==1)ordered=ordered+1;
    evpending=-1;
   end""")
s=rep(s,'inqueue5[ev5]=0;',"""if(evpending>=0)$fatal(1,"multiple eviction outside workload");
     evpending=ev5;inqueue5[ev5]=0;""")
# cleanup after nine-object programs can evict once
s=rep(s,'inqueue5[blk5]=1;',"""if(dut.u_hat.u_hat_par.ptr_magic_table[slotid5]!==8'hde || dut.u_hat.u_hat_par.hat_table[slotid5][9:8]!==\u0060MEM_QUARANTINE)$fatal(1,"release state");
    if(k==1 && oldq5<8)begin norm6=norm6+1;normsvc=normsvc+c-request5+1;normwait=normwait+find5-accept5;end
    inqueue5[blk5]=1;""")
s=rep(s,'if(!taken5)begin taken5=c;end','if(!taken5)begin taken5=c;end')
s=rep(s,'access5=access5+1;', 'access5=access5+1;memspan=memspan+c-taken5+1;')
names='ba bf bn fn nslot nsum ordered norm6 normsvc normwait oidmiss pidpass memops memspan near253'.split()
s=rep(s,' $display("WIN',' $display("D6 '+' '.join(k+'=%0d' for k in names)+'",'+','.join(names)+');\n $display("WIN')
wr('tb.v',s)
s=rd('variant.py')
s=rep(s,' j={8:4',''' if i==13:
  return variant(9,kind).replace("h<245","h<253").replace("h<WARMUP","h<0")
 j={8:4''')
wr('variant.py',s)
wr('build.py',rd('build.py').replace("12:'SWpaper'","12:'SWpaper',13:'live253'"))
if P('d6run.py').exists():exec(P('d6run.py').read_text(encoding='utf8'))
if P('d6docs.py').exists():exec(P('d6docs.py').read_text(encoding='utf8'))
if len(sys.argv)>1:
 sys.path.insert(0,str(e));from build import *
 t=P(tempfile.mkdtemp())/'t';shutil.copytree(e,t);os.chdir(t);print(t,flush=True)
 if sys.argv[1]=='probe':
  for m,ids in [('BASE',[4,8,9,13]),('SEHTAG',[0,1,2,3,4,6,7,8,9,10,11,12,13])]:
   design(m)
   for i in ids:
    k=compile_c(m=='BASE',i,1 if i==13 else 19,10)
    run(['vvp','-n',m+'.sim','+ROM='+k+'.hex','+LIMIT=300000'],k+'.log')
    print(k,[l for l in P(k+'.log').read_text().splitlines() if l.startswith(('D6 ','D3 '))],flush=True)
 else:
  for base in [True,False]:
   k=compile_c(base,13,1,0)
   for p in t.glob(k+'.*'):shutil.copy(p,a/'ROM_100k')

