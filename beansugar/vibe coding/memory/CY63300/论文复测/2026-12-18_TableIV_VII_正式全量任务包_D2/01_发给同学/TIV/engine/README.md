# D2 计量说明
仅按顶层说明运行。手动教程仅作观察。
## 测量口径
论文 VI-B 第9–10页给出1000预热、100000操作、20轮、关闭UART、扣空循环，安全停顿单列。reference 下为作者公开文件，保留原样用于核查，不直接链接平台桩。对照 R7，本包只供 Icarus RTL。程序采用 RV32IM 手写汇编移植，指令编码见 gen.py。原 C 中 sink 的内存读写、取模与计数器整套读取没有逐条照搬，单项净周期与 C 循环开销不可混用。
- serial 为分配和释放逐槽搜索，参照 reference/mcu_memory_security.v SEARCH 等状态。W8 只改分配为每拍8项，释放仍串行。两组均为修复后的整核，非公开原核原样执行。访存运行一次共用结果，两个 CSV 不代表独立重复两次。
- BASE 采用12月13日历史 gen_base_freelist_init_asm 的裸机 RAM 单向链表思路，256槽、64字节槽距、表头0x2000ff00，内联弹出/压回，检查链头与后继。没有把作者 host malloc 或平台桩当作目标核基准。作者未提供可核对的四行原始 BASE，结果仅作本地对照。BASE无隔离队列。
- continuous.csv 为主连续试验。参照 instruction_latency.c 的 bench_alloc_free_pair，32字节、标签15，分配→异或指针→释放，轮内无复位，计量空循环相同。作者该函数没有显式预热，此处依据论文补预热。短测10+19对，RUN 每轮1000+100000对共20轮，一对含两条生命周期操作。固定存活0或245项，后者加8项隔离使253槽不可用，不能写成253个存活。BASE同数存活，不含隔离。net_pair单位为周期/对，包含异或；alloc_service/free_service 是每次冻结拍数加完成拍，绝不能代填净延迟。service_hist.csv 查看分布。
- table_IV.csv 等同 table_IV_serial.csv。前四项为独立固定布局诊断窗口，freepool连续8次、reuse先做9对再分配一次、nearfull连续占用前253项再分配一次、release首次分配后释放一次。每轮独立初始状态，RUN重复20轮，不能标成每行10万次。第5、10项按 TASK 限制保留未验证。第6至9项单对象或9对象轮询，模拟8项缓存；未命中按作者 C 预热1000圈即9000次访问，正式100000操作，20轮；短测10圈/19次。读写等权，SW为补充。不同规模禁止合并。
- rounds.csv 与 anchors.csv 中的净周期为 (gross-empty)/N。Extra 为同轮同场景防护减BASE。首轮示例看对应 .log 的 T4F20_RESULT 和 .dis。行级聚合见 stats、lifecycle_stats、coverage。异常与中断以 status 和日志为准，运行未完成时忽略中间表。
- 本地 0x7C3 只读映射参照 common/perf_counter.h，在 x31=3 前读到 x25、x31=4 后读到 x26，CSR 行前4项为程序起止、观察台起止，逐项相等才通过；空循环为 x31=1 到2。停顿取差值除 N，不扣空循环停顿。硬件事件按 freeze（生命周期未完成或回填等待）、trap_take、冲刷余拍优先互斥，普通流水线等待不计。冲刷2拍继承R7，异常未测。公开源码没有足以确认每个计数边界的实现，不能声称是作者原值。VCD 看 dut.freeze、finish_op、mc_stall、sec_stall_cnt 和 x31。