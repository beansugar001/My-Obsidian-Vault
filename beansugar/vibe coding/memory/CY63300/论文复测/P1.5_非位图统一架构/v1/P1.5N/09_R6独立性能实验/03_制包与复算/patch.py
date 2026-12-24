def edit(path,old,new):
    val=read(path)
    assert val.count(old)==1,(path,old,val.count(old))
    put(path,val.replace(old,new))
op='        case (opcode)\n'
edit(e/'rtl/id.v',op,op+"""@ifdef R6_POP
            7'h2b: begin
                reg1_raddr_o = rs1; reg2_raddr_o = rs2;
                reg_we_o = (funct7 == 0 && funct3 == 0);
                reg_waddr_o = rd;
                op1_o = reg1_rdata_i; op2_o = reg2_rdata_i;
            end
@endif
""".replace('@',chr(96)))
ex=e/'rtl/ex.v'
edit(ex,'    assign op1_add_op2_res = op1_i + op2_i;',"""@ifdef R6_POP
    // Balanced 32-bit population count. rs2=zero for count alone.
    wire [2:0] r6_n [0:7];
    wire [3:0] r6_b [0:3];
    wire [4:0] r6_h [0:1];
    wire [5:0] r6_count;
    genvar r6_i;
    generate
      for(r6_i=0; r6_i<8; r6_i=r6_i+1) begin: r6_quad
        assign r6_n[r6_i]={2'b0,op1_i[4*r6_i]}+{2'b0,op1_i[4*r6_i+1]}+
                           {2'b0,op1_i[4*r6_i+2]}+{2'b0,op1_i[4*r6_i+3]};
      end
      for(r6_i=0; r6_i<4; r6_i=r6_i+1) begin: r6_byte
        assign r6_b[r6_i]={1'b0,r6_n[2*r6_i]}+{1'b0,r6_n[2*r6_i+1]};
      end
      for(r6_i=0; r6_i<2; r6_i=r6_i+1) begin: r6_half
        assign r6_h[r6_i]={1'b0,r6_b[2*r6_i]}+{1'b0,r6_b[2*r6_i+1]};
      end
    endgenerate
    assign r6_count={1'b0,r6_h[0]}+{1'b0,r6_h[1]};
@endif
    assign op1_add_op2_res = op1_i + op2_i;""".replace('@',chr(96)))
edit(ex,op,op+"""@ifdef R6_POP
            7'h2b: begin
                jump_flag = @JumpDisable;
                hold_flag = @HoldDisable;
                jump_addr = @ZeroWord;
                mem_wdata_o = @ZeroWord;
                mem_raddr_o = @ZeroWord;
                mem_waddr_o = @ZeroWord;
                mem_we = @WriteDisable;
                reg_wdata = op2_i + {26'b0,r6_count};
            end
@endif
""".replace('@',chr(96)))
tb=b/'tb_bench.v'
edit(tb,'integer i,cycles','integer r6_ops,r6_k;\nreg [31:0] r6_gold;\ninteger i,cycles')
edit(tb,' stores=0;',' r6_ops=0; stores=0;')
edit(tb,'  if(cycles%5000000',"""@ifdef R6_POP
  if(dut.ie_inst_o[6:0] == 7'h2b && !dut.freeze) begin
    r6_ops=r6_ops+1;
    r6_gold=dut.ie_op2_o;
    for(r6_k=0;r6_k<32;r6_k=r6_k+1) r6_gold=r6_gold+dut.ie_op1_o[r6_k];
    if((^r6_gold)===1'bx || dut.ex_reg_wdata_o!==r6_gold) $fatal(1,"R6 mismatch op %d",r6_ops);
  end
@endif
  if(cycles%5000000""".replace('@',chr(96)))
edit(tb,'    $display("BENCH_END','    $display("R6_OPS count=%0d",r6_ops);\n    $display("BENCH_END')
irq=e/'table07/tb_irq.v'
edit(irq,'isr_entry_pc, isr_body_pc','isr_read_pc, isr_entry_pc, isr_body_pc')
edit(irq,'        if (!$value$plusargs("ISR_BODY', '        if (!$value$plusargs("ISR_READ=%h", isr_read_pc)) $fatal(1,"ISR_READ");\n        if (!$value$plusargs("ISR_BODY')
edit(irq,'                /* T5_body:', '''                if (got_t4 && dut.ie_inst_addr_o == isr_read_pc && !dut.freeze)
                    $display("R6_READ_EX id=%0d cyc=%0d",cur_irq_id,cyc);
                /* T5_body:''')
