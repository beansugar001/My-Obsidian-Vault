"""Round 3 offline reporting/archive only. Never invokes OpenOCD."""
from pathlib import Path
import json, re, hashlib, shutil, subprocess, struct
from datetime import datetime

EX = Path(__file__).resolve().parent
RUN = EX.parent
BASE = EX.parents[2]
BUILD = BASE/"builds/20261130_150215_409849"
VAULT = Path("D:/obsidianvaults/笔记/beansugar/vibe coding/memory/cy63300自动测试日志")
DEST = VAULT/"2026-11-30_CY63300_启动标记复位对照_第3轮短延时实物结果"
RANK = VAULT/"2026-11-30_CY63300_内存安全七项重要程度排序总表.md"
REPORT = "第7项_启动标记复位对照_第3轮短延时实物报告_20261130.md"
EXPECTED = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"
def read(p): return json.loads(p.read_text(encoding="utf-8-sig"))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,obj): p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def environment():
    proc=subprocess.run(["powershell","-NoProfile","-Command",
      "@(Get-Process -Name openocd -ErrorAction SilentlyContinue | Select-Object Id,ProcessName) | ConvertTo-Json -Compress"],
      capture_output=True,text=True,encoding="utf-8")
    assert not proc.stdout.strip(),proc.stdout
    pending=list(BASE.parents[2].rglob("restore_pending.json"))
    assert not pending,pending
    return {"openocd":[],"restore_pending":[],"time":datetime.now().isoformat()}

