# BNB 边界条目建立与 WRTAG 仿真

在本地 Repo_Fanglongrui 189fff578a44b61a328af08e32e60ac890b19a91 上，使用 Icarus Verilog 12 跑原版完整 SoC。测试台只有 ROM 程序和观测断言，CPU、RIB、PLM 和 bnbcache RTL 保持原版。未连接实物。

正常初始化链路经过 WRPLM、LDBNB、WRTAG。WRPLM 为一个合法静态对象分别写入 base 和 bound。LDBNB 从 PLM 读入对应 ID 的边界，写入 BNB 缓存，并把指针寄存器与条目关联。WRTAG 通过指令 rs1 字段读取 BNB 索引，通过 rd 字段选择标签写回目的。仓库旧测试将 rs1 写成 x0；bnbcache 对 x0 返回无效索引，因此该用例覆盖不到置位成功。

实测对象 ID=1，边界为 0x10000000–0x1000001F，写入 BNB 0 号条目并关联 x5。安全检查使能后，WRTAG 对 x5 的标签由 0 写为 0x8，再清为 0，x5 数据保持 0x10000000。原版 CPU 的 HAT 请求使能在全程保持为 0。该结论覆盖静态对象的元数据和标签链路，实际读写保护行为另测。

首轮沿用仓库旧 WRPLM 测试的 ID=5，本地 SoC 的 PLM 实际为 4 个字，只容纳两组边界，导致读回 0。改用范围内 ID=1 后，两项边界和标签写回均通过。首轮失败输出保存在 initial_out_of_range_case。

run.ps1 编译并运行本地测试。run.log 保存判据，bnb_static.vcd 保存波形。
