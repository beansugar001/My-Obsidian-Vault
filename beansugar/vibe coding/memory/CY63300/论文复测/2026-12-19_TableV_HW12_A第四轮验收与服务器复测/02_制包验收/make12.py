import zipfile,hashlib,pathlib,collections,csv,io,re,statistics,json,math,gzip
from pathlib import Path as P
p=P(r'D:/xwechat_files/wxid_q9ug39l0kz9n22_1d46/msg/file/2026-12/RETURN_A_OFFLINE_20261218_113432.zip');z=zipfile.ZipFile(p);N=z.namelist();read=lambda x:z.read(x).decode('utf-8-sig','replace').replace('\r','')

import shutil,subprocess as sp,sys
old=P(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测/2026-12-19_TableV_HW11_服务器复测/01_发包/HW11.1/TV11_1.zip')
assert hashlib.sha256(old.read_bytes()).hexdigest()=='9c251e4a97cca0f1ffcb029de8e481932b95e5d1d256037ad23df9d7476a222d'
r=P('HW12build/TV12');e=r/'engine';e.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(old) as zz:
 for n in zz.namelist():
  if n.startswith(('TV11/engine/cut/','TV11/engine/compact/')) or 'codec.v' in n:continue
  t=r/n[5:];t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(zz.read(n))
def wr(p,s):p.write_text(s,encoding='utf8')
def src(p):return p.read_bytes().decode('latin1').replace('\r','')
def pack(s):
 i=s.index(' reg [31:0] has_pid;',s.index('// Per-register'))
 j=s.index(' // Real 8-entry',i)
 new=""" reg [31:0] has_pid;
 wire [9:0] hat_last_slot;
 wire src_has_oid = has_pid[source_reg];
 wire copy_pid = (ie_inst_o[6:0]==7'h13 && ie_inst_o[14:12]==3'd0 && src_has_oid);
 wire [15:0] snap,shadow_extent;
 wire [31:0] shadow_origin;
 wire [9:0] src_oid;
 // Retain invalid LDMeta payload just as the register implementation does.
 (* ram_style="distributed" *) reg [73:0] shadow_mem [0:31];
 reg [31:0] shadow_written;
 wire [73:0] shadow_data = shadow_written[source_reg] ? shadow_mem[source_reg] : 74'd0;
 assign {snap,shadow_origin,shadow_extent,src_oid}=shadow_data;
"""
 if 'wire [4:0] source_reg' in s[i:j]:new=" wire [4:0] source_reg = ie_inst_o[19:15];\n"+new
 s=s[:i]+new+s[j:]
 s=s[:s.index('     has_pid <= 0;')]+s[s.index('     fault_o <= 0;',s.index('     has_pid <= 0;')):]
 s=s[:s.index('     if (final_reg_we && final_reg_waddr')]+s[s.index('     fault_o <= fault_now;'):]
 s=s.replace('origin[source_reg]','shadow_origin').replace('extent[source_reg]','shadow_extent')
 return s.replace(' integer jpid;',""" // HW12 shared port
 wire shadow_we = rst && final_reg_we && final_reg_waddr != 0;
 wire take_alloc = alloc_ex && finish_op && !hfailed;
 wire take_meta = !take_alloc && ldmeta_ex && !mc_stall;
 wire next_valid = take_alloc || (take_meta ? (hat_q_found || mc_hit) : copy_pid);
 wire [73:0] shadow_in =
   take_alloc ? {issued[15:0],hresult[31:0],ie_reg1_rdata_o[15:0],hat_last_slot} :
   take_meta ? {mc_gen,mc_base,mc_size,src_oid} :
   copy_pid ? shadow_data : 74'd0;
 always @(posedge clk) begin
   if (!rst) begin has_pid <= 0; shadow_written <= 0; end
   else if (shadow_we) begin
     has_pid[final_reg_waddr] <= next_valid;
     shadow_written[final_reg_waddr] <= 1'b1;
   end
 end
 always @(posedge clk) if (shadow_we) shadow_mem[final_reg_waddr] <= shadow_in;
 // HW12 end port""")
for name in ['shadow','bram','both']:
 d=e/name;shutil.copytree(e/'full',d,dirs_exist_ok=True)
 if name!='shadow':
  for n in N:
   if n.startswith('01_V3/rtl/G01/') and n.endswith('.v') and not n.endswith(('/rib.v','/ram.v')):
    (d/'rtl'/P(n).name).write_bytes(z.read(n))
  for lst in ['SEHTAG_CORE.lst','SEHTAG_SOC.lst']:
   f=d/lst;wr(f,'\n'.join(x for x in src(f).splitlines() if x not in ['rtl/hat_core_param.v','rtl/combined.v'])+'\n')
  wr(d/'config.txt','CAP=8 FREE_PIPE=1 HAT_ALLOC_MODE=3 HAT_ENTRIES=256 HAT_MATCH_MODE=2 HAT_MATCH_WIDTH=16 PIPE=0 POL=4\n')
 if name!='bram':
  f=d/'rtl/tinyriscv.v';f.write_bytes(pack(src(f)).encode('latin1'))
for g in ['G01','G15']:
 d=P('A12local')/g;d.mkdir(exist_ok=True,parents=True)
 for n in N:
  if n.startswith('01_V3/rtl/'+g+'/') or n in ['01_V3/tb/reg.v'] or n.startswith('01_V3/fw/') and n.endswith('.hex'):
   (d/P(n).name).write_bytes(z.read(n))
 opt=json.loads(read('01_V3/out/'+g+'/reg/commands.txt').splitlines()[0])
 args=['iverilog','-g2012','-I','.']+[x for x in opt if x.startswith('-D')]+['-s','tb_reg_vcd','-o','reg.vvp']+[P(x).name for x in opt if x.endswith('.v')]
 wr(d/'args.txt',json.dumps(args))