def prepare():
    final=read(EX/"phase4_final_state.json")
    assert final["pass"] and final["stm32_config_restored"]
    before=RUN/"preflight_flash/readback.bin"
    after=RUN/"restore/restored_image/readback.bin"
    assert len(after.read_bytes())==65536 and after.read_bytes()==before.read_bytes() and sha(after)==EXPECTED
    checks=[(BASE/"boot_marker.S","652e5c4f7025e41dee20ead7cc230eba1b16d22f694d5d3f959e31fcd841085b"),
      (BASE/"run_boot_marker.py","e45a427213616511c1db2e2cc134247367ed2ec6233b4196fcafa810e941d2cb"),
      (BUILD/"candidate_page.bin","432f96d1563a6be8f16ffdfb538cd20f47b5417b3c5fec97e7951108a3af6f6e")]
    for p,h in checks: assert sha(p)==h,p
    cold=read(EX/"trace_cold/trace_result.json")
    control=read(EX/"trace_no_reset_control/trace_result.json")
    marker=read(RUN/"cold/result.json")
    a=(RUN/"cold/mailbox_a.bin").read_bytes()
    assert a==(RUN/"cold/mailbox_b.bin").read_bytes() and len(a)==16
    assert struct.unpack("<4I",a)==(0x42544D31,0,0x114,0x42544D32)
    assert cold["status"]=="PASS" and marker["status"]=="PASS_CPU_MARKER"
    assert control["status"]=="MARKER_NOT_CONFIRMED"
    for stage in ("cold","no_reset_control"):
        text=(EX/("trace_"+stage)/"openocd.log").read_text(encoding="utf-8-sig")
        assert "ADC_COMPLETE STM32_CONFIG_RESTORED" in text and "ADC_ERROR" not in text
    assert not (RUN/"no_reset_control").exists() and not (RUN/"assert_srst").exists()
    dump(RUN/"result_table_round3_20261130.json",{
      "overall":"STOP_AFTER_NO_RESET_BASELINE_LOW_RESTORED",
      "phase2":"PASS","cold":{"waveform":cold,"cpu_marker":marker,"repeat_capture_used":False},
      "no_reset_control":{"waveform":control,"target_connection":"NOT_EXECUTED",
                           "qualification":"FAILED_BEFORE_ACTION","concurrent_guard":"NOT_EXERCISED"},
      "manual":"SKIPPED","srst":"SKIPPED","restoration":final,
      "runtime_offsets":"cold entry=0; no new SW1/SRST anchors; historical ECALL mapping unresolved",
      "environment":environment()})
    text=f"""# 第7项启动标记复位对照 第3轮短延时实物报告

2026-11-30。本轮取得有效冷启动双脉冲和CPU双邮箱证据。随后无复位前置窗口出现周期低电平，按止损规则跳过SW1/SRST，V2C已完整恢复。四组对照未全部通过。

## 四组结果

| 组别 | PA0原始ADC最小/最大 | 脉冲数与采样宽度 | 尾电平 | CPU双邮箱、entry与secondary_anchor | 判定 |
| --- | --- | --- | --- | --- | --- |
| cold | {cold['min_rail_adc']} / {cold['max_rail_adc']}，掉电≥2 s区间最长{cold['longest_power_off_seconds']} s | 恰好2个，0.912 s、0.893 s | 高 | 两次16 B一致，身份0x42544D31，完成0x42544D32；entry=0x00000000，secondary_anchor=0x00000114；启动页匹配 | 波形与邮箱均PASS |
| no_reset_control前置窗口 | {control['min_rail_adc']} / {control['max_rail_adc']}，全程≥3500 | 15个完整低段，0.889–0.958 s；另有开始时已为低的0.140 s片段 | 高 | 本组未读邮箱，尚未执行CY63300连接动作即止损 | MARKER_NOT_CONFIRMED |
| manual / SW1 | 未测 | 未测 | 未测 | 未读 | SKIPPED |
| srst | 未测 | 未测 | 未测 | 未读 | SKIPPED |

宽度按最后一个低样本时间减第一个低样本时间计算，不是精确边沿测量。原始采样间隔与完整高低分段见各signal_segments.json。首个0.140 s片段跨过采集起点，不能当作一个完整脉冲。本轮未使用cold容错重采。

## 新增证据与限制

1. BOOT_DELAY=0x40000在本样片上已取得完整两低脉冲，采样宽度约0.9 s。此前0.97 s是比例外推；本轮实测按0.912/0.893 s原值报告。
2. 独立cold采集结束且STM32配置恢复后，接回DAPLink，CPU双邮箱在同一暂停窗口内一致。样片确实到达完成标记，两个CPU锚点相差0x114。该结论覆盖这一轮cold，不代表SW1或SRST已重跑。
3. 完成cold邮箱会话后启动无复位采集，第一样本PB8已低，随后持续出现约0.9 s低段。此时本组run_boot_marker.py no_reset_control尚未调用。不能把变化归因于一个没有执行的连接动作；本轮并发互斥放行分支也未得到实物验证。
4. 固定固件在0x15C为park自循环，源程序只安排两次低脉冲，完成标记后没有后续GPIO写入。当前周期变化与预期终态不符。采样没有连续覆盖前一个cold邮箱会话，尚不能区分其init/halt/SBA/shutdown阶段的影响、部分循环重入或其他原因，不能仅凭GPIO认定重复复位。

## 地址偏移对照

本轮cold的entry=0、secondary_anchor=0x114，与第1轮boot_marker晚时点记录相同。SW1和SRST本轮未执行，没有对应锚点。历史ECALL记录过0x00080000/0x00100000，不是本轮boot_marker的读数。现有记录表明不能把某一个历史运行偏移统一应用于所有镜像；映射机制、适用范围及复位路径差异仍未确认。没有采信OpenOCD横幅pc/misa/CSR。

## 安全与恢复

- 指定builds/20261130_150215_409849，候选页432f96d1563a6be8f16ffdfb538cd20f47b5417b3c5fec97e7951108a3af6f6e。
- boot_marker.S、run_boot_marker.py和候选页三项固定哈希均未改变，未重新构建、未修改固件或已验收运行器。
- 全新board_runs/20261130_153514_431303。预检完整V2C与运行基线通过，STM32初始PB8浮空、ADC1_CR2=0，PA0/PB8=1。
- 仅擦写第0页512 B。诊断镜像完整65,536 B独立读回，页内等于候选，页外等于本轮备份。
- cold和无复位前置采集均有ADC_COMPLETE STM32_CONFIG_RESTORED，无ADC_ERROR。后者失败是恒高判据未满足，属于有效采集，不是采集断连。
- 已恢复V2C，65,536 B与本轮备份逐字节一致，SHA-256={EXPECTED}。
- 两次调用返回基线通过，ra_matches=1、leaf_calls=1、saved_ra=0xE8。恢复标记已完成。
- 末次STM32只读核验PB8仍浮空，ADC1_CR2=0，临时ADC/PA0/时钟配置匹配采集前状态。未修改STM32 Flash、未触碰CY63300 NVR，结束无OpenOCD或未处理restore_pending.json。

## 下一条最有区分度的证据

另行授权后，优先连续记录上一场邮箱会话前、init/halt/读SRAM/退出期间和退出后的GPIO与电源，以主机时间标记各动作，并与同长度无会话对照比较。这样才能定位变化是否始于调试访问及其具体阶段。本轮按止损结束，没有额外执行该实验。

## 原始证据

- [机器可读四组总表](result_table_round3_20261130.json)
- [烧录页内页外核验](execution_round3/phase2_verification.json)
- [cold原始波形](execution_round3/trace_cold/openocd.log)、[波形判定](execution_round3/trace_cold/trace_result.json)、[逐段表](execution_round3/trace_cold/signal_segments.json)
- [cold双邮箱判定](cold/result.json)、[邮箱A](cold/mailbox_a.bin)、[邮箱B](cold/mailbox_b.bin)、[原始会话](cold/openocd.log)
- [无复位前置原始波形](execution_round3/trace_no_reset_control/openocd.log)、[失败判定](execution_round3/trace_no_reset_control/trace_result.json)、[完整分段](execution_round3/trace_no_reset_control/signal_segments.json)
- [止损记录](execution_round3/stage3_stop.json)、[固件与调试会话静态审查](execution_round3/post_cold_static_review.json)
- [V2C恢复原始结果](restore/result.json)、[最终独立核验](execution_round3/phase4_final_state.json)、[STM32最终只读日志](execution_round3/stm32_final/stm32_readonly.log)
"""
    (RUN/REPORT).write_text(text,encoding="utf-8")
    index=f"""# 第3轮启动标记复位对照目录

本轮cold完整波形与CPU双邮箱PASS。无复位组在CY连接前的观察窗口已出现低电平，按止损跳过SW1/SRST。V2C完整恢复与2/2基线PASS。没有本轮SW1/SRST波形或邮箱。

- [中文实物报告]({REPORT})
- [机器可读结果](result_table_round3_20261130.json)
- [cold波形](execution_round3/trace_cold/openocd.log)与[CPU双邮箱判定](cold/result.json)
- [无复位前置波形](execution_round3/trace_no_reset_control/openocd.log)与[止损记录](execution_round3/stage3_stop.json)
- [V2C与STM32最终核验](execution_round3/phase4_final_state.json)
- offline_build为零改动复用的固定构建。scripts是源码与规划快照，不是搬移后可直接启动板测的入口。
- 所有实际命令/工作目录在对应command.json或执行日志。SHA256校验清单.json给出逐文件来源、大小、指纹。
- 归档核验结果.json记录复制核验。两个核验元数据文件不自包含其哈希。
"""
    (RUN/"README_目录索引.md").write_text(index,encoding="utf-8")
    # Close phase 4, begin archive phase without replacing marker names.
    p=BASE/"task_plan.md";t=p.read_text(encoding="utf-8")
    a=t.index("### 阶段 4：");z=t.index("### 阶段 5：")
    s=t[a:z].replace("- [ ]","- [x]")
    s=re.sub(r"(\*\*状态：\*\* )in_progress",r"\1complete",s)
    t=t[:a]+s+t[z:]
    t=re.sub(r"(### 阶段 5：[\s\S]*?\*\*状态：\*\* )pending",r"\1in_progress",t,count=1)
    t=re.sub(r"(## 当前阶段\s*\n).*?(?=\n## 各阶段)",r"\1\n阶段 5（cold PASS，无复位前置失败后已恢复，归档本轮证据）\n",t,flags=re.S)
    p.write_text(t,encoding="utf-8")
    note="\n\n"+datetime.now().isoformat(timespec="seconds")+" 第3轮阶段4完成。V2C 65,536 B逐字节与哈希匹配，调用返回2/2通过；末次STM32临时配置只读比对通过。cold PASS，无复位前置MARKER_NOT_CONFIRMED，SW1/SRST跳过。阶段5报告归档开始。\n"
    for name in ("findings.md","progress.md"):
        p=BASE/name;t=p.read_text(encoding="utf-8")
        if name=="progress.md":
            for n in (3,4):
                t=re.sub(r"(### 阶段 "+str(n)+r"：[^\n]+\n- \*\*状态：\*\* )(?:pending|in_progress)",r"\1complete",t,count=1)
            t=re.sub(r"(### 阶段 5：[^\n]+\n- \*\*状态：\*\* )pending",r"\1in_progress",t,count=1)
            t=t.replace("| PA0≥3500、≥3 s 无低脉冲、尾高、留存 PROBE_PROCESS_SNAPSHOT | 待执行 | pending |",
                        "| PA0≥3500、≥3 s 无低脉冲、尾高、留存 PROBE_PROCESS_SNAPSHOT | 前置PB8低，未执行连接，保留原始失败 | FAIL |")
            lines=t.splitlines()
            for i,line in enumerate(lines):
                if line.startswith("| 第 2 组") and "| 待执行 | pending |" in line:
                    lines[i]=line.replace("| 待执行 | pending |","| 前置出现15完整低段+1起始片段，连接未执行 | FAIL |")
                if any(line.startswith("| 第 "+str(n)+" 组") for n in (3,4)) and "| 待执行 | pending |" in line:
                    lines[i]=line.replace("| 待执行 | pending |","| 按止损跳过 | SKIPPED |")
                if line.startswith("| 阶段 4：") and "| 待执行 | pending |" in line:
                    lines[i]=line.replace("| 待执行 | pending |","| V2C全量、2/2基线、STM32末态均通过 | PASS |")
            t="\n".join(lines)+"\n"
        p.write_text(t+note,encoding="utf-8")
    print("PREPARED_ROUND3_REPORT")

