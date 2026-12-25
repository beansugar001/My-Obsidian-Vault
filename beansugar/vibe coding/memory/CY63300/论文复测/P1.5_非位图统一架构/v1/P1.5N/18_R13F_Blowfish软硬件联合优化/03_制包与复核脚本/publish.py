"""Publish the verified archive and evidence. Only prepend to existing notes."""
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
import json
import re
import sys
import zipfile
from audit import verify
from review import replay, sha, VERSIONS

source_dir = Path(__file__).resolve().parent
base = Path("D:/CY_SIM/R13F_QA/v1")
qa = base / "qa"
pkg = qa / "R13F"
source = base / "R13F_Blowfish.zip"
digest = sha(source.read_bytes())
assert digest == "a39c824ec9f56aeacc3487ebe4399a9d00a393ca79bbffa8c73eb95c269c270e"
z = Path(sys.argv[1])
root = z.parents[2]
out = z / "18_R13F_Blowfish软硬件联合优化"
send = out / "01_发给同学"
proof = out / "02_解压验收"
scripts = out / "03_制包与复核脚本"
dry_run = "--check" in sys.argv


def put(path, data):
    if isinstance(data, str):
        data = data.encode("utf8")
    if path.exists():
        assert path.read_bytes() == data, path
        return
    if dry_run:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    assert path.read_bytes() == data


def copy_file(file, folder):
    put(folder/file.name, file.read_bytes())


assert "recovery and scale PASS" in (qa/"R13F_verify.log").read_text(encoding="utf8")
assert (qa/"R13F_rebuild.log").read_text().count("identical ") == 8
assert (qa/"R13F_02_SMOKE_repeat.log").read_text().count("checked, skipping") == 4
assert not (pkg/"work/R13F/formal").exists()
returns = sorted((pkg/"RETURN").glob("*.zip"))
assert len(returns) == 3
reviewed = []
for file in returns:
    log = StringIO()
    with redirect_stdout(log):
        reviewed.append(replay(source, file, True))
        try:
            replay(source, file)
        except AssertionError as err:
            assert str(err) == "SMOKE_ONLY"
            print("Rejected diagnostic as full: PASS")
        else:
            raise ValueError("Diagnostic accepted as full")
    put(proof/"回传复核"/(file.stem+".txt"), log.getvalue())
    copy_file(file, proof/"回传复核")
assert reviewed[0] == reviewed[1] == reviewed[2]
metrics = reviewed[0]
report = json.loads((base/"offline/R13F.json").read_bytes())
assert [t["variant"] for t in report] == list(VERSIONS)
rows = []
with zipfile.ZipFile(source) as archive:
    for task in report:
        key = task["variant"]
        binary = archive.read(f"R13F/engine/table08/images/{key}.bin")
        assert sha(binary) == task["sha256"]
        verify(key, False, (base/"offline"/(key+".ram")).read_bytes())
        size = archive.read(f"R13F/engine/table08/sources/{key}/size.txt").decode()
        code = int(re.search(r"^\.text\s+(\d+)", size, re.M)[1])
        manual, = (pkg/"manual").glob(key+"_full_*")
        params = manual/"runs"/key
        assert f"/{key}.hex " in (params/"go.f").read_text()
        assert ("R13_IDX4=1" in (params/"x.f").read_text()) == (key in ("B2","B3"))
        for args in ("x.f","e.f","go.f"):
            copy_file(params/args, proof/"手动正式参数"/key)
        run = pkg/"work/R13F/smoke/runs"/key
        assert "qtag" in (run/"elab.txt").read_text(encoding="utf8",errors="ignore")
        assert "stores=18525 loads=395166 mmio=0" in (run/"run.txt").read_text(encoding="utf8")
        for item in metrics:
            if item["task"] != key:
                continue
            direction = "加密" if item["direction"] == "enc" else "解密"
            rows.append(f"|{key}|{direction}|{code}|{len(binary)}|{item['cycles']}|"
                        f"{float(item['cyc_per_unit']):.5f}|{float(item['diff_pct']):+.2f}%|"
                        f"{float(item['perf_16mhz']):.6f}|{float(item['rate_diff_pct']):+.2f}%|")
assert len(rows) == 8
print(*rows,sep="\n")
for file in qa.glob("*.log"):
    copy_file(file, proof)
for file in source_dir.rglob("*"):
    if file.is_file() and "__pycache__" not in file.parts:
        put(scripts/file.relative_to(source_dir), file.read_bytes())
for file in (base/"offline").iterdir():
    if file.suffix in (".json",".ram"):
        copy_file(file, proof/"全量指令级功能")
copy_file(source,send)
put(send/"SHA256SUMS.txt", digest+"  "+source.name+"\n")
if not dry_run:
    (out/"04_正式回传").mkdir(exist_ok=True)

put(out/"给同学的转发说明.md", r"""请用服务器跑 Table VIII 的 Blowfish 加密、解密对照包 R13F_Blowfish.zip。需要 Python 3.10 或以上、Vivado XSim、工作盘空闲至少 2 GiB。包内已有镜像和源码。

Windows 解压到 D:\sim，使 D:\sim\R13F 下直接有 01_START.cmd，双击一次。Linux 解压到短英文无空格路径，加载 Vivado 的 settings64.sh，进入 R13F 目录运行 bash 01_START.sh。脚本先跑四项诊断，通过后自动跑四项全量，最多两路并行。请保持主窗口打开。

可另开 05_STATUS 查看状态。若中途中断，确认进程已结束后在原目录运行 03_RECOVER。需要重新收集时用 04_COLLECT。Windows 入口后缀是 .cmd，Linux 用 bash 加对应的 .sh 文件名。

完成后请将 RETURN 下 SEND THIS ZIP 指出的 RETURN_R13F_FULL_DONE 开头的 ZIP 原样发回。若失败请发回对应 ZIP 和报错，保留目录。只运行 02_SMOKE 得到的是诊断包，还需要用 01_START 完成正式实验。""")

