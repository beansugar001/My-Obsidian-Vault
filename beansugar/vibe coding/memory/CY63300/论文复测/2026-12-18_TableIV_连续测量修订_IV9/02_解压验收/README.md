# Table IV 修订版 IV9｜离线 RTL 复测
先交短测回传，再启动长测。Windows 64 位，建议解压到 D:\IV9 等短英文无空格目录，不放网盘同步目录。不接板，不需要 Vivado。
## 同学操作
1. 将 Python 3.10+、Icarus Verilog 12（iverilog、vvp）、xPack riscv-none-embed GCC 8.3（gcc、objdump、objcopy）加入 PATH。不要把 Vivado 自带的同名程序放在前面。
2. 在解压目录 cmd 中依次执行 CHECK.cmd、SMOKE.cmd。每步用 echo %ERRORLEVEL% 查看，须为 0。确认 out 最新 smoke_ 目录内 status.txt 为 smoke completed，检查 table_IV_serial.csv、table_IV_W8.csv、continuous.csv。执行 COLLECT.cmd 发回 RETURN_IV_smoke_*.zip。短测只核查流程。
3. 工具无误后 RUN.cmd，再 COLLECT.cmd，回传 RETURN_IV_run_*.zip。每次仅收 last 所指的运行。长测可能耗时多天，尤其是串行近满，先回传短测。运行期间可用另一窗口查看 out 内日志和逐轮 CSV，不要同时在同一目录启动两份任务。中途需要回传先等本轮写完，压缩时说明仍在进行。保留原始目录，避免睡眠。
4. 失败立即 COLLECT，附异常说明。仅同目录、同工具、同版本的中断任务可设置 set CY_RESUME=run_实际数字 再 RUN，保留备份，按日志和 ROM 哈希复用已运行的 vvp。续跑和全规模未做完整验收。主动新跑用 set CY_NEW_RUN=1。不要删掉失败行或挑最接近论文的一轮。
## 测量口径
论文 VI-B 第9–10页给出1000预热、100000操作、20轮、关闭UART、扣空循环，安全停顿单列。reference 下为作者公开文件，保留原样用于核查，不直接链接平台桩。对照 R7，本包只供 Icarus RTL。程序采用 RV32IM 手写汇编移植，指令编码见 gen.py。原 C 中 sink 的内存读写、取模与计数器整套读取没有逐条照搬，单项净周期与 C 循环开销不可混用。
- serial 为分配和释放逐槽搜索，参照 reference/mcu_memory_security.v SEARCH 等状态。W8 只改分配为每拍8项，释放仍串行。两组均为修复后的整核，非公开原核原样执行。访存运行一次共用结果，两个 CSV 不代表独立重复两次。
- BASE 采用12月13日历史 gen_base_freelist_init_asm 的裸机 RAM 单向链表思路，256槽、64字节槽距、表头0x2000ff00，内联弹出/压回，检查链头与后继。没有把作者 host malloc 或平台桩当作目标核基准。作者未提供可核对的四行原始 BASE，结果仅作本地对照。BASE无隔离队列。
- continuous.csv 为主连续试验。参照 instruction_latency.c 的 bench_alloc_free_pair，32字节、标签15，分配→异或指针→释放，轮内无复位，计量空循环相同。作者该函数没有显式预热，此处依据论文补预热。短测10+19对，RUN 每轮1000+100000对共20轮，一对含两条生命周期操作。固定存活0或245项，后者加8项隔离使253槽不可用，不能写成253个存活。BASE同数存活，不含隔离。net_pair单位为周期/对，包含异或；alloc_service/free_service 是每次冻结拍数加完成拍，绝不能代填净延迟。service_hist.csv 查看分布。
- table_IV.csv 等同 table_IV_serial.csv。前四项为独立固定布局诊断窗口，freepool连续8次、reuse先做9对再分配一次、nearfull连续占用前253项再分配一次、release首次分配后释放一次。每轮独立初始状态，RUN重复20轮，不能标成每行10万次。第5、10项按 TASK 限制保留未验证。第6至9项单对象或9对象轮询，模拟8项缓存；未命中按作者 C 预热1000圈即9000次访问，正式100000操作，20轮；短测10圈/19次。读写等权，SW为补充。不同规模禁止合并。
- rounds.csv 与 anchors.csv 中的净周期为 (gross-empty)/N。Extra 为同轮同场景防护减BASE。首轮示例看对应 .log 的 T4F20_RESULT 和 .dis。行级聚合见 stats、lifecycle_stats、coverage。异常与中断以 status 和日志为准，运行未完成时忽略中间表。
- 本地 0x7C3 只读映射参照 common/perf_counter.h，在 x31=3 前读到 x25、x31=4 后读到 x26，CSR 行前4项为程序起止、观察台起止，逐项相等才通过；空循环为 x31=1 到2。停顿取差值除 N，不扣空循环停顿。硬件事件按 freeze（生命周期未完成或回填等待）、trap_take、冲刷余拍优先互斥，普通流水线等待不计。冲刷2拍继承R7，异常未测。公开源码没有足以确认每个计数边界的实现，不能声称是作者原值。VCD 看 dut.freeze、finish_op、mc_stall、sec_stall_cnt 和 x31。