def archive():
    assert not DEST.exists(),"Archive already exists"
    rank_before=RANK.read_bytes();rank_text=rank_before.decode("utf-8-sig")
    pattern=r"(?m)^\| \*\*P0（最高）\*\* \| \*\*启动标记复位对照\*\*.*$"
    matches=list(re.finditer(pattern,rank_text));assert len(matches)==1
    row="| **P0（最高）** | **启动标记复位对照**（第7项前置与运行偏移定位） | ✅ 第3轮cold完整双脉冲及CPU双邮箱通过，entry=0、anchor=0x114<br>✅ 低脉冲采样宽度0.912/0.893 s<br>✅ V2C全量恢复与2/2基线、STM32配置末态通过 | ⬜ 无复位前置窗口供电稳定但PB8周期变化，连接动作尚未执行即止损<br>⬜ SW1/SRST未测；需连续覆盖前一场邮箱会话定位变化起点 | **STOP_AFTER_NO_RESET_BASELINE_LOW_RESTORED**。cold新证据已取得，完整四组未验收；0x00080000/0x00100000映射原因未定。[第3轮报告](2026-11-30_CY63300_启动标记复位对照_第3轮短延时实物结果/"+REPORT+") |"
    after=rank_text[:matches[0].start()]+row+rank_text[matches[0].end():]
    (EX/"ranking_before.md").write_bytes(rank_before)
    RANK.write_text(after,encoding="utf-8")
    (EX/"ranking_after.md").write_bytes(RANK.read_bytes())
    dump(EX/"ranking_update.json",{"before_sha256":hashlib.sha256(rank_before).hexdigest(),"after_sha256":sha(RANK),
      "before_row":matches[0].group(),"after_row":row,"only_one_row_changed":True})
    mapping={}
    def copyfile(src,dst):
        dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        mapping[dst.relative_to(DEST).as_posix()]=str(src)
    def tree(src,dst):
        for p in sorted(src.rglob("*")):
            if p.is_file():copyfile(p,dst/p.relative_to(src))
    DEST.mkdir()
    tree(RUN,DEST)
    tree(BUILD,DEST/"offline_build")
    tree(BASE/"round3_live_20261130_153513_978",DEST/"preflight_invocation_evidence")
    for name in ["boot_marker.S","tb_boot_marker.sv","run_boot_marker.py","analyze_boot_trace.py",
                 "stm32_boot_capture.tcl","task_plan.md","findings.md","progress.md"]:
        copyfile(BASE/name,DEST/"scripts"/name)
    for folder in [BASE.parent,BASE.parent.parent]:
        for p in folder.glob("*.py"):copyfile(p,DEST/"supporting_sources"/folder.name/p.name)
    def verify():
        entries=[]
        for rel,source in sorted(mapping.items()):
            src=Path(source);dst=DEST/rel
            assert sha(src)==sha(dst) and src.stat().st_size==dst.stat().st_size,rel
            entries.append({"relative_path":rel,"source":source,"bytes":dst.stat().st_size,"sha256":sha(dst)})
        return entries
    verify()
    p=BASE/"task_plan.md";t=p.read_text(encoding="utf-8")
    t=t.replace("阶段 5（cold PASS，无复位前置失败后已恢复，归档本轮证据）","阶段 5 已完成（本轮按止损闭环，四组未全部通过）")
    a=t.index("### 阶段 5：");z=t.index("## 关键问题",a)
    s=t[a:z].replace("- [ ]","- [x]")
    s=re.sub(r"(\*\*状态：\*\* )in_progress",r"\1complete",s)
    t=t[:a]+s+t[z:]
    t=re.sub(r"(## 下一步\s*\n).*?(?=\n## 当前阶段)",r"\1\n本轮已按止损恢复并归档，暂停实物。cold通过，无复位前置未建立恒高。下一轮需独立授权，优先连续覆盖一次邮箱会话前、中、后的GPIO/供电，定位变化起点。\n",t,flags=re.S)
    p.write_text(t,encoding="utf-8")
    stamp=datetime.now().isoformat(timespec="seconds")
    note="\n\n"+stamp+" 第3轮阶段5完成。归档 "+str(DEST)+"。cold波形与双邮箱PASS，无复位前置恒高失败，后两组SKIPPED；V2C与STM32均恢复。各阶段complete表示按止损结案，不表示四组通过。后续未另开实验。\n"
    for name in ("findings.md","progress.md"):
        p=BASE/name;t=p.read_text(encoding="utf-8")
        if name=="progress.md":
            t=re.sub(r"(### 阶段 5：[^\n]+\n- \*\*状态：\*\* )in_progress",r"\1complete",t,count=1)
            t=re.sub(r"\| 我在哪里？ \|.*", "| 我在哪里？ | 第3轮已按止损收尾、恢复及归档完成 |",t)
            t=re.sub(r"\| 我做了什么？ \|.*", "| 我做了什么？ | 取得有效cold双脉冲与CPU锚点，发现邮箱会话后PB8周期变化，按止损恢复归档 |",t)
        p.write_text(t+note,encoding="utf-8")
    validator=subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",
      r"C:\Users\24796\.gemini\config\skills\planning-with-files-zh\scripts\check-complete.ps1",
      "-PlanFile",str(BASE/"task_plan.md"),"-Validate"],capture_output=True,text=True,encoding="utf-8",errors="replace")
    (EX/"final_plan_validation.log").write_text(validator.stdout+validator.stderr,encoding="utf-8")
    assert validator.returncode==0,(validator.stdout,validator.stderr)
    dump(EX/"final_environment.json",environment())
    for name in ("task_plan.md","findings.md","progress.md"):copyfile(BASE/name,DEST/"scripts"/name)
    for name in ("final_plan_validation.log","final_environment.json"):copyfile(EX/name,DEST/EX.name/name)
    entries=verify()
    dump(DEST/"SHA256校验清单.json",{"algorithm":"SHA256","all_source_destination_equal":True,"entries":entries,
      "excludes":["SHA256校验清单.json","归档核验结果.json"]})
    receipt={"pass":True,"files_verified":len(entries),"archive":str(DEST),"run":str(RUN),
      "overall":"STOP_AFTER_NO_RESET_BASELINE_LOW_RESTORED","cold":"PASS","no_reset_baseline":"FAIL",
      "manual":"SKIPPED","srst":"SKIPPED","restore":"PASS","stm32_final":"PASS",
      "manifest_sha256":sha(DEST/"SHA256校验清单.json"),"time":stamp}
    dump(DEST/"归档核验结果.json",receipt)
    dump(EX/"archive_receipt.json",receipt)
    print(json.dumps(receipt,ensure_ascii=False))

if __name__=="__main__":
    import sys
    {"prepare":prepare,"archive":archive}[sys.argv[1]]()

