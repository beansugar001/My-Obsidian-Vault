"""Offline close-out only. Does not invoke any hardware tool."""
from pathlib import Path
import json, hashlib, re, shutil, subprocess
from datetime import datetime

BASE = Path(__file__).resolve().parent
RUN = BASE / "board_runs/20261130_151144_389817"
EX = RUN / "execution_round2_151218_003"
BUILD = BASE / "builds/20261130_150215_409849"
VAULT = Path("D:/obsidianvaults/笔记/beansugar/vibe coding/memory/cy63300自动测试日志")
DEST = VAULT / "2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果"
RANK = VAULT / "2026-11-30_CY63300_内存安全七项重要程度排序总表.md"
REPORT = "第7项_启动标记复位对照_第2轮短延时实物报告_20261130.md"
EXPECTED = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def dump(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def environment():
    p = subprocess.run(["powershell", "-NoProfile", "-Command",
        "@(Get-Process -Name openocd -ErrorAction SilentlyContinue | Select-Object Id,ProcessName) | ConvertTo-Json -Compress"],
        capture_output=True, text=True, encoding="utf-8")
    assert not p.stdout.strip(), p.stdout
    pending = list((BASE.parents[2]).rglob("restore_pending.json"))
    assert not pending, pending
    return {"openocd": [], "restore_pending": [], "checked": datetime.now().isoformat()}

def prepare():
    final = read(EX / "phase4_final_state.json")
    assert final["cy63300_v2c"]["pass"] and final["cy63300_v2c"]["byte_equal"]
    assert final["stm32_cleanup"]["pass"]
    image = RUN / "restore/restored_image/readback.bin"
    backup = RUN / "preflight_flash/readback.bin"
    assert len(image.read_bytes()) == 65536 and image.read_bytes() == backup.read_bytes()
    assert sha(image) == EXPECTED
    assert sha(BUILD / "candidate_page.bin") == "432f96d1563a6be8f16ffdfb538cd20f47b5417b3c5fec97e7951108a3af6f6e"
    assert sha(BASE / "boot_marker.S") == "652e5c4f7025e41dee20ead7cc230eba1b16d22f694d5d3f959e31fcd841085b"
    env = environment()
    dump(EX / "closeout_environment.json", env)
    summary = {
        "overall": "STOP_AFTER_INVALID_COLD_CAPTURE_RESTORED",
        "run": str(RUN), "build": str(BUILD),
        "phase2": "PASS", "cold": {
            "status": "INVALID_CAPTURE", "reason": "SWD interrupted; observer power continuity not maintained",
            "operator_report": "STM32 或 ST-Link 曾断电",
            "partial_samples": read(EX / "cold_partial_samples.json"),
            "pulse_count": None, "pulse_widths": None, "mailbox": "NOT_ACQUIRED",
            "entry": None, "secondary_anchor": None},
        "no_reset_control": "SKIPPED", "manual": "SKIPPED", "srst": "SKIPPED",
        "restore": {"status": "PASS", "bytes": 65536, "sha256": EXPECTED,
                    "byte_equal": True, "call_return_checks": "2/2 PASS"},
        "stm32_config_cleanup": read(EX / "stm32_cleanup_result.json"),
        "runtime_offset_comparison": "UNRESOLVED_NO_NEW_VALID_CAPTURE",
        "concurrent_guard_hardware": "NOT_EXERCISED", "environment": env,
        "phase_closure_does_not_mean_four_trials_passed": True
    }
    dump(RUN / "result_table_round2_20261130.json", summary)
    index = """# 第 2 轮短延时实物结果目录

本轮状态 STOP_AFTER_INVALID_COLD_CAPTURE_RESTORED。cold 采集失效，后三组跳过，V2C 已恢复。目录没有后三组波形或本轮 boot_marker 双邮箱，因为这些操作没有执行。

- [中文实物报告](%s)
- [机器可读总表](result_table_round2_20261130.json)
- [cold 原始采样日志](execution_round2_151218_003/trace_cold/openocd.log)
- [cold INVALID_CAPTURE 判定](execution_round2_151218_003/trace_cold/trace_result.json)
- [部分样本及供电区间](execution_round2_151218_003/cold_partial_samples.json)
- [用户确认采集设备曾断电](execution_round2_151218_003/operator_capture_power_event.json)
- [阶段 2 页内/页外独立核验](execution_round2_151218_003/phase2_verification.json)
- [V2C 恢复结果](restore/result.json)
- [V2C 与 STM32 最终状态](execution_round2_151218_003/phase4_final_state.json)
- [STM32 临时配置恢复日志](execution_round2_151218_003/stm32_cleanup.log)
- [STM32 恢复前只读检查](execution_round2_151218_003/stm32_post_abort_readonly.log)
- [原始失败及止损记录](execution_round2_151218_003/stage3_stop.json)
- 归档新增 offline_build 为固定构建产物，offline_gate1 为门禁原始证据，scripts 为源码和规划快照，preflight_invocation_evidence 为本轮启动前证据。
- 逐文件来源/大小/SHA-256 在 SHA256校验清单.json，校验结果在归档核验结果.json。两个校验元数据文件不自包含其哈希。
- scripts 仅为审计快照。不要从归档直接启动板测，原始命令及工作目录见各 command.json。
""" % REPORT
    (RUN / "README_目录索引.md").write_text(index, encoding="utf-8")

    p = BASE / "task_plan.md"
    text = p.read_text(encoding="utf-8")
    text = re.sub(r"(## 下一步\s*\n).*?(?=\n## 当前阶段)", r"\1\n本轮 cold 因采集侧供电中断与 SWD 错误失效，后三组止损跳过。V2C 与 STM32 临时配置已恢复。完成归档后停止，不重试；新轮次需保证采集设备持续供电并取得独立授权。\n", text, flags=re.S)
    text = re.sub(r"^- \[ \] \*\*第 1 组.*$", "- [x] cold 已尝试，因采集侧断电及 ADC_ERROR 判 INVALID_CAPTURE，未采本轮邮箱，已按止损转恢复。", text, flags=re.M)
    for n, name in [(2, "no_reset_control"), (3, "manual"), (4, "srst")]:
        text = re.sub(r"^- \[ \] \*\*第 "+str(n)+r" 组.*$", "- SKIPPED："+name+"，cold 无效，按止损规则未执行。", text, flags=re.M)
    text = text.replace("| 错误 | 尝试次数 | 解决方案 |", "| 错误 | 尝试次数 | 解决方案 |")
    marker = "| 2026-11-30 第 2 轮 cold 采集侧断电"
    if marker not in text:
        text = text.replace("| 错误 | 尝试次数 | 解决方案 |\n|------|---------|---------|",
            "| 错误 | 尝试次数 | 解决方案 |\n|------|---------|---------|\n"
            "| 2026-11-30 第 2 轮 cold 采集侧断电、SWD 中断、ADC_ERROR且临时配置残留 | 1 | 原轨迹判 INVALID_CAPTURE，跳过后三组，完整恢复 V2C并验证2/2，STM32临时配置按前值恢复回读通过；不重试 |")
    p.write_text(text, encoding="utf-8")
    p = BASE / "progress.md"
    text = p.read_text(encoding="utf-8")
    pos = text.index("## 第 2 轮会话")
    prefix, tail = text[:pos], text[pos:]
    for stage in [2,3,4]:
        tail = re.sub(r"(### 阶段 "+str(stage)+r"：[^\n]+\n- \*\*状态：\*\* )pending", r"\1complete", tail, count=1)
    tail = re.sub(r"(### 阶段 5：[^\n]+\n- \*\*状态：\*\* )pending", r"\1in_progress", tail, count=1)
    rows = {
      "阶段 2：第 2 轮只读预检 + 烧录": ("新预检、STM32只读与64 KiB页内/页外核验通过", "PASS"),
      "第 1 组": ("采集侧曾断电，SWD/ADC_ERROR，758个前置样本，未采邮箱", "INVALID_CAPTURE"),
      "第 2 组": ("cold无效后止损跳过", "SKIPPED"),
      "第 3 组": ("cold无效后止损跳过", "SKIPPED"),
      "第 4 组": ("cold无效后止损跳过", "SKIPPED"),
      "阶段 4：V2C 恢复核验": ("65,536 B逐字节及哈希匹配，2/2调用返回，STM32临时配置恢复", "PASS")}
    lines=tail.splitlines()
    for i,line in enumerate(lines):
        for key,(value,status) in rows.items():
            if line.startswith("| "+key) and "| 待执行 | pending |" in line:
                lines[i]=line.replace("| 待执行 | pending |", "| "+value+" | "+status+" |")
    tail="\n".join(lines)+"\n"
    tail=re.sub(r"\| 我在哪里？ \|.*", "| 我在哪里？ | 第2轮cold采集无效，已完成强制恢复，阶段5归档中 |",tail)
    tail=re.sub(r"\| 我做了什么？ \|.*", "| 我做了什么？ | 完成新预检与512 B烧录核验，cold失效后跳过后三组，恢复V2C及采集侧临时配置 |",tail)
    p.write_text(prefix+tail,encoding="utf-8")
    print("PREPARED_OFFLINE_CLOSEOUT")

def archive():
    assert not DEST.exists(), "Refuse overwriting archive"
    old=RANK.read_bytes()
    text=old.decode("utf-8-sig")
    pat=r"(?m)^\| \*\*P0（最高）\*\* \| \*\*启动标记复位对照\*\*.*$"
    matches=list(re.finditer(pat,text))
    assert len(matches)==1
    dump(EX/"ranking_update_evidence.json",{"path":str(RANK),"before_sha256":hashlib.sha256(old).hexdigest(),"before_row":matches[0].group()})
    (EX/"ranking_before.md").write_bytes(old)
    row="| **P0（最高）** | **启动标记复位对照**（第7项前置与运行偏移定位） | ✅ 第2轮固定短延时页烧录及64 KiB独立核验通过<br>✅ V2C全量恢复匹配、调用返回2/2通过<br>✅ STM32临时配置恢复回读通过 | ⬜ cold采集设备曾断电，ADC_ERROR，判INVALID_CAPTURE<br>⬜ 无复位/SW1/SRST按止损跳过；保持采集设备持续供电后另行授权新轮次 | **STOP_AFTER_INVALID_COLD_CAPTURE_RESTORED**。没有新的有效脉冲或boot_marker双邮箱，0x00080000/0x00100000偏移原因仍未确认。[第2轮报告](2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果/"+REPORT+") |"
    updated=re.sub(pat,lambda m:row,text)
    # Only the one row is allowed to change.
    assert text[:matches[0].start()]+row+text[matches[0].end():] == updated
    RANK.write_text(updated,encoding="utf-8")
    (EX/"ranking_after.md").write_bytes(RANK.read_bytes())
    evidence=read(EX/"ranking_update_evidence.json")
    evidence.update(after_sha256=sha(RANK),after_row=row,only_one_row_changed=True)
    dump(EX/"ranking_update_evidence.json",evidence)

    mapping={}
    def copy_file(src,dst):
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,dst)
        mapping[dst.relative_to(DEST).as_posix()]=str(src)
    def copy_tree(src,dst):
        for f in sorted(src.rglob("*")):
            if f.is_file(): copy_file(f,dst/f.relative_to(src))
    DEST.mkdir()
    copy_tree(RUN,DEST)
    copy_tree(BUILD,DEST/"offline_build")
    copy_tree(BASE/"round2_gate1_20261130_150048_359",DEST/"offline_gate1")
    copy_tree(BASE/"round2_live_20261130_151143_706",DEST/"preflight_invocation_evidence")
    for name in ["boot_marker.S","tb_boot_marker.sv","run_boot_marker.py","stm32_boot_capture.tcl","analyze_boot_trace.py",
                 "task_plan.md","findings.md","progress.md","closeout_round2.py"]:
        copy_file(BASE/name,DEST/"scripts"/name)
    # Supporting wrappers as evidence snapshots, not an executable relocation.
    for folder in [BASE.parent,BASE.parent.parent]:
        for f in folder.glob("*.py"):
            copy_file(f,DEST/"supporting_sources"/folder.name/f.name)

    def verify():
        entries=[]
        for rel,source in sorted(mapping.items()):
            src,dst=Path(source),DEST/rel
            a,b=sha(src),sha(dst)
            assert a==b and src.stat().st_size==dst.stat().st_size,rel
            entries.append({"relative_path":rel,"source":source,"bytes":dst.stat().st_size,"sha256":b})
        return entries
    entries=verify()
    # Mark closure only after first complete source/archive comparison.
    p=BASE/"task_plan.md"
    text=p.read_text(encoding="utf-8")
    text=text.replace("阶段 5（本轮INVALID_CAPTURE结果归档）","阶段 5 已完成（止损收尾与归档完成，四组测试未全部通过）")
    start=text.index("### 阶段 5：")
    stop=text.index("## 关键问题",start)
    section=text[start:stop].replace("- [ ]","- [x]").replace("in_progress","complete")
    text=text[:start]+section+text[stop:]
    p.write_text(text,encoding="utf-8")
    stamp=datetime.now().isoformat(timespec="seconds")
    note="\n\n"+stamp+" 第2轮阶段5已按止损结果闭环。归档 "+str(DEST)+"。cold INVALID_CAPTURE，后三组SKIPPED，V2C全量恢复与2/2基线PASS，STM32临时配置恢复PASS。全部阶段complete表示收尾完成，不表示四组实测通过。未新开硬件会话。\n"
    for name in ["findings.md","progress.md"]:
        p=BASE/name
        text=p.read_text(encoding="utf-8")
        if name=="progress.md":
            pos=text.index("## 第 2 轮会话")
            head,tail=text[:pos],text[pos:]
            tail=re.sub(r"(### 阶段 5：[^\n]+\n- \*\*状态：\*\* )in_progress",r"\1complete",tail,count=1)
            text=head+tail
        p.write_text(text+note,encoding="utf-8")
    val=subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",
        r"C:\Users\24796\.gemini\config\skills\planning-with-files-zh\scripts\check-complete.ps1",
        "-PlanFile",str(BASE/"task_plan.md"),"-Validate"],capture_output=True,text=True,encoding="utf-8",errors="replace")
    (EX/"final_plan_validation.log").write_text(val.stdout+val.stderr,encoding="utf-8")
    assert val.returncode==0,(val.stdout,val.stderr)
    dump(EX/"final_offline_environment.json",environment())
    # Sync just the final snapshots and validation metadata after phase closure.
    for name in ["task_plan.md","findings.md","progress.md"]:
        copy_file(BASE/name,DEST/"scripts"/name)
    for name in ["final_plan_validation.log","final_offline_environment.json"]:
        copy_file(EX/name,DEST/EX.name/name)
    entries=verify()
    dump(DEST/"SHA256校验清单.json",{
        "algorithm":"SHA256","entries":entries,
        "excludes":["SHA256校验清单.json","归档核验结果.json"],
        "all_source_destination_equal":True})
    result={"pass":True,"files_verified":len(entries),"source_run":str(RUN),"archive":str(DEST),
            "manifest_sha256":sha(DEST/"SHA256校验清单.json"),
            "phase_status":"5/5 CLOSED_PER_ABORT_RULES","cold":"INVALID_CAPTURE","other_trials":"SKIPPED",
            "v2c_sha256":EXPECTED,"v2c_restore":"PASS","stm32_cleanup":"PASS","time":stamp}
    dump(DEST/"归档核验结果.json",result)
    dump(EX/"archive_receipt.json",result)
    print(json.dumps(result,ensure_ascii=False))

if __name__=="__main__":
    import sys
    {"prepare":prepare,"archive":archive}[sys.argv[1]]()

