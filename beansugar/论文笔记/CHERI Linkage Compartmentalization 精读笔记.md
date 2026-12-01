---
aliases:
  - CHERI Linkage Compartmentalization
  - Linkage-Based Compartmentalization
  - Gao CCS26
created: 2026-12-01
---

# Efficient Linkage-Based Compartmentalization on CHERI 精读笔记

> 论文：Efficient Linkage-Based Compartmentalization on CHERI
> 作者：Dapeng Gao, John Baldwin, Jessica Clarke, … , Simon W. Moore, Robert N. M. Watson（University of Cambridge / Arm / Google / Capabilities Limited 等）
> 会议：CCS '26（ACM SIGSAC Conference on Computer and Communications Security），The Hague
> DOI：https://doi.org/10.1145/3830454.3846528 ｜ arXiv:2609.36731
> 论文文件：[[Gao_CCS2026_CHERI_Linkage.pdf]]（原文件 `D:\论文\Gao_CCS2026_Efficient_Linkage_Based_Compartmentalization_on_CHERI.pdf`）
> 关键词：Memory Safety、CHERI、Compartmentalization、Dynamic Linking、Trampoline、CheriBSD

---

## Problem & Motivation

### Problem

- **现有 in-process compartmentalization 受限于硬件原语，protection domain 数量太少。** 基于 Intel MPK 的系统（ERIM、Hodor、Cerberus、Jenny、Endokernel）同时可用的 protection domain 最多只有 16 个；Donky 把 key 扩到 1024 个，但同一时刻只能用 4 个；HFI 每个活跃 sandbox 只能访问 10 个 region。对 Chromium 这种有几百个库的程序，这些数量根本不够把每个库都隔离开 [[Gao_CCS2026_CHERI_Linkage.pdf#page=13|p.13]]。
- **基于页/区域的保护是“静态分配”的，不适合 data-dependent sharing（按数据内容动态共享）。** 这类设计需要事先给内存区域分配保护属性，动态重新分配代价很高。作者举的例子：tcpdump 根据包内容把数据在 100+ 个 dissector 间路由，可能的 access-control 配置数 $\gg 2^{100}$，静态配置不可行 [[Gao_CCS2026_CHERI_Linkage.pdf#page=2|p.2]]。
- **软件方案（SFI、WebAssembly、Native Client、语言级方案）改造成本高。** 它们要么有不小的 bounds-check 开销，要么只支持粗粒度共享（例如无法直接共享 stack object），要么需要重写代码、改变代码生成方式、引入庞大的工具链依赖 [[Gao_CCS2026_CHERI_Linkage.pdf#page=2|p.2]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=13|p.13]]。
- **前人 CHERI compartmentalization 方案（libcheri）不够通用。** libcheri 是独立的 runtime，类似 OOP 的 class 式 sandbox，需要 trap 进内核切换，不支持通过 function pointer 跨 compartment 调用（因此无法处理 callback、C++ virtual function），也不支持 JIT、GC 等复杂语言特性 [[Gao_CCS2026_CHERI_Linkage.pdf#page=12|p.12]]。

**根本瓶颈（bottleneck）**：隔离单位的“数量 × 粒度 × 动态性”与“对现有代码/工具链的透明性”很难同时满足。

### Motivation

- **一句话核心贡献**：把 CheriBSD 已有的**动态链接（dynamic linking）**机制改造成隔离边界——每个共享库（甚至库内的 sub-library）就是一个 compartment，所有跨库调用都由 dynamic linker 生成的 **trampoline** 拦截并执行切换；而“谁能访问什么内存”则交给 CHERI capability 天然的指针级权限来管理。
- **切入点**：CHERI 已经让每个指针都携带 bounds + permissions，CheriABI 已经让整个 UNIX 用户态跑在 capability 之上。作者发现：**库边界本来就是代码中天然存在的模块边界，dynamic linker 本来就掌握所有跨库引用**，因此只需在链接层面加少量机制，就能“push-button”式地得到成百上千个 compartment。
- **解决的痛点**：大规模（500+ / 进程，10K+ / 系统）、细粒度、支持动态数据共享、几乎不需要改源码（数千个 C/C++ 程序中只有 V8 需改 <300 行）的进程内隔离 [[Gao_CCS2026_CHERI_Linkage.pdf#page=1|p.1]]。

![Figure 1: CHERI 支撑的保护栈，本文位于空间/时间内存安全之上、接口加固与策略审计之下](CHERI_Linkage_assets/fig1_protection_stack.png)

Figure 1 给出了作者对 CHERI 保护体系的定位：底层是 Safe Speculative Execution 与 Spatial Memory Safety，其上是 CheriABI 与 Heap Temporal Safety，**本文的 Linkage-Based Compartmentalization 处在中间层**，向上为 Logic/Interface Hardening 以及可扩展的策略构建与审计提供基础 [[Gao_CCS2026_CHERI_Linkage.pdf#page=2|p.2]]。

---

## 背景速览：CHERI Primer

理解本文必须先理解 CHERI capability 的几个性质 [[Gao_CCS2026_CHERI_Linkage.pdf#page=2|p.2]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=3|p.3]]：

![Figure 2: malloc 返回一个带 Load & Store 权限、bounds 为 16 字节的 capability；指针加 8 只改地址，不改 bounds 和权限](CHERI_Linkage_assets/fig2_capability.png)

- **Capability = 加强版指针**：64 位平台上为 128 bit，低 64 位是地址，高位编码 compressed bounds（类似浮点压缩，范围越宽舍入越大）和 permissions。
- **1-bit validity tag**：硬件为每个寄存器、每个 128-bit 对齐内存字维护一个 tag，区分“合法 capability”与普通数据，tag 随数据原子传播。
- **Monotonicity（单调性）**：任何指令序列都不能派生出比已有 capability 更大的 capability（bounds 和 permissions 只能缩小）。
- **Unforgeability（不可伪造）**：合法 capability 不能“凭空”产生，只能从其他合法 capability 派生。
- **Sentry（sealed entry capability）**：不可变、不可解引用的特殊 capability，只有通过间接跳转装入 PC 时才会被 unseal。CheriABI 中所有 function pointer 创建时就被 seal，jump-and-link 也会 seal 返回地址，所以间接跳转只能落到指定入口。sentry 还可以当作不透明句柄/不可伪造 token。

由此带来一个关键视角：**内存不再是一条可被整数寻址的线性地址空间，而是一张从寄存器出发、通过 capability 解引用链可达的 bounded region 图（graph）**。一个 compartment 能访问什么，等价于它从自己的寄存器出发在这张图上能走到什么——这正是后文 CheriTree 工具的理论基础。

---

## Core Contribution Deconstruction

### Overview

整体思想可以概括为：**“策略写在链接期，执行靠 CHERI capability + trampoline，运行时由一个小 TCB 维护调用/栈状态”**。

![Figure 3: Linkage-based compartmentalization 的流水线（build time / run time 两阶段）](CHERI_Linkage_assets/fig3_pipeline.png)

结合 Figure 3 理解两阶段 [[Gao_CCS2026_CHERI_Linkage.pdf#page=3|p.3]]：

1. **Build time**：源码照常编译为 relocatable objects，开发者可以额外给 static linker 一份 **compartmentalization policy**（JSON）。Static linker 根据 policy 把一个共享库切分成多个 **sub-library**，并依据 ACL 检查/收紧每个跨 compartment 符号引用的权限。
2. **Run time**：dynamic linker 按 policy 产生的 ELF section 布局和 dynamic relocation 加载、重定位二进制；对每个跨 compartment 的函数指针，**不直接给出函数地址，而是生成一段 trampoline 并返回指向 trampoline 的 sentry**。程序随后在“CHERI 内存安全 + compartmentalization TCB”双重保护下执行。

**默认情况下不需要任何 policy**：可执行文件与每个共享库各自成为一个 compartment（“push-button”）。有领域知识时再增量细化：(a) 用 **placement rules** 把库拆成 sub-library；(b) 用 **ACL** 授权跨 compartment 的符号引用 [[Gao_CCS2026_CHERI_Linkage.pdf#page=3|p.3]]。

运行时一次跨 compartment 调用的完整故事是：
调用者通过 GOT/PLT 拿到的“函数指针”其实是 trampoline 的 sentry → trampoline 的 **calling leg** 保存 callee-saved 寄存器到 trusted frame、清空非参数寄存器、更新 **Trusted Stack** 与 **Stack Lookup Table**、切换到 callee compartment 自己的栈 → 跳到真正的函数 → 函数返回到 trampoline 的 **returning leg** → 依据受保护的 TCB 状态恢复调用者栈与寄存器、清空非返回值寄存器 → 回到调用者。

这套机制共同提供四项 **ABI hygiene** 安全性质 [[Gao_CCS2026_CHERI_Linkage.pdf#page=4|p.4]]：

| 性质 | 含义 | 实现机制 |
| --- | --- | --- |
| Stack Safety | 不能访问其他 compartment 的栈帧，除非显式共享 | 每 compartment 每线程独立栈 + 参数区独立 capability（§4.3） |
| Register Integrity | callee 返回后 callee-saved 寄存器恢复原值 | trampoline 保存/恢复到 trusted frame（§4.4） |
| Register Confidentiality | 非参数/非返回值寄存器被清零 | 基于双方函数签名生成清零指令（§4.4） |
| Control Flow Integrity | 控制流 well-bracketed，callee 不能藏起返回指针以后滥用 | 所有 returning leg 只依赖 TCB 状态（§4.5） |

此外，系统还要与 POSIX 正交共存：线程不绑定 compartment（compartment 只与代码相关）、system call 只能通过 C runtime wrapper 发出并受 ACL 管控、signal 触发从被中断 compartment 到 handler compartment 的切换 [[Gao_CCS2026_CHERI_Linkage.pdf#page=4|p.4]]。

兼容性设计上，作者刻意保证：带 policy 构建的程序可以不开隔离运行；不带 policy 的程序也能以默认 per-library compartment 运行；除了可选指定 policy，不需要额外编译选项。好处是同一份二进制和共享库可同时服务于隔离/非隔离进程，调试也更容易（同一个 binary 关掉隔离就能对比）[[Gao_CCS2026_CHERI_Linkage.pdf#page=4|p.4]]。

信任模型（Threat Model）：TCB 包括 OS kernel、dynamic linker、C/C++ runtime、threading library 以及少数高特权 libc 函数；攻击者可利用应用代码漏洞或通过 supply-chain 植入后门；**编译工具链被信任**（产出格式正确、忠实执行 policy 的 ELF）；硬件符合 CHERI ISA 规范；微架构侧信道与物理攻击不在范围内 [[Gao_CCS2026_CHERI_Linkage.pdf#page=3|p.3]]。整个 compartmentalization runtime 新增到 CheriBSD 的代码不到 2500 行 [[Gao_CCS2026_CHERI_Linkage.pdf#page=4|p.4]]。

下面按论文 Section 3–4 的顺序逐模块讲解。

---

### 1. Compartmentalization Policy：Placement Rules + ACL（§3.1, §4.1）

#### 1.1 Placement Rules：把一个库切成多个 sub-library

**直觉**：假设库 A 只用 I/O 写一个日志文件。与其给整个 A 完整 I/O 权限，不如把写日志的函数挪到另一个 compartment B，只向 A 暴露这些函数；这样 A 被攻破后最多只能破坏那个日志文件 [[Gao_CCS2026_CHERI_Linkage.pdf#page=3|p.3]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=4|p.4]]。

手动拆库会严重干扰构建系统和包分发，所以作者让 toolchain 在**同一个 .so 文件里产出多个 sub-library**。规则只描述两件事：sub-library 名称、属于它的符号。例如把加密库拆成 crypto 与 io：

```json
{"compartments": {
  "crypto": {"symbols": ["encrypt", "decrypt"]},
  "io": {"symbols": ["read", "write"]}}}
```

![Figure 4: (a) 库的两个源文件；(b) 常规链接把所有 .text 合并；(c) 使用 placement rules 后，按函数粒度重组为 .text.io / .text.crypto 两组 sub-library，各自带独立 .data 与 .got](CHERI_Linkage_assets/fig4_placement_rules.png)

对照 Figure 4：常规链接（b）把 Object A、B 的 `.text` 合并成一个 `.text`；使用 placement rules（c）后，`read`/`write` 进入 `.text.io`，`encrypt`/`decrypt` 进入 `.text.crypto`，每个 sub-library 有自己的 `.data.*` 和 `.got.*`，但整体构建流程不变 [[Gao_CCS2026_CHERI_Linkage.pdf#page=3|p.3]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=4|p.4]]。

**Static linker 如何实现（§4.1.1）** [[Gao_CCS2026_CHERI_Linkage.pdf#page=4|p.4]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=5|p.5]]：

- **强制 `-ffunction-sections`**：编译器默认把一个 object 中的所有函数放在同一个 input section，无法按函数分配；因此始终开启该选项，让每个函数独占一个 input section，linker 就能满足任意 placement 规则。
- **Creating Sub-libraries**：先把规则显式提到的 input section 分配到对应 sub-library，为每个 sub-library 生成独立的 GOT、PLT 等 synthetic section；只有同一 sub-library 的 input section 才可以合并。符号表、非 PLT relocation 表等由所有 sub-library 共享，以减少对 dynamic linker 和 debugger 的改动。
- **Assigning Anonymous Objects**：匿名字符串、jump table 等只读常量通过 PC-relative 方式访问，必须落在使用它们的代码的 PC bounds 内，因此 linker 自动把它们分到相应 sub-library（既是正确性要求，也免去在规则里给匿名对象命名）。
- **Implicitly Assigning Sections（图算法）**：每个 static relocation 在“被修补位置所在 section”和“目标符号所在 section”之间连一条边，形成若干连通分量。若某个连通分量中已分配的 section 都属于同一个 sub-library，则该分量中未分配的 section 也归入它；剩余的全部放入默认的 catch-all sub-library。

> 举例理解图算法：若 `helper()` 只被 `encrypt()` 调用，它们之间有 relocation 边，`encrypt` 已被分到 crypto，于是 `helper` 自动归入 crypto；若某函数同时连到 io 和 crypto 的函数，则无法唯一确定，落入 catch-all。

#### 1.2 ACL：哪些 sub-library 可以引用哪些符号、以什么权限

每条 ACL 包括 [[Gao_CCS2026_CHERI_Linkage.pdf#page=4|p.4]]：

- **Subject**：glob 字符串，匹配一个或多个 sub-library；
- **Object**：glob 字符串集合，匹配被允许引用的符号；
- **Permissions**：{Read, Write, Execute} 的子集。

**执行方式（§4.1.2）**：static linker 对每个 static relocation 查 ACL——不允许就直接报 **link-time error**；允许且结果是 capability（比如 GOT 项）时，按 ACL 收紧该 capability 的权限。例如 A 引用 B 中一个**可写**全局变量，但 ACL 只给了 Read，则 A 拿到的是一个**只读** capability [[Gao_CCS2026_CHERI_Linkage.pdf#page=5|p.5]]。

> 关键洞察：ACL 只需约束**全局符号**（code 与 global data）。stack/heap/JIT 对象的 capability 由 CheriABI 在运行时动态传递和约束，因此天然支持“分配时不知道最终接收方”的 data-dependent sharing——这正是 MPK 类方案难以做到的 [[Gao_CCS2026_CHERI_Linkage.pdf#page=8|p.8]]。

#### 1.3 Isolating Sub-libraries：把 PC bounds 收窄到 sub-library（§4.1.3）

CheriABI 原本已经做到“库级”隔离：dynamic linker 把每个 code pointer 的 bounds 限制为其所属共享库的内存映像，因此库内可以 direct branch，但无法用 PC-relative 寻址跳进其他库。本文把这个粒度降到 sub-library，做了三件事 [[Gao_CCS2026_CHERI_Linkage.pdf#page=5|p.5]]：

1. Static linker 在 sub-library 之间插入 **padding**，保证经过 bounds 压缩舍入后，各 sub-library 的 capability bounds 互不重叠；
2. Dynamic linker 把所有 code pointer 的 bounds 收窄到**所属 sub-library**，而不是整个共享库；
3. 对同一 object 内跨 sub-library 调用的 non-preemptible 函数，static linker 不再生成 direct PC-relative branch，而是生成 **PLT stub + PLTGOT 项**（因为 PC bounds 变窄后，direct branch 根本到不了别的 sub-library）。这些新 PLTGOT 项不走 lazy binding，而是用 relative relocation 初始化。

---

### 2. Trampoline：跨 compartment 调用的唯一通道（§4.2）

![Figure 5: Trampoline 介于 Caller 与 Callee 之间，由 Dynamic Linker 生成，并负责更新 Stack Lookup Table 与 Trusted Stack](CHERI_Linkage_assets/fig5_trampoline.png)

**机制** [[Gao_CCS2026_CHERI_Linkage.pdf#page=5|p.5]]：经过 §4.1 的改造，一个 compartment 调用另一个 compartment 只能通过 dynamic linker 初始化的函数指针。dynamic linker 在处理 relocation 或 lazy binding、要创建指向函数 $F$ 的指针时，会生成一段 TCB 代码 $T_F$（trampoline），返回**指向 $T_F$ 的 sentry** 而不是 $F$。此后每次引用 $F$ 都返回同一个 sentry，从而保证“指向同一函数的指针比较相等”这一 C 语义。

- 每个 trampoline 约 100 条指令，前面是一个 **data header**（存放指向 callee 的指针）。
- 指令分为 **calling leg** 和 **returning leg**。$T_F$ 与 $F$ 使用相同的调用约定；calling leg 通过 jump-and-link 跳到 $F$，并把 link register 指向 returning leg，于是 $F$ 返回时自然回到 trampoline。
- **Fast path**：calling leg 默认会检查 callee 是否与 caller 属于同一 compartment，若是，直接 tail-call，省去完整切换。这在 C++ virtual function 大量自调用的场景（gRPC）中极其重要。
- 优化（脚注 4）：若一个函数指针确定 (a) 从不用于跨 compartment 调用且 (b) 从不被客户代码拿来比较，则无需包 trampoline，比如 compartment 绑定到自己定义且运行时未被 preempt 的 preemptible 函数，指针只存在 PLTGOT 中 [[Gao_CCS2026_CHERI_Linkage.pdf#page=5|p.5]]。

**Trampoline 放在 W+X 页上为什么安全？**

![Figure 6: Trampoline 周围的 capability 图——PCC 覆盖 .plt.got 和 .text，PLTGOT 项指向 trampoline，trampoline 的 data header 再指向 callee code；粉色表示 Read & Execute 权限](CHERI_Linkage_assets/fig6_trampoline_capgraph.png)

Trampoline 随符号解析连续布置在 dynamic linker 映射的**可写且可执行**页上。通常 W+X 页是大忌，但作者论证在 CHERI + PTE 双重保护下风险很小，对应 Figure 6 [[Gao_CCS2026_CHERI_Linkage.pdf#page=5|p.5]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=6|p.6]]：

- 寄存器里的 **PCC**（Program Counter Capability）覆盖 PLTGOT 与 `.text`，权限是 Read & Execute；但 PLTGOT 所在页没有 execute PTE 权限，MMU 仍会阻止执行它。
- PLTGOT 项指向的是 trampoline，该 capability 只有 Read & Execute，**没有 Write**，因此尽管页面可写，客户代码也无法用它修改 trampoline。
- Trampoline 的 data header 没有任何**体系结构**机制阻止被执行；作者靠精心设计保证：只要暴露给客户代码的只有“指向入口的 sentry”和“指向 returning leg 的返回指针”，data header 就永远不会被执行。

**编译器改动**：对同 compartment 内 non-preemptible 函数取地址时，编译器原本可能直接从 PC 派生函数指针，这样的指针不经过 trampoline，被其他 compartment 调用时就会绕过切换。因此编译器被修改为**永远不从 PC 派生函数指针，而总是从 GOT 加载** [[Gao_CCS2026_CHERI_Linkage.pdf#page=6|p.6]]。

---

### 3. Stack-Frame Isolation：分栈 + Trusted Stack + Stack Lookup Table（§4.3）

**目标**：在没有程序员显式授权的情况下，防止任何 compartment 读（包括含 stale pointer 的已释放栈帧）或写其他 compartment 的栈帧 [[Gao_CCS2026_CHERI_Linkage.pdf#page=6|p.6]]。

**做法**：为**每个线程上的每个 compartment**分配一个独立栈，并在 compartment 切换时切换执行栈。对客户代码来说这一切应当透明——它仍然认为自己运行在 C abstract machine 的单一栈模型上——这意味着必须能从分裂的多个栈中**重建出一个连续的抽象栈（contiguous abstract stack）**。为此 TCB 为每个线程维护两种数据结构：

- **Stack Lookup Table**：对每个 compartment，记录它在最近一次进入/离开时的栈顶；
- **Trusted Stack**：记录一串 **trusted frame**，对应到目前为止的跨 compartment 调用链；每个 frame 记录调用方 compartment 在**上一次**切换时的栈顶。

从 X 调用 Y 时，trampoline 执行 [[Gao_CCS2026_CHERI_Linkage.pdf#page=6|p.6]]：

1. 为“X to Y”push 一个新的 trusted frame；
2. 把 Stack Lookup Table 中 X 的项复制到该 trusted frame；
3. 把该项更新为 X 当前的栈顶。

然后把 Stack Lookup Table 中 Y 的项装入作为执行栈，完成切换。从 Y 返回 X 时，returning leg 逆序执行上述步骤，执行栈也恢复为 X 的。

![Figure 7: quz 发起 bar、bax、foo、qux、baz 一串跨/同 compartment 调用后，各 compartment 的实际栈、Trusted Stack、Stack Lookup Table 与左侧“连续抽象栈”的对应关系](CHERI_Linkage_assets/fig7_split_stacks.png)

**用 Figure 7 走一遍例子**（A=红，B=蓝，C=绿，TCB=黄）：

| 调用 | 是否跨 compartment | 栈上发生什么 |
| --- | --- | --- |
| `quz`(A) → `bar`(B) | 是 | push trusted frame “A to B”；`bar` 帧压在 B's Stack |
| `bar` → `bax`(B) | 否 | 普通调用，`bax` 帧继续压在 B's Stack |
| `bax` → `foo`(C) | 是 | push “B to C”；`foo` 在 C's Stack |
| `foo` → `qux`(A) | 是 | push “C to A”；`qux` 回到 A's Stack，压在 `quz` 上方 |
| `qux` → `baz`(B) | 是 | push “A to B”；`baz` 压在 B's Stack 的 `bax` 上方 |

结果：A's Stack = {quz, qux}，B's Stack = {bar, bax, baz}，C's Stack = {foo}，Trusted Stack = {A to B, B to C, C to A, A to B}。左侧的连续抽象栈就是“普通调用帧 + 在 compartment 边界插入的 TCB trusted frame”交错排列的结果。注意 B 的栈上 `bax` 与 `baz` 相邻，但中间逻辑上隔着 C 和 A 的帧——这就是为什么需要 Trusted Stack 来恢复正确的调用上下文。

**如何保护 TCB 数据结构本身**——两个平台用不同的体系结构特性 [[Gao_CCS2026_CHERI_Linkage.pdf#page=6|p.6]]：

- **Morello**：利用其 ISA 的 **Executive / Restricted** 模式。trampoline 运行在 Executive 模式，可访问额外的 stack pointer 与 thread pointer 寄存器；compartment 代码运行在 Restricted 模式，无法访问这些寄存器。
- **RISC-V**：新增 **UTIDC** CSR，用户态可读、仅内核可写。在进程/线程创建时写入一个 sealed capability，只有 trampoline 与 TCB 有能力 unseal 它，从而提供同等保护。

**ABI 改动（栈上参数）**：旧 CheriABI 中放不进参数寄存器的固定参数溢出到栈上，由 callee 直接伸手读调用者帧——分栈后这不再可行。因此改为：**调用者显式传递一个只覆盖溢出参数区的 bounded capability**（无论固定参数还是 variadic 参数），callee 相对该 capability 访问参数，而不是相对 stack pointer [[Gao_CCS2026_CHERI_Linkage.pdf#page=6|p.6]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=7|p.7]]。

---

### 4. Register Integrity & Confidentiality（§4.4）

**Integrity**：calling leg 把所有 callee-saved 寄存器保存在它 push 的 trusted frame 里，returning leg pop 并恢复。恶意 callee 即使改乱这些寄存器也无济于事 [[Gao_CCS2026_CHERI_Linkage.pdf#page=7|p.7]]。

**Confidentiality**：编译器与 static linker 合作生成一个新的 ELF section，编码每个全局函数的**签名**——哪些寄存器用于参数、哪些用于返回值。dynamic linker 生成 trampoline 时据此精确地在 calling leg 清空**非参数寄存器**、在 returning leg 清空**非返回值寄存器**。

**为什么签名要考虑调用双方？** 例子：

- Compartment A 定义 `int foo(int, void *);`
- Compartment B 声明 `int foo(int);`

若只看 A 的签名，trampoline 会保留两个参数寄存器不清零；而 B 以为 `foo` 只有一个参数，第二个寄存器里残留的内容就会**在 B 不知情的情况下泄露给 A**。因此动态符号表引用到的每个函数，无论是否在本库定义，都要输出签名，以便检测双方不一致 [[Gao_CCS2026_CHERI_Linkage.pdf#page=7|p.7]]。

但“要求双方完全一致”与现有实践冲突，比如 POSIX signal handler 允许两种类型：

1. `void (*)(int)`
2. `void (*)(int, siginfo_t *, void *)`

有些 OS 总是按类型 2 调用 handler（严格说是 UB，但在任何合理 ABI 下都能工作）。因此规则是：**caller 可以声明比 callee 更多的参数寄存器，但不能声明更多的返回值寄存器**——多给参数只会多传 caller 自己愿意给的东西，而多读返回值寄存器则可能读到 callee 的残留数据。

---

### 5. Well-Bracketed Control Flow（§4.5）

所有 trampoline 的 returning leg **代码完全相同、可互换**，且只依赖 Stack Lookup Table 和 Trusted Stack 中受保护的数据来恢复调用者状态。因此无论 callee 返回到哪一个 returning leg，恢复出来的都是 Trusted Stack 栈顶记录的那个调用者——callee 即使偷偷保存了一个返回指针、以后再用，也无法“意外地”进入某个 compartment，控制流始终是 well-bracketed 的 [[Gao_CCS2026_CHERI_Linkage.pdf#page=7|p.7]]。

---

### 6. Tail-Calls（§4.6）

**问题**：X 中的 `foo` 调用 Y，Y 再 tail-call Z 中的 `bar`。朴素实现会在抽象栈上留下两个背靠背的 trusted frame “X to Y”和“Y to Z”。理想情况应合并为一个“X to Z”，好像 `foo` 直接调用了 `bar`；否则一个持续进行跨 compartment tail-call 的程序会让 Trusted Stack 溢出，而它不开隔离时根本不会栈溢出 [[Gao_CCS2026_CHERI_Linkage.pdf#page=7|p.7]]。

**解法**：calling leg 检测“返回地址是否指向 push 了栈顶 trusted frame 的那个 trampoline 的 returning leg”。若是，说明这是一次跨 compartment tail-call，不再 push 新 frame，而是**原地修改栈顶 trusted frame 的 callee compartment 身份**，栈空间保持恒定。（在 tcpdump 的 GDB 栈回溯中看不到 TCP dissector compartment，正是因为 `tcp_print` tail-call 了 `http_print`，栈顶 frame 被覆盖 [[Gao_CCS2026_CHERI_Linkage.pdf#page=9|p.9]]。）

---

### 7. setjmp/longjmp 与 C++ Exceptions（§4.7）

`setjmp`/`longjmp` 破坏 well-bracketed 控制流，但现实代码中普遍存在，必须支持。在本模型中，`longjmp` 的语义自然扩展为**强行展开连续抽象栈**，销毁其间所有调用帧和 trusted frame。TCB 暴露两个特权 API（论文中的名字是为可读性改写的）[[Gao_CCS2026_CHERI_Linkage.pdf#page=7|p.7]]：

- `GetTopTrustedFrame()`：返回指向栈顶 trusted frame 的 capability；
- `UnwindTrustedStack(tf)`：反复 pop trusted frame 直到 `tf`，每次像 returning leg 一样更新 Stack Lookup Table。

`setjmp` 调用 `GetTopTrustedFrame` 并把结果存入 jump buffer；`longjmp` 再用它调用 `UnwindTrustedStack`，逆着一串 compartment 切换回到当初调用 `setjmp` 的位置。

C++ 异常需要从 throw 点逐帧走到 catch 点，TCB 再提供：

- `IsTrampoline(pc, tf)`：判断 `pc` 是否指向 push 了 `tf` 的 trampoline 的 returning leg；
- `GetNextTrustedFrame(tf)`：返回 `tf` 的父 trusted frame 的地址与内容。

![Algorithm 1: C++ 异常处理的栈遍历，第 4–5 行为新增代码](CHERI_Linkage_assets/alg1_exception_walk.png)

Algorithm 1 中只有第 4、5 行是新增的：C++ runtime 每走一帧就调用 `IsTrampoline`，若下一帧属于另一个 compartment（被 trampoline 隔开），就用 `GetNextTrustedFrame` 获取那一帧的地址和机器状态；最后调用 `UnwindTrustedStack` 展开抽象栈并跳到 handler [[Gao_CCS2026_CHERI_Linkage.pdf#page=7|p.7]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=8|p.8]]。

**ABI 改动（code pointer relocation）**：exception handler 的指针是函数内部的“恢复点”，不应被包进 trampoline。旧 CheriABI 中 dynamic linker 无法区分它与普通函数指针。解决方法是引入区分 **“code pointer”** 与普通 function pointer 的 static relocation（由编译器、汇编器生成），并通过不同的 dynamic relocation 传递给 dynamic linker。同一机制也用来支持 GNU C 的 computed goto，以及后文 V8 的 built-in blob [[Gao_CCS2026_CHERI_Linkage.pdf#page=8|p.8]]。

---

### 8. System Calls（§4.8）

绝大多数程序通过 C runtime 的 wrapper 发起系统调用，wrapper 内部用 trap 指令进内核。本模型把这变成**唯一合法途径**：TCB 给所有指向这些 wrapper 的函数指针打上一个不可伪造的 **user-defined permission bit**；内核收到系统调用时先检查用户态 PCC 上是否有该 bit，没有就报错。wrapper 符号本身仍受 ACL 管控——于是“能否调用某个 syscall”被统一为“能否引用某个函数符号”的 ACL 问题 [[Gao_CCS2026_CHERI_Linkage.pdf#page=8|p.8]]。

---

### 9. Signals（§4.9）

内核通过调用 signal handler 的函数指针投递信号，而函数指针被包了 trampoline，因此通常会引发从被中断 compartment 到 handler compartment 的切换。问题在于：如果中断发生在 TCB 的**临界区**（例如 trampoline 执行到一半，Trusted Stack 与 Stack Lookup Table 暂时与机器状态不一致），直接切换就会出错。因此 TCB 为所有信号注册一个**集中式 handler**，并拦截所有 `sigaction` 调用（类似 pthread 的做法）；该 handler 先完成被中断临界区的工作，再把信号分派给真正的 handler。每个临界区都被精心设计为可重入，实在不行就屏蔽所有信号 [[Gao_CCS2026_CHERI_Linkage.pdf#page=8|p.8]]。

---

### 10. Security Analysis 小结（§6）

论文把安全性分为“CheriABI 基线已提供”和“本文新增”两部分 [[Gao_CCS2026_CHERI_Linkage.pdf#page=8|p.8]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=9|p.9]]：

- **基线（CheriABI）**：Spatial Memory Safety（权限由 capability 传递，猜地址无用）；Temporal Memory Safety（释放/unmap 后撤销 capability，跨 compartment 委托的 capability 也一样；卸载库或回收 JIT 映射同样撤销）；Control-Flow Safety（code pointer bounds 限于目标 compartment，sentry 只能跳到指定入口，因此攻陷的 compartment 只能在**自身内部**复用 JOP gadget，无法把 gadget 链延伸到其他 compartment）。
- **本文新增**：Compartmentalization Policy Enforcement；Mediation of Compartment Transitions（函数引用必经 GOT + trampoline、syscall 只能走 wrapper、signal 先到集中 handler）——阻止“用函数指针绕过切换”“直接 trap 绕过策略”“在切换中途打断”三类攻击；以及 Stack Safety、Register Integrity/Confidentiality、Control Flow Integrity。

---

## Experiments & SOTA Comparison

### Experimental Setup

![Table 1: 评估使用的 4 个 CHERI 平台](CHERI_Linkage_assets/table1_platforms.png)

- **平台**：Arm Morello（ASIC，Armv8-A，超标量乱序，研究设计）、Cambridge Toooba（FPGA，RISC-V，超标量乱序）、Codasip X730（FPGA，RISC-V，双发射 9 级流水，**首个商用 CHERI RISC-V 应用核**）、CapLtd CVA6-CHERI（FPGA，RISC-V，双发射 6 级，开源）[[Gao_CCS2026_CHERI_Linkage.pdf#page=9|p.9]]。
- **软件环境**：CheriBSD 非 debug 构建，默认开启 global heap temporal safety（gRPC 实验除外）；Morello 上使用 Benchmark ABI 绕开微架构怪癖、模拟理想实现性能。
- **任务**：案例研究（tcpdump、Chromium/V8）+ micro-benchmark（单次跨库调用）+ macro-benchmark（FFmpeg/libdav1d、SPDK、gRPC）。
- **指标**：compartment 数量、可达内存、切换次数、CPU cycles、retired instructions/branches、memory access、吞吐量（GiB/s、IOPS、Msg/s）、V8 测试通过率。
- **对比基线**：同一程序**关闭 compartmentalization**。论文**未**与 MPK/SFI 等其他系统做直接性能对比，与它们的比较主要体现在 Related Work 中的能力/可扩展性论证上。

### Case Study 1：tcpdump——sub-library、调试与 CheriTree

**策略**：tcpdump 的 dissector 原本在内部库 `libnetdissect` 中，作者先把它改为共享库，再用生成的 + 手写的 policy 进一步拆分：每个 `print-<proto>.c` 一个 compartment；NFS、SMB 辅助函数和签名校验各自独立；`txtproto_print` 等工具函数进入 catch-all 的 `netdissect` compartment。手写 policy 只有几行（按文件匹配）[[Gao_CCS2026_CHERI_Linkage.pdf#page=9|p.9]]：

```json
{"compartments": {
  "print-nfs": {"files": ["parsenfsfh.*o"]},
  "print-smb": {"files": ["smbutil.*o"]},
  "signature": {"files": ["signature.*o"]}}}
```

这些几小时完成的构建改动把 tcpdump 从 **11 个 compartment 扩展到 180 个**。

**调试**：ABI 改动很小，GDB 可以扩展为 compartment-aware。

![Figure 8: 扩展版 GDB 打印的 tcpdump 栈回溯，彩色行是记录 compartment 切换的 trusted frame](CHERI_Linkage_assets/fig8_gdb_trace.png)

Figure 8 中，黑色是普通调用帧，彩色行如 `<print-ip> -> <print-http>` 就是 trusted frame，正好反映 Ethernet → IP → (TCP) → HTTP 的协议层级；TCP 那一层不见了是因为 §4.6 的 tail-call 合并 [[Gao_CCS2026_CHERI_Linkage.pdf#page=9|p.9]]。

**CheriTree：可达内存可视化**。Policy 定义了边界，但要验证安全收益，需要了解运行时 capability 传播后每个 compartment 的权限如何演变。CheriTree 在任意执行点遍历 capability graph，把可达内存画成地址空间“光谱”上的区间，颜色是覆盖该区间的所有 capability 权限的并集。由于合法 capability 可以通过 tag 精确识别、bounds 支持穷举图搜索，这种遍历是**精确的** [[Gao_CCS2026_CHERI_Linkage.pdf#page=9|p.9]]。

![Figure 9: http_print 可达内存，上行为 sealing jmp_buf 之前，下行为之后；斜线表示仅被 sealed capability 覆盖，青色表示只能通过 trampoline 调用/返回到达](CHERI_Linkage_assets/fig9_cheritree.png)

在 `http_print` 处做快照的结果 [[Gao_CCS2026_CHERI_Linkage.pdf#page=10|p.10]]：

| 配置 | 可达内存 | 其中可读写 |
| --- | --- | --- |
| 无 policy（库级 compartment） | 8.37 MB | 4.78 MB |
| 有 policy（180 个 compartment） | 814 KB | 408 KB |
| 有 policy + seal `jmp_buf` | 527 KB | 150 KB |

Figure 9 上行中，除 `print-http` 自身及其栈外，可达的有 dynamic linker（`ld-elf`，由 sentry 把关）和调用者 `print-ip`（由 trampoline 把关），这符合预期。**意外发现**：`print-ether` 和 catch-all `netdissect` 的整个栈也可达。用 GDB 检查后发现原因是一个通过函数参数可达的 `jmp_buf`；由于该参数只被当作不透明指针使用，简单重构把它 seal 成 sentry（不可解引用）后，这两个缺口以及其他几个都被关闭（下行）。**这个案例很好地说明了 CheriTree 作为“策略审计工具”的价值**：它能发现开发者凭直觉想不到的权限泄漏路径。

**性能**：Morello 上以最高详细度打印含 100K 个各种协议包的捕获文件。无 policy 时平均每包 384 次切换；有 policy 时 180 个 compartment 中只有 34 个被进入过，每包 659 次切换（+71.6%），CPU cycles 从 2.84B 增至 3.79B（**+33.3%**）[[Gao_CCS2026_CHERI_Linkage.pdf#page=10|p.10]]。

### Case Study 2：Chromium 与 V8——托管语言运行时

基于已有的 Chromium CheriABI/Morello 研究移植（47M LoC），适配重点在 V8（含多个 JIT 编译器和 GC），**改动不到 300 行，占 V8 约 2M LoC 的 <0.015%** [[Gao_CCS2026_CHERI_Linkage.pdf#page=10|p.10]]。

**Garbage Collection**：V8 的部分 GC 会周期性扫描 callee-saved 寄存器和栈来标记存活对象。分栈之后，原来“从栈底扫到栈顶”的单一循环不再成立。

![Algorithm 2/3: 原始 V8 栈扫描循环 vs. 适配后按 trusted frame 遍历各 compartment 栈的循环](CHERI_Linkage_assets/alg2_3_v8_gc.png)

对比两个算法：Algorithm 2 先把 callee-saved 寄存器压栈，再从 `GetStackBegin()` 到 `GetStackEnd()` 以 16 字节步长访问；Algorithm 3 则复用 §4.7 的 API，从 `GetTopTrustedFrame()` 出发，对每个 trusted frame 扫描其对应的那段栈 `[f.stack_begin, f.stack_end)` 并访问其中保存的 callee-saved 寄存器，再用 `GetNextTrustedFrame` 跳到下一段，直到 `null`。这样就能遍历分散在多个 compartment 中的不连续栈 [[Gao_CCS2026_CHERI_Linkage.pdf#page=10|p.10]]。

**Built-Ins**：V8 构建系统把 JavaScript 内建函数从 DSL 预编译成本地代码片段，打包成一个汇编 blob 嵌入可执行段，运行时被当作**数据**来做类似动态链接的事。为避免指向该 blob 的指针被当作函数指针包进 trampoline（那样就无法作为数据指针使用），改用 §4.7 引入的 “code pointer” relocation。

**结果**：Chromium 的 component build（大多数依赖库不静态链接）在无 policy 情况下得到 **536 个运行时 compartment**；V8 约 115K 个测试（大量涉及 GC 与 JIT）的通过率约 98%（±0.5%，来自测试不确定性），**与基线相同** [[Gao_CCS2026_CHERI_Linkage.pdf#page=10|p.10]]。

### Micro-benchmark：单次跨 compartment 调用开销（§7.3）

实验大量调用另一个库中立即返回的函数：开启隔离时经过 PLT + trampoline，关闭时只经过 PLT；计数器总值除以调用次数得到单次开销（即 **best-case** 的纯切换开销）[[Gao_CCS2026_CHERI_Linkage.pdf#page=10|p.10]]。

![Figure 10: 跨库函数调用的指令类型分解，(a) Morello 上指令数从 14 增至 86（6.14×），(b) CVA6 上增至 10.17×](CHERI_Linkage_assets/fig10_instr_breakdown.png)

![Table 2: 不同处理器上单次跨库调用的 cycle 数](CHERI_Linkage_assets/table2_cycles.png)

| 处理器 | ISA | OoO | 关闭 (cycles) | 开启 (cycles) | 开销 |
| --- | --- | --- | ---: | ---: | ---: |
| Morello | Armv8-A | Yes | 10 | 60 | 6.0× |
| Toooba | RISC-V | Yes | 8 | 96 | 12.0× |
| X730 | RISC-V | No | 10 | 121 | 12.1× |
| CVA6 | RISC-V | No | 20 | 155 | 7.8× |

解读 [[Gao_CCS2026_CHERI_Linkage.pdf#page=11|p.11]]：

- Armv8-A 的**条件指令**使 trampoline 需要的分支指令比 RISC-V 少（Figure 10 中 Morello 开启后仅 6 条分支）。
- **微架构影响显著**：乱序处理器无论是否开启隔离都消耗更少 cycle；顺序处理器中，商用 X730 绝对值优于优化较少的 CVA6，但 CVA6 的基线更差，所以**相对**开销反而更低。
- 单次切换几十到一百多个 cycle，相对一个空函数调用是数倍到 12 倍，但这只是最坏的纯切换开销；真实负载中的影响要看切换频率（见下面的宏基准）。

### Macro-benchmark 1：FFmpeg / libdav1d 解码（§7.4）

媒体编解码器广泛部署且极易受恶意输入攻击。在 Morello 上用 FFmpeg 把三种分辨率的 10 秒 AV1 视频各解码 5 次，隔离 `libdav1d` [[Gao_CCS2026_CHERI_Linkage.pdf#page=11|p.11]]：

![Table 3: 解码 10 秒视频的相对开销](CHERI_Linkage_assets/table3_ffmpeg.png)

即使多达 **1.15M 次切换**，CPU cycles 开销也只有 **0.29%–0.92%**；分辨率越高，单次切换之间的计算量越大，相对开销越小。

### Macro-benchmark 2：SPDK（§7.5）

SPDK 是广泛用于企业存储与云原生的用户态存储栈，依赖 DPDK 等，总计 4M+ 行代码、200+ 个库——这些库本为功能划分而非安全边界，但很适合压测性能。SPDK 22.11 被修改为不依赖 DPDK 连续内存内核驱动（性能等价）；在 Morello 上用 fio 3.41 + SPDK 插件对 RAM disk 做不同请求大小的随机读 [[Gao_CCS2026_CHERI_Linkage.pdf#page=11|p.11]]。

- 配置 (1) **coalescing**：SPDK 和 DPDK 库分别合并为 2 个 compartment，共 28 个运行时 compartment；
- 配置 (2) **不合并**：每个库独立，共 78 个。

![Figure 11: SPDK 吞吐量与相对吞吐量随请求大小的变化](CHERI_Linkage_assets/fig11_spdk.png)

| 场景 | w/ Coalescing | w/o Coalescing |
| --- | ---: | ---: |
| 4 KB 请求吞吐量下降 | 1.9% | 13% |
| 最坏情况（每次只传 1 字节，基线 1209K IOPS）下降 | 4.4% | 26% |

请求越大，影响越小。这里用到了 §3.2 提到的 **“mutually trusting” compartment 合并**原型特性：把一组相互信任的 compartment 合并、尽可能省去它们之间的切换，用安全粒度换性能。

### Macro-benchmark 3：gRPC（§7.6）

gRPC 1.54.2 的 QPS benchmark，server 与 client 绑在同一 cluster 的不同核上，通过 loopback 通信；同步模式 unary RPC，单 channel，client 8 个并发请求（每线程一个），关闭 TLS；每个 payload 大小采 20 个样本，每个 60 s（预热 15 s）。配置：(1) 核心 gRPC、Abseil、加密库合并为 3 个 compartment，共 18 个；(2) 全部独立，共 82 个。**该实验关闭了 global heap temporal safety**，因为它与隔离一起开启时出现了意外的、与负载相关的性能惩罚，作者认为可通过进一步工程解决 [[Gao_CCS2026_CHERI_Linkage.pdf#page=12|p.12]]。

**Fast path 的重要性**：在部署 fast path 之前，一次 coalescing + 64 B payload 的运行共有 30.4M 次切换，其中 19.6M（64%）是 **self-transition**（几乎都来自调用同一 compartment 中定义的 C++ virtual function——virtual call 走函数指针，因此被包了 trampoline）。部署 fast path 后 self-transition 减少 99.2%，总切换数降至 10.5M。

![Figure 12: gRPC 中位消息速率与相对速率（95% 置信区间）](CHERI_Linkage_assets/fig12_grpc.png)

| Payload | w/ Coalescing 下降 | w/o Coalescing 下降 |
| --- | ---: | ---: |
| 64 B | 25% | 33% |
| 2 MB（大 payload） | 3.9% | <5.6% |

### Attribution Analysis

把性能与安全收益归因到具体设计：

- **Trampoline fast path** → gRPC 中消除 99.2% 的 self-transition，是 C++ virtual function 密集型程序可用的关键。
- **Compartment coalescing（mutually trusting）** → SPDK 4 KB 请求开销从 13% 降到 1.9%，gRPC 64 B 从 33% 降到 25%：说明**开销主要来自切换频率**，可以通过合并高频交互且相互信任的库在安全与性能之间权衡。
- **切换频率 vs. 每次切换的计算量** → FFmpeg 中每次切换间隔大量计算，因此 <1% 开销；tcpdump（+33.3%）、gRPC 小 payload（25–33%）、SPDK 1 字节请求（26%）则代表了切换密集的最坏情况。
- **Sub-library placement rules + ACL** → tcpdump 可达内存从 8.37 MB 降到 814 KB（可读写从 4.78 MB 降到 408 KB），是安全收益的直接来源；配合 **CheriTree** 发现并修复 `jmp_buf` 泄漏后进一步降到 527 KB / 150 KB。
- **Code pointer relocation + trusted-frame API** → 让 V8 的 JIT、GC、built-in 只需 <300 行改动即可工作，是“通用性”主张的支撑。
- 论文**没有**做传统意义上逐项去掉组件的 ablation study（例如关掉 register clearing 看开销），各安全机制对开销的单独贡献 Not explicitly specified in text。

---

## Limitations & Future Work

### Limitations（§5）

**固有限制**——源于具有强大 ambient authority 的系统接口 [[Gao_CCS2026_CHERI_Linkage.pdf#page=8|p.8]]：

- `setjmp` 会暴露调用 compartment 的机器状态；
- signal handler 能拿到被中断代码的机器上下文；
- 整数 file descriptor 是进程级的，无法按 compartment 区分；
- `dlopen`、`ptrace`、`dl_iterate_phdr`、`elf_aux_info` 等 API 给予进程范围的大权限。

**作者预期可解决的工程限制**：

- 汇编生成的 “wild” function pointer 不会触发 compartment 切换，且调用方目前不检查这一点；
- 在存在 undefined behavior（即使不可达）时，toolchain 生成的函数签名可能不正确；
- **Thread-local storage 尚未隔离**。设想方案：thread control block 不直接暴露所有 TLS 变量的底层存储，而暴露一个类似 GOT 的结构，每项是指向存储中某个对象的 bounded pointer；开启隔离时 dynamic linker 为每个 compartment 创建专属的 thread control block，只填充它被允许访问的 TLS 项。

其他在正文中提到的限制：gRPC 实验中 heap temporal safety 与隔离同时开启存在性能问题（需关闭）；TCB 仍包含 kernel、dynamic linker、C/C++ runtime 等大块代码（作者已开始隔离 malloc、stdio 等 libc 特权组件）[[Gao_CCS2026_CHERI_Linkage.pdf#page=3|p.3]] [[Gao_CCS2026_CHERI_Linkage.pdf#page=12|p.12]]。

### Future Work（§8）

作者引用 SoK [27] 指出隔离系统应从策略定义、抽象、执行机制三方面整体评估，而**本文贡献主要在执行机制**。微软 2020 年的研究估计 CHERI 可确定性缓解至少 67% 的内存安全漏洞，仍有不少残余风险；JIT 编译器也是重要攻击面。因此未来方向包括 [[Gao_CCS2026_CHERI_Linkage.pdf#page=12|p.12]]：

- **Interface Safety**：ABI hygiene 只减少“无意”的共享，程序员仍需防范“有意”共享带来的 compartment interface 漏洞。RLBox 等工具提供 type-driven taint tracking 和强制数据校验，本模型可作为其高效后端，把许多软件强制属性替换为硬件保证。
- **Policy Automation**：扩展到数千个 compartment 需要自动化策略生成（从 Privtrans、Wedge、SOAAP 到 SCALPEL、HAKC）；与合作者的初步结果表明至少对 libpng 规模的库可行。策略生成还应配合有效的**审计**（如 CHERIoT 的策略审计工具，可对二进制镜像检查断言）。
- **Stack Temporal Safety**：跨边界传递的栈引用（显式局部变量引用、隐式参数/返回值缓冲区）可能被囤积超过其生命周期；shadow stack 可部分缓解，CheriOS 的 “slinky stack” 和各种新型 capability 提供更强保证。
- **Side-Channel Attacks**：投机执行攻击可能泄露 compartment 秘密；已有针对 CHERI 的 speculation contract 与微架构 compartment 识别提案，但仍属实验阶段。

与嵌入式 CHERI（CHERIoT 等）相比，本文在通用系统上做了权衡：不强加 clean-slate 的资源分配/特权委托抽象（仅支持 POSIX）；不采用 CHERIoT 禁止全局/堆存放栈引用的做法（与 C 标准和大量现有代码不兼容，且多 MB 栈扫描太贵），因此栈时间安全留待未来；多方（开发者、管理员、用户）动态交互下的**分布式策略审计**仍是开放问题 [[Gao_CCS2026_CHERI_Linkage.pdf#page=13|p.13]]。

---

## 一句话总结

> 本文把 CHERI 的“指针即权限”与 UNIX 的“动态链接”结合：库（或 sub-library）即 compartment，跨库调用由 dynamic linker 生成的 trampoline 强制执行分栈、寄存器保护与 well-bracketed 控制流，从而以近乎零源码改动在通用桌面系统上实现单进程 500+、全系统 10K+ 的细粒度隔离；代价是在切换密集的负载上有可观开销，可通过 fast path 与 compartment 合并缓解 [[Gao_CCS2026_CHERI_Linkage.pdf#page=13|p.13]]。
