from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv, hashlib, json, os, re, subprocess, sys

os.chdir(Path(__file__).resolve().parent)
old = Path(r"D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216\03_table_xii\alloc")
tools = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
env = dict(os.environ, PATH=str(tools)+os.pathsep+os.environ["PATH"])
raw=Path("raw")
raw.mkdir(exist_ok=True)
layouts=Path("layouts")
layouts.mkdir(exist_ok=True)

def command(name, argv):
    (raw/(name+".command.json")).write_text(json.dumps(list(map(str,argv)),indent=2))
    result=subprocess.run(list(map(str,argv)),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
    (raw/(name+".log")).write_bytes(result.stdout)
    result.check_returncode()
    return result.stdout.decode(errors="replace")

def compile_model(width,cap):
    name=f"w{width}_{cap}"
    mode=0 if width==1 else 1
    match=0 if width==1 else 2
    exe=raw/(name+".vvp")
    args=[tools/"iverilog.exe","-g2012","-I","rtl","-DCAP=8","-DPOL=3",
          f"-DHAT_ENTRIES={cap}","-DHAT_BLOCK_SIZE=64","-DHAT_POOL_SHIFT=6",
          f"-DHAT_ALLOC_MODE={mode}",f"-DHAT_PARALLEL_WIDTH={width}",f"-DHAT_MATCH_MODE={match}",
          "-s","tb_table_xii_alloc_fullcpu","-o",exe,"tb_measure.v"]
    command(name+"_compile",args+sorted(p for p in Path("rtl").glob("*.v") if p.name!="defines.v"))
    return exe

def run(exe,width,cap,occ,kind):
    file=layouts/f"{kind}_cap{cap}_{occ}.hex"
    original=(old/"layouts"/file.name).read_bytes()
    file.write_bytes(original)
    masks=[int(x,16) for x in original.splitlines()]
    assert len(masks)==(1000 if kind=="uniform" else 1)
    id=f"{kind}_w{width}_{cap}_{occ}"
    target=raw/(id+".csv")
    args=[tools/"vvp.exe",exe,"+ROM=txii_alloc_fw.hex",f"+CSV={target.as_posix()}",
          f"+CFG={id}",f"+NLAYOUTS={len(masks)}",f"+LAYOUTS={file.as_posix()}"]
    if kind=="contig" and cap==256 and occ==99:args.append("+TRACE")
    log=command(id,args)
    assert re.search(rf"total={len(masks)} ok={len(masks)} err=0 meta_corrupt=0 total_cyc=\d+ xz=0",log),log[-500:]
    with target.open(newline="") as f: rows=list(csv.DictReader(f))
    assert len(rows)==len(masks)
    for mask,r in zip(masks,rows):
        free=next(i for i in range(cap) if (mask>>i)&1==0)
        assert int(r["n_live"])==mask.bit_count() and int(r["first_free"])==free
        assert int(r["ret_addr"],16)==int(r["wb_addr"],16)==0x20000000+64*free
        e,q,h,d,w,c=(int(r[k]) for k in ("ex_start","req_acc","hat_upd","ex_done","wb_edge","commit_cyc"))
        assert 0<e<=q<=h<=d<w<=c and d-e+1==int(r["ex_lat"]) and c-e==int(r["commit_lat"]),r
        assert 0<=int(r["freeze_edges"])<=w-e and int(r["mc_stall_edges"])==0,r
    print(id,len(rows),flush=True)

if __name__=="__main__":
    if "pilot" in sys.argv:
        command("iverilog_version",[tools/"iverilog.exe","-V"])
        command("python_version",[sys.executable,"--version"])
        run(compile_model(8,256),8,256,99,"contig")
    else:
        def variants(cap):
            exe=compile_model(8,cap)
            for occ in (50,75,90,99):
                for kind in ("uniform","contig"):
                    if cap==256 and occ==99 and kind=="contig": continue
                    run(exe,8,cap,occ,kind)
        for width in (1,4):
            run(compile_model(width,256),width,256,99,"contig")
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(variants,(64,128,256,512)))
