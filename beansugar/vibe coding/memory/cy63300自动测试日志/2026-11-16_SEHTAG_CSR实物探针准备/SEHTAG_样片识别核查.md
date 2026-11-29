# CY63300 样片识别核查

2026-11-16。仅核查本地资料和历史凭证。未连接实物。

| 候选证据 | 已核对结果 | 能判断什么 |
|---|---|---|
| JTAG IDCODE | 旧 TinyRISC-V 和公开 SEHTAG RTL 的 TAP 参数均为版本 1、器件号 E200、制造商字段 537，因此均编码为 0x1E200A6F。V159 实物也读到 0x1E200A6F。 | 可用于确认目标 TAP 响应，不能区分这两个 RTL 的安全能力。 |
| 读 CSR 0x803 | 公开 RTL 的安全控制位复位为零，未实现地址也返回零。前轮原版 RTL 的 CPU 探针记录了同值回写。 | 读零不具鉴别力，不能直接用该探针做无副作用识别。 |
| NVR3 的 UID | 设计文档将 NVR3 标为 UID 区。现有资料未提供 UID、流片批次与安全子系统版本对照。 | 可作为厂商追溯线索。当前不读取该区。 |
| 本地厂商资料 | 在 D:/project/63300 可见的 C、头文件和文本中检索 SEHTAG、CSR_SAFETY_CTRL、MetaCache，未找到匹配。两个厂商 ZIP 只检查了文件名，未发现明确标为 SEHTAG、MetaCache、RTL 或 RISC-V 的条目。 | 当前未得到样片可识别的扩展版本标志。ZIP 文件名检查无法替代全文审计。 |

## 下一项

用户确认绿色点胶载板丝印为 `CJPCBT021-G`，与 `D:/project/RISCV-63300/ESUHM339A-B 全绑定图 A0.pdf` 第 2 页原图一致。绑定图在同页列出项目 `CY63300`、晶圆品名 `ESUHM339A-B`、晶圆品号 `A81000A00069`。可将这组信息交给项目方追溯实物晶圆与流片版本。

下一步请项目方确认这块实物是否对应 `A81000A00069`，以及该晶圆品号对应的 SEHTAG 实现及其安全控制寄存器。现有绑定图可确认文档中的晶圆与载板信息，未建立手头样片与论文 RTL 提交的对应关系。

## 证据位置

- D:/project/tools/tinyriscv-master/rtl/debug/jtag_driver.v 第 47 行。
- D:/project/RISCV-63300/三方测试/Repo_Fanglongrui/rtl/debug/jtag_driver.v 第 32 行。
- D:/project/RISCV-63300/三方测试/Repo_Fanglongrui/rtl/core/csr_reg.v 第 200 行。
- D:/project/RISCV-63300/_analysis/design_doc_full.txt 第 533 行。
- CY63300_I2C_BLACKBOX/V159_CPU_OLED_HELLO/runs/snapshot_20261111_154612_684305/openocd.log 第 15 行。
