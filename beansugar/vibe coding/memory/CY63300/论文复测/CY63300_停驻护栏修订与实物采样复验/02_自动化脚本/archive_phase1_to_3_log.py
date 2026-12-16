import hashlib
import json
import pathlib
import shutil
import subprocess as sp

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214")
OBS_BASE = pathlib.Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测")
OBS_DIR = OBS_BASE / "CY63300_停驻护栏修订与实物采样复验"
TOP_LOG = OBS_BASE / "2026-12-14_CY63300_采样稳定性根因定位与CRC32_RevC阶段日志.md"
REPO_DIR = pathlib.Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    OBS_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Copy Phase 1-3 CRC32 sources, builds, offline verify, scripts, and Round 1 board run
    for sub_src, sub_dst in [
        (ROOT / "crc32", OBS_DIR / "01_CRC32_RevABC构建与离线仿真"),
        (ROOT / "scripts", OBS_DIR / "02_自动化脚本"),
        (ROOT / "board_runs_crc32" / "20261214_203003_060740", OBS_DIR / "03_CRC32_RevC_第1轮实硅与根因抓包"),
    ]:
        if sub_dst.exists():
            shutil.rmtree(sub_dst)
        # Skip .exe/.vvp huge binaries or keep? All .exe/.vvp are small (<300 KB), copy everything except __pycache__
        shutil.copytree(sub_src, sub_dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    # 2. Write comprehensive stage log Markdown
    meas = json.loads((ROOT / "board_runs_crc32" / "20261214_203003_060740" / "measurement_crc32_revC.json").read_text(encoding="utf-8"))
    r_git = sp.run(["git", "-C", str(REPO_DIR), "status", "--porcelain"], stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    git_clean = (r_git.stdout.strip() == "")

    md = f"""# CY63300 实物芯片采样稳定性根因定位与 CRC32 RevC 阶段实验日志

- **记录日期**：2026-12-14
- **当前状态**：✅ **已 100% 实证锁定「完成标志归零 + 二次启动」的真实根因**，并已在 V2C 芯片上只读验证**零 `resumereq` 底层 Raw-DMI SBA 修复方案**；待授权执行第 2 轮 CRC32 RevC 验证（10/10 闭环）后移植至 AES-128。
- **样片安全状态**：✅ 已无条件恢复 **65,536 B V2C 原始基线**（SHA-256 `08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a`），2/2 正常调用返回基线 PASS，0 次触碰 NVR/OTP，0 残留 OpenOCD 进程，只读原仓 `Repo_Fanglongrui` 洁净（`git status` clean = `{git_clean}`）。
- **完整证据目录**：[CY63300_停驻护栏修订与实物采样复验](CY63300_停驻护栏修订与实物采样复验/)

---

## 一、核心结论（一句话讲清真相）

> **此前 CRC32 / AES-128 出现「完成标志被清零、boot_seq 比结果序号大 1、旧结果保留」的真正原因，不是缺少 3 条停泊自循环，也不是插拔 DAPLink 导致掉电复位，而是 `OpenOCD init` 阶段内部调用 `riscv-013.c:3452 (riscv013_examine)` 时偷偷发送了一次 `DMCONTROL.resumereq`（先暂停读 `misa` 后自动恢复运行），而 CY63300 实硅在收到 `resumereq` 后会保留寄存器（如 `ra`）直接跳回 `0x00080000` 重新执行 `_start`！**

这也一举解开了两个历史谜团：
1. **为什么之前 7 项内存安全测试从没露馅？** 因为它们全程只需 `< 0.1 ms`，在 `OpenOCD init` 发送 `resumereq`（`t=506 ms`）与脚本执行 `halt 2000`（`t=578 ms`）之间长达 **72 ms** 的空隙里，第 2 轮已经直接跑完了！（而且这也解释了为什么历史多轮测试读到的入口基址恰好是 `0x00080000`！）
2. **为什么 CRC32 和 AES-128 必现异常？** 因为 CRC32 需约 **4.5 秒**、AES-128 需约 **11.1 秒**，根本不可能在 72 ms 空隙里跑完第 2 轮，于是 `halt 2000` 每次都在第 2 轮刚过 `_start` 清零 `complete` 的瞬间（CRC32 停在 `stage=1`、AES 停在 `stage=3`）把 CPU 冻住！

---

## 二、阶段一与阶段二：CRC32 三版本移植与离线验证（9 组 ISS + 42 组双参考 RTL）

| 版本 | 有效字节 | 停泊结构与位置 | 250 轮三基址 ISS | 双参考 RTL（`tinyriscv` + `Repo_Fanglongrui`） | 扰动对比结论 |
|---|---:|---|---|---|---|
| **RevA**（原 `VIII14` 对照） | 348 B | `0x154: 004000EF`<br>`0x158: 0000006F`<br>`0x15C..: FFFFFFFF` | 3/3 PASS，`crc=0xA45CBD14`，核心指令 `57,344,751` | **正常模式即触发 `RTL_HIT_FF`（预取 `0x15C=FFFFFFFF`）** | 3 级流水线顺序预取会持续取到擦除态 `0xFFFFFFFF`；滑入 `+4/+8` 必非法指令 |
| **RevB**（单变量对照） | 356 B | `0x154: 004000EF`<br>`0x158/15C/160: 3×0000006F` | 3/3 PASS，`crc=0xA45CBD14`，核心指令 `57,344,751` | **6/6 PASS**（三基址 `0x0/0x80000/0x100000`），`mb8=286,722` | 滑入 `+4/+8` 及回跳 `ra` 全安全锁死；但仍无法阻止芯片真重入 `_start` |
| **RevC**（正式候选页） | **512 B**（零 `0xFFFFFFFF`） | `0x1F0: 004000EF`<br>`0x1F4/1F8/1FC: 3×0000006F` | 3/3 PASS，`crc=0xA45CBD14`，核心指令 `57,344,751`，`boot_seq==res_seq` | **6/6 PASS**（三基址），`mb8=286,723`，120 拍零写入、`ra=base+0x1F4` | 彻底消除预取越界与 `ra` 回跳；新增 `boot_seq/result_seq/stage/start_ra` 黑匣子可精准定性真重启 |

- 锁定候选页 `candidate_crc32_revC_r250.bin`（512 B）SHA-256：`bacb5fefd0b1e2d4e39a5eb8faedacc380d02a2e55e442c8ffa053bf016c18f4`。

---

## 三、阶段三实硅复验（CRC32 RevC 第 1 轮，运行目录 `20261214_203003_060740`）

### 1. 完整时间线与 STM32 独立只读采样证据
- `20:30:03`：只读预检 `PASS_COLD_BOOT_PREFLIGHT`，备份 65,536 B Flash 核对 V2C SHA-256 一致；STM32 只读核查 `STM32_STAGE1_COMPLETE PB8_FLOATING ADC1_IDLE CONFIG_UNCHANGED`（`3.253 V`）。
- `20:33:00`：经明确授权后仅烧录 Page 0（512 B）并全片 64 KiB 读回核验通过（`PASS_ECALL_FLASH_AWAIT_MANUAL_COLD_BOOT`）。
- `20:35:48`：STM32 第 1 段采样捕获断电跳变 `(1,1,1) → (0,0,0)`。
- `20:37:54 → 20:47:01`：STM32 第 2 段连续采集 **34,590 个样本（约 9 分 7 秒，平均间隔 15.8 ms）**：于 **`20:38:18.419`** 捕获 CY63300 Type-C 上电跳变为 `(1,1,1)`，此后 **8 分 42 秒全程零跌落、零掉电**。
- `20:47:54 → 20:48:17`：STM32 第 3 段采集 `1,335` 点保持 `(1,1,1)`，于 `20:48:17` 插入 DAPLink USB。
- `20:49:01 → 20:49:03`（DAPLink 插入 **44 秒后**）：执行单暂停窗口双读（64 B 邮箱 + 512 B 启动页），随后自动完成 64 KiB V2C 无条件恢复（`PASS_V2C_RESTORED`）。

### 2. 第 1 轮邮箱黑匣子原始数据（`mailbox_a == mailbox_b`，启动页逐字节一致）

| 偏移 | 字段 | 实测值 | 解读与铁证意义 |
|---|---|---|---|
| `0x00` | `complete_magic` | `0x00000000` | 被第 2 轮 `_start` 清零 |
| `0x04` | `entry_base` | **`0x00080000`** | 第 2 轮以暖重入基址 `0x00080000` 启动 |
| `0x08` / `0x0C` | `bytes` / `rounds_target` | `32,768` / `250` | 参数一致 |
| `0x10` | `rounds_done` | **`250`** | 第 1 轮完整跑完 250 轮 |
| `0x14` | `crc_result` | **`0xA45CBD14`** | 与标准 IEEE CRC32（`zlib.crc32(block*250)`）**逐位一致** |
| `0x18` / `0x1C` | `cyc_start` / `cyc_end` | `85,038` / `71,765,788` | 真实硬件 `cycle (0xC00)` 读数 |
| `0x20` | `cyc_delta` | **`71,680,750`** | `8.750092 cyc/B`（@16 MHz 约 `1.829 MB/s`，耗时 `4.48 s`；对比历史 `71,680,749` 仅差 **1 拍**，与 RTL `286,723 vs 286,722` 精确吻合！） |
| `0x24` | `boot_seq` | **`0x67D5431E`** | 比 `result_seq` 正好大 **1**（`seq_diff = 1`） |
| `0x28` | `result_seq` | **`0x67D5431D`** | 第 1 轮完成时的序号 |
| `0x2C` | `stage` | **`1`** | 第 2 轮在刚过 `_start` 不到 1 ms（尚未建完 CRC 表）即被 `halt` 冻住！ |
| `0x30` | `park_addr` | `0x000801F4` | 第 2 轮按 `0x80000 + 0x1F4` 动态计算 |
| `0x34` | `start_ra_snapshot` | **`0x000001F4`** | **决定性铁证**：证明第 1 轮是从 `0x00000000` 冷启动并在 `0x1F4` 安全停泊，第 2 轮启动时寄存器堆未被清空！ |
| `0x38` | `pre_park_cyc` | `71,765,805` | `cyc_end` 后仅 17 拍即写完邮箱跳向 `park_entry` |
| `0x3C` | `mirror_magic` | `0x00000000` | 被第 2 轮 `_start` 清零 |

### 3. `OpenOCD -d3` DMI 抓包铁证与修复方案只读实证
- **旧脚本 `openocd -d3` 实测**（`ocd_d3_init_trace.log`）：
  - `t = 439 ms`：`riscv013_examine()` 发送 `haltreq`
  - `t = 496 ms`：读取 `misa = 0x1f4`（实为 `ra`）
  - **`t = 506 ms`**：`riscv-013.c:3452` 自动发送 **`resumereq dmactive`**（触发 CY63300 跳回 `0x00080000`！）
  - `t = 578 ms`：72 ms 后脚本 `halt 2000` 才发出第二次 `haltreq`，抓到刚起步的第 2 轮（`stage=1`）。
- **新方案 `sample-raw-sba`（纯底层 Raw-DMI 单次暂停 + SBA 读数，零 `resumereq`）V2C 只读实证**：
  - 不创建 RISC-V target、不执行 `riscv013_examine`、不写 `DMCONTROL=0`、**全程零 `resumereq`**、不写 `DPC`、不发 `reset`；
  - 仅执行 1 次 `DMCONTROL (0x10) = 0x80000001`（`haltreq=1, dmactive=1`），校验 `RAW_DMSTATUS = 0x00430382`（已暂停），通过 SBA（`SBCS=0x38, SBADDRESS0=0x39, SBDATA0=0x3C`）直接双读 SRAM 邮箱与 Flash 启动页，抽象读 `x1 (ra)`；
  - V2C 只读实测一次通过：`RAW_DMSTATUS=0x00430382`、`0x2000F000=0x4D533147`、`0x00000000=0x2000F437`、`RAW_RA=0x000000E8`。

---

## 四、误差原因分类表（严格区分已证实 / 合理推测 / 未知）

| 可能原因 | 判定结论 | 实证依据 |
|---|---|---|
| 调试器接入扰动（`OpenOCD init` 内 `resumereq`） | **已证实（主根因）** | `ocd_d3_init_trace.log` 第 307/311 行明确抓到 `t=506ms resumereq`；DAPLink 插入 44 秒后 OpenOCD 才运行，却抓到刚启动 `<1 ms` 的 `stage=1` 且 `start_ra=0x1F4` |
| 停泊结构问题（缺少 3×`0x0000006F`） | **已证实为真实预取隐患，但非本轮重启主因** | 双参考 RTL 实证 `RevA` 正常停泊即预取 `0x15C=0xFFFFFFFF`；`RevC` 补齐 3×`0x6F` 彻底消除预取越界，但在旧 `openocd init` 下仍出现 `seq_diff=1` |
| DAPLink 物理插入掉电/复位 | **已证伪（针对本轮 CRC32）** | `20:48:17` 插入 DAPLink 后过 44 秒才读邮箱，若是插入即复位，4.5 秒的 CRC32 早就跑完进入 `stage=4`，不会停在 `stage=1` |
| 电源供电跌落 / 接触不良 | **已证伪（CY63300 主供电平稳）** | STM32 第 2 段 `34,590` 点实证上电后 8 分 42 秒全程 `(1,1,1)` 零跌落（仅 ST-Link USB 端出现过瞬时断触） |
| 启动基址 / 常量寻址错误（CRC32） | **已证伪（CRC32 三基址全通）** | 9 组 ISS + 6 组双参考 RTL 均三基址通过，实硅 `crc=0xA45CBD14` 精确正确（注：AES-128 源码确实存在 `li %lo(keys)` 未加 `s1`，后续移植 RevC 时一并修正） |
| 为什么 CY63300 `resumereq` 会跳转 `0x00080000` | **具有源码/实硅证据支持（芯片流片 DM/BootROM 行为）** | `start_ra=0x000001F4` 保留且 `entry=0x00080000`、`magic=0`，属于不复位寄存器堆的软重入；具体硅内门级连线属未知（缺流片网表） |

---

## 五、下一步计划（等待您授权后执行）
1. **CRC32 RevC 第 2 轮验证（使用 `sample-raw-sba` 零 `resumereq` 采样）**：验证 10/10 验收条件全通过（`entry=0x00000000`、`magic=0x43524332`、`boot_seq==result_seq`、`stage=4`、`crc=0xA45CBD14`、`cyc_delta` 有效、零重启）；
2. **移植至 AES-128（RevA/RevB/RevC 离线三基址验证 + 修正 `s1+%lo(keys/sbox)` + 1536 B 内 `0x5F0..0x5FC` 护栏）**：独立申请授权后采用同套 `sample-raw-sba` 零 `resumereq` 方案完成 AES-128 实硅 10/10 复验；
3. 全量归档并同步更新 [CY63300_SEHTAG_论文复测进度表.md](CY63300_SEHTAG_论文复测进度表.md)。
"""

    TOP_LOG.write_text(md, encoding="utf-8")
    (OBS_DIR / "2026-12-14_CY63300_采样稳定性根因定位与CRC32_RevC阶段日志.md").write_text(md, encoding="utf-8")

    # 3. Generate SHA-256 manifest
    manifest = {}
    for f in sorted(OBS_DIR.rglob("*")):
        if f.is_file() and f.name != "SHA256校验清单.json":
            manifest[f.relative_to(OBS_DIR).as_posix()] = {"size_bytes": f.stat().st_size, "sha256": sha256_file(f)}
    (OBS_DIR / "SHA256校验清单.json").write_text(
        json.dumps({"file_count": len(manifest), "files": manifest}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[ARCHIVE_OK] Top log: {TOP_LOG}")
    print(f"[ARCHIVE_OK] Evidence dir: {OBS_DIR} ({len(manifest)} files hashed, git_clean={git_clean})")


if __name__ == "__main__":
    main()
