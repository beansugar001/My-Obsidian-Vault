# 阶段 1 接线确认后 STM32 只读复核

用户报告接线已接好后，Windows 已识别 ST-Link。本次新读取通过。先前连接失败记录保留。

| 项目 | 实际值 | 判定 |
| --- | --- | --- |
| GPIOB 时钟 | RCC_APB2ENR=0x0000400D，IOPBEN=1 | PASS |
| PB8 输入配置 | GPIOB_CRH=0x48824444，低四位为4 | PASS，浮空输入 |
| ADC1 状态 | ADC1_CR2=0 | PASS，关闭 |
| PA0 配置 | GPIOA_CRL=0x44444444 | 当前数字浮空输入，未配置 ADC |
| PA0、PB8 读数 | 检查前后均为1/1 | 高电平，无电压换算 |
| 配置保持 | 九项前后相同 | PASS，本次全程只读 |

原始证据见 openocd.log、command.json、summary.json。tcl_offline_validation.log 仅为替身检查，不属于实物读数。原只读脚本输出格式错误已在本次新副本修正，原件保留。

本轮阶段 1 已完成并暂停。后续独立授权、并发互斥及 program 元数据哈希修改仍待审查。尚未擦写任何 Flash、触碰 NVR、复位或配置外设。