edit(irq,'                    if ((t5b_cyc - t0_cyc) >= deadline_cyc)\n                        deadline_miss_cnt = deadline_miss_cnt + 1;','')
edit(irq,'                    t6r_cyc = cyc;', '''                    t6r_cyc = cyc;
                    if ((t6r_cyc - t0_cyc) >= period)
                        deadline_miss_cnt = deadline_miss_cnt + 1;''')
edit(irq,'        if (!$value$plusargs("DEADLINE_CYC=%d", deadline_cyc)) deadline_cyc = 120;', '')
edit(irq,'timeout_cyc, deadline_cyc;', 'timeout_cyc;')
runner=c/'runner.py'
edit(runner,'            hex_p = ROOT / "engine/table08/images"', '''            if is_smoke:
                task = dict(task, **task["diagnostic"])
            if task.get("pop"):
                defs.append("R6_POP=1")
            hex_p = ROOT / "engine/table08/images"''')
edit(runner,'f"BOOT={1 if is_smoke else 0}"','"BOOT=0"')
edit(runner,'f"ISR_BODY={meta[\'ISR_BODY\']}"','f"ISR_READ={meta[\'ISR_READ\']}", f"ISR_BODY={meta[\'ISR_BODY\']}"')
edit(runner,'validators.validate_bench(txt, task, is_smoke, run_dir / "ram.txt")','validators.validate_bench(txt, task, False, run_dir / "ram.txt")\n            if res["status"]=="PASS":\n                from audit import bench\n                bench(res,task,txt,run_dir,is_smoke)')
edit(runner,'                import csv','                from audit import timing\n                timing(res,task,txt,run_dir,n_irqs,is_smoke)\n                import csv')
edit(runner,'        ensure_snapshot(tools, run_dir, tb_rel, top, defs, temp_dir)','''        manual=srv_cfg.get("manual",False)
        if manual:
            tools=dict(tools,prepare=True)
        ensure_snapshot(tools, run_dir, tb_rel, top, defs, temp_dir)''')
edit(runner,'        rc1, t1, _ = run_cmd','        if tools.get("prepare"): return sdir\n        rc1, t1, _ = run_cmd')
anchor='\n        rc, txt, dt = run_cmd('
edit(runner,anchor,'\n        if manual: return {"manual":str(run_dir)}'+anchor)
shutil.copy(root/'audit.py',c)
ref=read(n8/'01_输入与校验/verify_pc_ref.py')
ref=ref[ref.index("STEP_TABLE ="):ref.index("def check_rational_bounds")]
ref=ref[:ref.index('    (OUT_DIR /')]+'''    return pcm_in_words, enc_words, dec_words
'''
put(c/'reference.py','import struct\n'+ref)
disp=c/'dispatch.py'
edit(disp,'    if args.task:', '''    if args.mode=="start" and not args.task and not args.group:
        chosen=["C2","BF"]
    if args.mode=="recover" and not args.task and not args.group:
        chosen=[g for g in groups if (ROOT/"work"/g/"formal"/"state.json").exists()]
        if not chosen:
            print("No formal groups started. Use 01_START or 03_RECOVER --group NAME.")
            return 2
    if args.task:''')
edit(disp,'"""R5.', '"""R6.')
col=c/'collector.py'
val=read(col).replace('P15N_R5_A','P15N_R6').replace('table08_18items','table08_variants')
val=val[:val.index('    t4_rows =')] + val[val.index('    t8_rows ='):]
val=val[:val.index('    t10_rows =')] + val[val.index('    ts = datetime'):]
val=val[:val.index('    if group=="T04"')]+'''    if t8_rows: payloads.append(("tables/table08_variants.csv", _csv_bytes(t8_rows)))
    for item in t_state.values():
        info=item.get("details",{}).get("timing",[])
        if info: payloads.append(("tables/table07_timing.csv",_csv_bytes(info)))
    payloads.append(("settings.json",json.dumps(active_tasks,ensure_ascii=False,indent=2).encode()))
'''+val[val.index('    for mf in'):];put(col,val)
for code in cfg['groups']:
    for ext in ['cmd','sh']:
        text=read(out/('01_START.'+ext)).replace('--mode start','--mode start --group '+code)
        put(out/('RUN_'+code+'.'+ext),text)
