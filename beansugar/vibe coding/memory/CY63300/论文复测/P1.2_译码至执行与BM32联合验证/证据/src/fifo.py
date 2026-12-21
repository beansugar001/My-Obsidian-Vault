from go import S,P,os,sys,shutil,sp
import importlib.util
def prepare(use):
 dst=P.cwd()/('fifo_on' if use else 'fifo_off')
 if not dst.exists():dst.mkdir()
 for item in ['rtl','mask.vh','top.v','old.S','end.vh','go.py']:
  if item=='rtl':shutil.copytree(S/item,dst/item,dirs_exist_ok=True)
  else:shutil.copy(S/item,dst/item)
 f=dst/'rtl/hat_core_param.v'
 b=f.read_bytes()
 def change(a,c):
  nonlocal b
  if not b.count(a.encode()):raise RuntimeError(a)
  b=b.replace(a.encode(),c.encode(),1)
 change('reg [HAT_IDX_W-1:0]   fl_head;',f"""reg [HAT_IDX_W-1:0]   fl_head;
    localparam integer USE_QUEUE={use};
    reg [HAT_IDX_W-1:0] fs[0:7],fb[0:7];
    reg [2:0] fh,ft;reg [3:0] fc;
    wire take8=USE_QUEUE && fc!=0 && avail_bitmap[fs[fh]] && !memory_pool_bitmap[fb[fh]] &&
        hat_table[fs[fh]][9:8]==`MEM_FREED && hat_table[fs[fh]][57:26]==heap_base_reg+({{24'd0,fb[fh]}}<<POOL_SHIFT);
 """)
 change('fl_head              <=','fh<=0;ft<=0;fc<=0;fl_head              <=')
 change('if (ALLOC_MODE == 0) begin','if(take8)begin free_index<=fs[fh];state<=ST_ALLOCATE;end else if (ALLOC_MODE == 0) begin')
 change('chosen_blk    = pool_idx_comb;', 'chosen_blk    = take8 ? fb[fh] : pool_idx_comb;')
 change('chosen_blk_ok = pool_found_comb;', 'chosen_blk_ok = take8 ? (free_index==fs[fh]) : pool_found_comb;')
 change('if (chosen_blk_ok) begin','if (chosen_blk_ok) begin if(take8)begin fh<=fh+1;fc<=fc-1;end')
 change('memory_pool_bitmap[ev_blk_tmp] <= 1\'b0;',"""memory_pool_bitmap[ev_blk_tmp] <= 1'b0;
 if(USE_QUEUE && fc<8)begin fs[ft]<=ev_slot_tmp;fb[ft]<=ev_blk_tmp;ft<=ft+1;fc<=fc+1;end""")
 f.write_bytes(b)
 v=dst/'end.vh';b=v.read_bytes()
 change('if(kind==2)begin','''if(kind==5 && allocs>=256)begin
 if(dut.hresult!==(32'h20000000+16*(allocs-16)) || dut.issued!==2 || `H.quarantine_count!==8 || `H.fc!==( `H.USE_QUEUE ? 263-allocs:0))fail("fifo result");
 end else if(kind==2)begin''')
 change('if(kind==2 || kind==4 ||','if(kind==5 || kind==2 || kind==4 ||')
 change('if(kind==4 && ops!=nops)', 'if(kind==5 && (ops!=280 || allocs!=264))fail("burst");if(kind==4 && ops!=nops)')
 v.write_bytes(b)
 f=dst/'go.py';b=f.read_bytes()
 change('  if kind==4:',r'''  if kind==5:
   aux=256;ops=280
   fw=intro+' li x31,1\n li x6,240\n3:\n'+alloc+' addi x6,x6,-1\n bnez x6,3b\n'+''.join(f' .insn r 0x0b,1,0,x{i},x18,x19\n' for i in range(2,18))+''.join(f' .insn r 0x0b,2,0,x0,x{i},x0\n' for i in range(2,18))+' li x31,2\n'+alloc*8+end
  if kind==4:''')
 f.write_bytes(b)
 mod=importlib.util.spec_from_file_location("burst",f);m=importlib.util.module_from_spec(mod);mod.loader.exec_module(m)
 return m
if __name__=='__main__':
 for use in (0,1):
  m=prepare(use)
  for name,k,n in [('burst',5,1),('ring',1,1000)]:
   path=f'F{use}_{name}'
   if not P(path,'DONE').exists():m.run(path,k,n)

