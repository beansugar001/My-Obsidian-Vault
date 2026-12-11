"""Copy and verify the requested handoff; file operations only."""
from pathlib import Path
import json,hashlib,shutil,zipfile,re,subprocess
from datetime import datetime
SRC=Path(__file__).resolve().parent
VAULT=Path("D:/obsidianvaults/笔记/beansugar/vibe coding/memory/cy63300自动测试日志")
DEST=VAULT/"2026-11-30_CY63300_启动标记复位对照_RTL仿真交接"
ZIP=VAULT/(DEST.name+".zip")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not DEST.exists() and not ZIP.exists(),"Refuse overwrite of an existing handoff"
README="""# 交接入口

先读 CY63300_P0_RTL仿真过程与续测交接_20261130.md。

本包包含参考核心RTL快照、原始构建、离线重放入口、原始及本次4/4日志、历史11项回归证据、第3轮板测原始记录和当前规划快照。

先只做离线分析。replay_offline.ps1仅调用iverilog与vvp。不要直接从sources运行原工程硬件脚本。第3轮硬件授权已结束，新实物动作须另行授权。

给下一位agent的开场指令：

请先完整读取本包主交接文档及project_planning下3份规划快照，复核accepted_build与replays的日志，运行独立离线重放。在新目录补充park长时间保持和不同阶段halt对照，不覆盖原始资料。另行审查OpenOCD init/halt/SBA/shutdown路径，区分已证实事实和模型假设，给出能区分原因的下一条证据。当前不要连接探针或进行实物操作。
"""
(SRC/"README_先读.md").write_text(README,encoding="utf-8")
for name,want in {
"boot_marker.S":"652e5c4f7025e41dee20ead7cc230eba1b16d22f694d5d3f959e31fcd841085b",
"run_boot_marker.py":"e45a427213616511c1db2e2cc134247367ed2ec6233b4196fcafa810e941d2cb",
"tb_boot_marker.sv":"6675b0ab7d53b9ad3e074f50f133a97c978721b10179cfa2b0a91c23a8e84878"}.items():
    assert sha(SRC/"sources"/name)==want
    assert sha(SRC.parent/name)==want
plan=SRC.parent/"task_plan.md"
p=subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",
r"C:\Users\24796\.gemini\config\skills\planning-with-files-zh\scripts\check-complete.ps1",
"-PlanFile",str(plan),"-Validate"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=25)
(SRC/"project_planning/plan_validation.log").write_bytes(p.stdout)
assert p.returncode==0
shutil.copytree(SRC,DEST)
entries=[]
for src in sorted(SRC.rglob("*")):
    if not src.is_file():continue
    rel=src.relative_to(SRC);dst=DEST/rel
    assert sha(src)==sha(dst) and src.stat().st_size==dst.stat().st_size
    entries.append({"path":rel.as_posix(),"source":str(src),"bytes":src.stat().st_size,"sha256":sha(src)})
def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
dump(DEST/"SHA256校验清单.json",{"algorithm":"SHA256","entries":entries,
"excludes":["SHA256校验清单.json","归档核验结果.json"]})
receipt={"pass":True,"files_verified":len(entries),"rtl_simulation":"4/4 PASS recompiled from packaged snapshot",
"historical_python_regression":"11/11 PASS (archived evidence, not rerun)",
"hardware_access_this_handoff":False,"archive":str(DEST),"time":datetime.now().isoformat(),
"manifest_sha256":sha(DEST/"SHA256校验清单.json")}
dump(DEST/"归档核验结果.json",receipt)
with zipfile.ZipFile(ZIP,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted(DEST.rglob("*")):
        if p.is_file():z.write(p,arcname=(Path(DEST.name)/p.relative_to(DEST)).as_posix())
with zipfile.ZipFile(ZIP) as z:
    assert z.testzip() is None
    files=[p for p in DEST.rglob("*") if p.is_file()]
    assert len(z.infolist())==len(files)
    for p in files:
        arc=(Path(DEST.name)/p.relative_to(DEST)).as_posix()
        assert hashlib.sha256(z.read(arc)).hexdigest()==sha(p)
result={**receipt,"zip":str(ZIP),"zip_bytes":ZIP.stat().st_size,"zip_sha256":sha(ZIP),"zip_contents_verified":True}
dump(Path(str(ZIP)+".sha256.json"),result)
dump(SRC/"delivery_receipt.json",result)
print(json.dumps(result,ensure_ascii=False))

