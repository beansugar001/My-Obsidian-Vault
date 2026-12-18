from pathlib import Path as P
s=P('counter4.py').read_text().replace("('cost_path_'+sys.argv[1])","'cost_path_window'").replace('[100,1000]','[100,1000]').replace("if isx and name=='assign':continue","if name!='orig':continue")
s=s.replace("p=P('tb.v')",'''c=c.replace('perf_snapshot()', 'tiny_snapshot()').replace('static uint64_t empty_loop_cost', """static inline perf_snapshot_t tiny_snapshot(void) {
 perf_snapshot_t v={0};v.cycles=read_mcycle();v.sec_stall=read_sec_stall();return v;
}
static uint64_t empty_loop_cost""")
p=P('tb.v')''').replace("if len(loops)==3","if len(loops)==3")
exec(s)

