from build_board import T,P,hashes
import json,sys,os,re
t=T.TB_DUAL_RTL_V
t=re.sub(r'    always @\(\*\) begin\n        if \(s0_addr.*?    end',"""    assign s0_rdata = (s0_addr >= base_addr && (s0_addr - base_addr) < 32'h4000) ? rom_mem[(s0_addr - base_addr) >> 2] : 32'hFFFFFFFF;""",t,flags=re.S)
t=re.sub(r'    always @\(\*\) begin\n        s1_rdata.*?    end',"""    assign s1_rdata = 32'h0;
    assign s2_rdata = (s2_addr < 32'h00010000) ? ram_mem[s2_addr[15:2]] : 32'h0;
    assign s3_rdata = 32'h0;""",t,flags=re.S)
T.TB_DUAL_RTL_V=t
T.WORK=T.WORK/"fast"
model=os.environ.get("CY_RTL_MODEL")
bounds={"09":10000000,"10":400000000,"17":10000000,"18":45000000}
for k,vvp in T.compile_dual_rtl_vvp().items():
    if model and model!=k:
        continue
    for n in sys.argv[1:] or hashes:
        d=P(n)
        park=(d/'board.bin').stat().st_size-12
        j=T.run_rtl(vvp,d/'board.hex',0x80000,park,bounds[n])
        (d/(k+'.json')).write_text(json.dumps(j,indent=2))
        print(n,k,j['cyc'],j['mb'][2],j['mb'][3],flush=True)
        assert j['ok'] and j['mb'][5]==1 and j['mb'][2]==hashes[n] and j['mb'][1]==0x80000,j


