from pathlib import Path
import csv
import hashlib
import json
import math
from statistics import mean
from zipfile import ZipFile, ZIP_DEFLATED

work=Path(__file__).resolve().parent
old=Path(r"D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\03_table_xii\alloc")
baseline=old.parents[1]/"rtl"/"t10_t12_cpu"
historic_iv=Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency\06_完整CPU集成\rtl\tinyriscv.v")
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):
    with path.open(newline="") as f: return list(csv.DictReader(f))
def save(name,fields,rows):
    with (work/name).open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.writer(f)
        writer.writerow(fields)
        writer.writerows(rows)
def pct(value,ref): return 100*(value/ref-1)
def pr(values,q): return sorted(values)[math.ceil(len(values)*q)-1]
paper={64:[10,10.8,12.4,15.6],128:[10.1,11,13,17.8],
       256:[10.3,11.4,14,20.6],512:[10.7,12.2,15.8,24.9]}
matrix=[]
paired=[]
evidence={}
for p in (work/"rtl").glob("*.v"):
    assert digest(p)==digest(baseline/p.name),p
for cap,refs in paper.items():
    for occ,ref in zip((50,75,90,99),refs):
        name=f"{cap}_{occ}"
        w8=read(work/"raw"/f"uniform_w8_{name}.csv")
        w4file=old/f"formal_u_V2_W4_fullcpu_cap{name}.csv"
        w1file=old/f"formal_u_V1_serial_fullcpu_cap{name}.csv"
        w4,w1=read(w4file),read(w1file)
        assert len(w8)==len(w4)==len(w1)==1000
        for f in (w4file,w1file):evidence[f.name]=digest(f)
        a,b,c,wb,fr,t1,ex,delta=[],[],[],[],[],[],[],[]
        for x,y,z in zip(w8,w4,w1):
            for key in ("idx","cap","n_live","first_free","ret_addr"):
                assert x[key]==y[key]==z[key], (name,key,x[key],y[key],z[key])
            assert x["alloc_ok"]==y["alloc_ok"]==z["alloc_ok"]=="1"
            idx=int(x["first_free"])
            assert int(x["search_groups"])==idx//8+1 and int(y["search_groups"])==idx//4+1
            v8,v4,v1=(int(row["commit_lat"]) for row in (x,y,z))
            assert v4-v8==idx//4-idx//8
            a.append(v8);b.append(v4);c.append(v1)
            wb.append(int(x["wb_edge"])-int(x["ex_start"]))
            fr.append(int(x["freeze_edges"]))
            t1.append(int(x["t1_hat_lat"]))
            ex.append(int(x["ex_lat"]))
            delta.append(v4-v8)
            paired.append([cap,occ,x["idx"],idx,v1,v4,v8,v4-v8])
        contig=read(work/"raw"/f"contig_w8_{name}.csv")[0]
        matrix.append([cap,occ,w8[0]["n_live"],100*int(w8[0]["n_live"])/cap,ref,mean(c),mean(b),
                       mean(a),mean(wb),mean(ex),mean(fr),mean(t1),pr(a,.99),max(a),max(delta),
                       sum(d>0 for d in delta),pct(mean(a),ref),int(contig["commit_lat"])])
save("TableXII_16格对照.csv",["capacity","nominal_occupancy_pct","live","actual_occupancy_pct","paper",
  "serial_marker_mean","w4_marker_mean","w8_marker_mean","w8_wb_mean","w8_ex_mean","w8_freeze_mean","w8_hat_mean",
  "w8_marker_p99","w8_marker_max","pair_saved_max","pair_saved_count","w8_marker_pct_vs_paper","w8_contig_marker"],matrix)
save("TableXII_配对逐笔.csv",["capacity","occupancy_pct","layout_index","first_free","serial_marker","w4_marker","w8_marker","w4_minus_w8"],paired)
history={"V1":1,"W4":4,"W8":8}
lines=[]
for variant,width in history.items():
    v=read(work/"raw"/f"contig_w{width}_256_99.csv")[0]
    assert int(v["n_live"])==253 and int(v["first_free"])==253
    if width in (1,4):
        path=old/f"contig_{'V1_serial_fullcpu' if width==1 else 'V2_W4_fullcpu'}_cap256_99.csv"
        evidence[path.name]=digest(path)
        prev=read(path)[0]
        for f in ("ex_start","req_acc","hat_upd","ex_done","commit_cyc","ret_addr"):
            assert prev[f]==v[f]
    e=int(v["ex_start"])
    lines.append([variant]+[int(v[k]) for k in ("ex_start","req_acc","hat_upd","ex_done","wb_edge","commit_cyc","ex_lat")]
                 +[int(v["wb_edge"])-e,int(v["commit_lat"]),int(v["freeze_edges"]),int(v["rib_hold_edges"]),int(v["search_groups"])])
save("TableIV_近满边界.csv",["arch","ex_start","hat_req_first","hat_update","ex_done","x8_write_edge","x28_marker",
    "ex_inclusive","x8_write_delta","marker_delta","freeze_edges","rib_hold_edges","search_groups"],lines)
(work/"historical_sha256.json").write_text(json.dumps(evidence,indent=2))
src=historic_iv.read_text(encoding="utf-8-sig").splitlines()
(work/"TableIV_历史停顿计数源码摘录.txt").write_text(f"{historic_iv.name} sha256={digest(historic_iv)}\n"
    +"".join(f"{i+1}: {src[i]}\n" for i in range(1460,1474)),encoding="utf-8")
with ZipFile(work/"既有配对基线CSV.zip","w",compression=ZIP_DEFLATED) as z:
    for file in evidence:
        z.write(old/file,file)
print("matched",len(paired),"matrix rows",len(matrix))
for row in matrix: print(row[0],row[1],*(round(x,3) for x in (row[4],row[6],row[7],row[8],row[16])),row[-1])
print(lines)
