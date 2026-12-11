# 第7项启动标记复位对照 第3轮短延时实物报告

2026-11-30。本轮取得有效冷启动双脉冲和CPU双邮箱证据。随后无复位前置窗口出现周期低电平，按止损规则跳过SW1/SRST，V2C已完整恢复。四组对照未全部通过。

## 四组结果

| 组别 | PA0原始ADC最小/最大 | 脉冲数与采样宽度 | 尾电平 | CPU双邮箱、entry与secondary_anchor | 判定 |
| --- | --- | --- | --- | --- | --- |
| cold | 0 / 4095，掉电≥2 s区间最长12.182 s | 恰好2个，0.912 s、0.893 s | 高 | 两次16 B一致，身份0x42544D31，完成0x42544D32；entry=0x00000000，secondary_anchor=0x00000114；启动页匹配 | 波形与邮箱均PASS |
| no_reset_control前置窗口 | 3961 / 4095，全程≥3500 | 15个完整低段，0.889–0.958 s；另有开始时已为低的0.140 s片段 | 高 | 本组未读邮箱，尚未执行CY63300连接动作即止损 | MARKER_NOT_CONFIRMED |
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
- 已恢复V2C，65,536 B与本轮备份逐字节一致，SHA-256=08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a。
- 两次调用返回基线通过，ra_matches=1、leaf_calls=1、saved_ra=0xE8。恢复标记已完成。
- 末次STM32只读核验PB8仍浮空，ADC1_CR2=0，临时ADC/PA0/时钟配置匹配采集前状态。未修改STM32 Flash、未触碰CY63300 NVR，结束无OpenOCD或未处理restore_pending.json。

## 下一条最有区分度的证据

另行授权后，优先连续记录上一场邮箱会话前、init/halt/读SRAM/退出期间和退出后的GPIO与电源，以主机时间标记各动作，并与同长度无会话对照比较。这样才能定位变化是否始于调试访问及其具体阶段。本轮按止损结束，没有额外执行该实验。

## 原始证据

- [机器可读四组总表](result_table_round3_20261130.json)
- [烧录页内页外核验](execution_round3/phase2_verification.json)
- [cold原始波形](execution_round3/trace_cold/openocd.log)、[波形判定](execution_round3/trace_cold/trace_result.json)、[逐段表](execution_round3/trace_cold/signal_segments.json)
- [cold双邮箱判定](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_RTL仿真交接/board_evidence_round3/cold/result.json)、[邮箱A](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_RTL仿真交接/board_evidence_round3/cold/mailbox_a.bin)、[邮箱B](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_RTL仿真交接/board_evidence_round3/cold/mailbox_b.bin)、[原始会话](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_RTL仿真交接/board_evidence_round3/cold/openocd.log)
- [无复位前置原始波形](execution_round3/trace_no_reset_control/openocd.log)、[失败判定](execution_round3/trace_no_reset_control/trace_result.json)、[完整分段](execution_round3/trace_no_reset_control/signal_segments.json)
- [止损记录](execution_round3/stage3_stop.json)、[固件与调试会话静态审查](execution_round3/post_cold_static_review.json)
- [V2C恢复原始结果](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_RTL仿真交接/board_evidence_round3/restore/result.json)、[最终独立核验](execution_round3/phase4_final_state.json)、[STM32最终只读日志](execution_round3/stm32_final/stm32_readonly.log)