note = f"""# R13F 服务器复测计划与解压验收

2026-12-24 · [服务器下发 ZIP](01_发给同学/R13F_Blowfish.zip) · [[给同学的转发说明]] · 等待下发及正式回传。

SHA-256 为 `{digest}`。

## 要回答的问题

原 FW04 每字节约 61.38 周期。先看只改软件能减少多少循环控制开销，再看加入通用地址计算指令后节约多少周期。最后检查二者能否叠加。预先固定四个对照，保留两个方向的所有结果。原核 B0 与 B1 可直接对照，扩展核 B2 与 B3 的资源与时序成本待综合和实现评估。

{(source_dir/'R13F.md').read_text(encoding='utf8')}

## 最终 ZIP 实际解压后的 Windows Vivado 2022.2 XSim 诊断

每方向 16,384 字节一遍。代码列为正式 ELF 的 .text 长度，BIN 包含常量和链接地址之间的填充。每版都包含 4,196 字节常量表。

|版本|方向|代码 B|BIN B|总周期|周期/字节|周期偏差|16 MHz 折算 MB/s|速率偏差|
|---|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

两个方向使用相同数量的分组、轮次和读写操作，子密钥按相反次序取用。本次两方向计时相同，论文的两个参考值不同，所以偏差不同。四版整机日志均记录 395,166 次读、18,525 次写。每方向 B1 比 B0 少 81,920 周期，相当于每块少 40 周期。B2 比 B0 少 262,144 周期，和每块 64 次索引、每次省两条算术指令的计数一致。B3 每字节合计少 21 周期，节约约 34.22%。B3 是唯一两个方向四项偏差都在 ±5% 内的诊断版本。解密折算速率偏差 +4.28%，距上限约 0.72 个百分点。正式结论取 120 遍同版全量记录。

## 证据与适用范围

- 全规模指令模拟通过 4/4。逐字核对每个版本第 120 遍的完整密文和还原明文。独立参考来自 OpenSSL。指令模拟仅核对功能。实际 XSim 本机运行一遍，正式长测交服务器。
- 第一次诊断停在 B0、B1 的 run -all，缺少完成标志，退出原因未确认。恢复脚本首次遇到临时目录已存在，已改为复用。原日志在 02_解压验收，先前现场随诊断 ZIP 的 work/smoke/history 留存。重新核对所有解压输入与 ZIP 一致后，四版 XSim 全部通过。BASE_MODE 将 hat_enable 置零，保留 qtag 的 1 位与 4 位连接警告。本实验仅覆盖基线整核和 IDX4 寻址扩展。
- 八个 BIN、HEX 重建一致，手动正式参数逐版检查。验证了状态查询、补收、重复运行跳过四个已通过镜像、证据篡改拒绝和正式调度顺序。正式调度检查在调用仿真工具前截停。Linux 已检查五个 Bash 入口的语法，实际运行平台为 Windows。三个诊断回包来自同一次复测。
- 归档脚本在 03_制包与复核脚本。制包依赖本地历史 R5split、R6split 工程，服务器复测所需内容均已打入 ZIP。回传后将完整包存入 04_正式回传，使用 `python -B review.py 下发ZIP 回传ZIP`。核对输入、证据散列、阶段、记录数、宏、计时、寻址次数、RAM、两方向的周期与速率及成对比较。诊断 ZIP 需显式加 --qa-only。
"""
put(out/"00_R13F复测计划与验收.md",note)
heading = "## 2026-12-24 · R13F 服务器包验收通过，待下发"
entry = (heading + """

- Table VIII 第 4、5 项。服务器用 R13F 全量复测，每方向 16 KiB × 120 遍。[[P1.5_非位图统一架构/v1/P1.5N/18_R13F_Blowfish软硬件联合优化/00_R13F复测计划与验收|任务包、八项诊断数据和原始证据]]。程序、日志、断点记录及回包验收脚本已归档。
- Vivado 2022.2 XSim 诊断每方向一遍。原核 B0、B1 为 61.37549、56.37549 周期/字节，扩展核 B2、B3 为 45.37549、40.37549。B3 加密周期与速率偏差 +0.94%、−0.93%，解密 −3.87%、+4.28%。四版 120 遍指令级功能通过，服务器全量 XSim 待回传。正式候选仍为原核 12/18，含既有扩展核 13/18。
- 本机 R11S 已启动，10 项诊断已通过，归档时已确认 S4、S5、S6 正式通过，后续以 D:\\sim\\R11S\\05_STATUS.cmd 为准。R9 已由 R10 接替。R12H 待收正式结果。

""").encode("utf8")
for path in [root/"各表优化策略.md",root/"CY63300_SEHTAG_论文复测进度表.md",z/"04_执行看板.md",z/"04_任务管理/下发登记.md"]:
    raw = path.read_bytes()
    if heading.encode() in raw:
        assert raw.count(entry) == 1
        continue
    pos = raw.index("## 2026-12-24 · ".encode())
    put(out/"05_备份"/path.name, raw)
    temp = path.with_suffix(".r13f_tmp")
    put(temp, raw[:pos]+entry+raw[pos:])
    if not dry_run:
        assert path.read_bytes() == raw
        temp.replace(path)
        assert path.read_bytes().replace(entry,b"") == raw
print("CHECK" if dry_run else "PUBLISHED",digest,out)
