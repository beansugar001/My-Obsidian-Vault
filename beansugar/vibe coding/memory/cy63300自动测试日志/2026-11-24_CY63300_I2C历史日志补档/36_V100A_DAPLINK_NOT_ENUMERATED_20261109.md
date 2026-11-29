# V100A：DAPLink 未被 OpenOCD 找到

日期：2026-11-09（Asia/Shanghai）

用户重复运行 V100 命令时，阶段保护提示 `MARKER_ALREADY_EXISTS`。检查发现此 marker 对应的首次 V100A 已在 16:19:03 启动 OpenOCD，但初始化报错 `unable to find CMSIS-DAP device`，随后返回码 3；`TARGET_WRITE_COUNT=0`，没有目标 MMIO 写入。异常结束后的 `jtag_trst` assertion 是 OpenOCD 清理错误的后续输出，不是写入发生的证据。

对应运行目录：`runs/BBX_V100A_CLOCK_ON_AFTER_REPLUG_01_20261109_161903_267782/`  
原始日志 SHA256：`046A6E43900FDB276296357DEE9539B8F49DE125CA57BAA9B6E43B0C8AB67BBF`  
marker：`markers/BBX_V100A_CLOCK_ON_AFTER_REPLUG_01.attempted.json`（保留，不删除、不复用）。

随后进行的只读 Windows PnP 查询未列出 CMSIS-DAP/DAPLink 调试器设备；当前没有 OpenOCD 进程。故当前判断为调试器未枚举/不可用，尚无芯片连接尝试成功的证据。此阶段已消费；不能用同一命令重跑。先检查 DAPLink 的 USB 数据线、USB 端口和设备管理器枚举状态。确认 Windows 已出现 CMSIS-DAP 后，再为新的阶段编号准备入口。当前没有必要执行目标板操作。
