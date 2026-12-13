from pathlib import Path
import os,sys,subprocess,difflib,shutil
home=Path(__file__).resolve().parent
os.chdir(home)
os.environ['PATH']=os.environ.get('IV_BIN',r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin')+os.pathsep+os.environ['PATH']
def make(out):
 rtl=out/'rtl';rtl.mkdir(parents=True,exist_ok=True)
 delta=[]
 for src in sorted(Path('base').glob('*.v')):
  a=s=src.read_text()
  name=src.name
  if name=='mcu_memory_security.v':s=Path('hat6.v').read_text()
  if name=='memory_security_instruction_handler.v':s=Path('rev4.v').read_text()
  if name in ['if_id.v','id_ex.v']:
   s=s.replace('input wire clk,','input wire clk,input wire freeze,').replace('gen_pipe_dff #','held_dff #').replace('(clk, rst, hold_en,','(clk, rst, freeze, hold_en,')
  if name=='gen_dff.v':
   s+="""
module held_dff #(parameter DW=32)(input clk,rst,freeze,flush,input [DW-1:0] def_val,din,output reg [DW-1:0] qout);
 always @(posedge clk)
  if(!rst)qout<=def_val;
  else if(!freeze)qout<=flush ? def_val : din;
endmodule
"""
  if name=='id.v':
   s=s.replace('case (opcode)',"""case (opcode)
            7'h0b: begin
                reg1_raddr_o=rs1; reg2_raddr_o=rs2;
                reg_we_o=0;reg_waddr_o=rd;
            end""",1)
  if name=='tinyriscv.v':
   s=s.replace('.mem_rdata_i(rib_ex_data_i)',".mem_rdata_i(reject ? 32'h0 : rib_ex_data_i)")
   s=s.replace('module tinyriscv(','module tinyriscv(output reg fault_o, output reg [3:0] fault_code_o,output reg [31:0] fault_pc_o,')
   s=s.replace('wire hat_enable;', 'wire freeze,reject; wire hat_enable;')
   s=s.replace('    mcu_memory_security u_hat(',Path('connect.vh').read_text()+'\n    mcu_memory_security u_hat(.issued(issued),.life(life),')
   s=s[:s.index('    assign hat_query_en =')]+'endmodule\n'
   for inst in ['u_if_id','u_id_ex']:s=s.replace(inst+'(',inst+'(.freeze(freeze),')
   s=s.replace('.hold_flag_i(ctrl_hold_flag_o)', '.hold_flag_i(freeze ? `Hold_Pc : ctrl_hold_flag_o)',1)
   s=s.replace('wire freeze,reject;', 'wire freeze,reject,lifecycle,finish_op,alloc_ex,hfailed;wire [31:0] hresult;')
   for key in ['lifecycle','finish_op','alloc_ex']:s=s.replace('wire '+key+' ', 'assign '+key+' ')
   s=s.replace('wire [31:0] hresult;\n wire hdone, hfailed, life;', 'wire hdone, life;')
   for sig in ['rib_ex_req_o','rib_ex_we_o','rib_ex_tag_we_o','tag_we_o']:
    s=s.replace('assign '+sig+' = ','assign '+sig+' = (reject || lifecycle) ? 1\'b0 : ')
   for sig,select in [('we','finish_op && alloc_ex && !hfailed'),('waddr','ie_inst_o[11:7]'),('wdata','hresult')]:
    k='assign final_reg_'+sig+' = '
    s=s.replace(k,k+('reject ? 0 : ' if sig=='we' else '')+'lifecycle ? ('+select+') : ')
  (rtl/name).write_text(s)
  delta.extend(difflib.unified_diff(a.splitlines(True),s.splitlines(True),'base/'+name,'rtl/'+name))
 (out/'patch.diff').write_text(''.join(delta))
def compile(out,name,direct=False):
 f=out/name;f.mkdir(exist_ok=True)
 cmd=['iverilog','-g2012','-I','../rtl','-s','tb','-o','sim.vvp']+(['-DDIRECT'] if direct else [])+['../rtl/'+p.name for p in sorted((out/'rtl').glob('*.v'))]+['../../tb.sv']
 (f/'command.txt').write_text(subprocess.list2cmdline(cmd))
 with (f/'compile.log').open('wb') as log:subprocess.run(cmd,cwd=f,stdout=log,stderr=log,check=True)
 return f
