# CY63300 GitHub 大文件无损分卷归档索引

本目录用于存放 CY63300 实验资料中超过 GitHub 普通 Git 单文件 100 MiB 限制的大文件无损分卷（每卷不超过 45 MiB），附带 SHA-256 校验清单与自动还原脚本，确保仅通过标准 Git 即可从远程仓库 100% 比特级还原全部原始实验证据。

## 已归档文件列表

| 序号 | 子目录 | 原始相对路径 | 原始大小 | 原始 SHA-256 | 分卷数 |
| --- | --- | --- | ---: | --- | ---: |
| 1 | `TableV_VI_13_完整证据/` | `beansugar/vibe coding/memory/CY63300/论文复测/TableV_VI_硬件资源频率与功耗复现/13_完整证据/完整证据.zip` | 118.84 MiB | `ef18f5fa6002470bc18445fb07c55bd8943134db5d00c281ba498755f17dc6da` | 3 |

| 2 | `P1.5N_TableXII_H12_R1_回传/` | `beansugar/vibe coding/memory/CY63300/论文复测/P1.5_非位图统一架构/v1/P1.5N/06_同学二_TableXII_H12/03_Gemini正式实验回传/RETURN_TableXII_H12_R1_FULL_DONE_20261223_180717_114268.zip` | 143.75 MiB | `82d32c2fbff09e57ecd0c44ec3dbf7bc7171df69f9af93401fa01fdd1805b806` | 4 |

详细校验信息与恢复步骤请查阅各子目录中的 `README.md`。
