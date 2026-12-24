# P1.5N TableXII_H12 R1 正式实验回传压缩包无损分卷归档说明

## 1. 背景说明

原始文件 `RETURN_TableXII_H12_R1_FULL_DONE_20261223_180717_114268.zip` 体积为 **150,737,768 字节（143.75 MiB）**，超过 GitHub 普通 Git 单文件 **100 MiB** 限制，同时会触发 Obsidian Git 插件的本地大文件拦截（`>= 100,000,000` 字节）。

原始文件完整保留于原路径不动；本目录存放其 **45 MiB 无损二进制分卷（共 4 卷）**、SHA-256 校验清单与自动还原脚本，仓库根目录 `.gitignore` 仅精确排除该单一原始压缩包。

## 2. 原始文件信息

| 项目 | 值 |
| --- | --- |
| 原始相对路径 | `beansugar/vibe coding/memory/CY63300/论文复测/P1.5_非位图统一架构/v1/P1.5N/06_同学二_TableXII_H12/03_Gemini正式实验回传/RETURN_TableXII_H12_R1_FULL_DONE_20261223_180717_114268.zip` |
| 原始大小 | `150,737,768` bytes（`143.75 MiB`） |
| 原始 SHA-256 | `82d32c2fbff09e57ecd0c44ec3dbf7bc7171df69f9af93401fa01fdd1805b806` |
| ZIP 条目数 | `920`（文件 `920` 个） |
| 分卷数量 | `4` 卷（单卷上限 `45 MiB`） |

## 3. 分卷校验清单

| 分卷文件名 | 字节数 | 大小 | SHA-256 |
| --- | ---: | ---: | --- |
| `RETURN_TableXII_H12_R1_FULL_DONE_20261223_180717_114268.zip.001` | 47,185,920 | 45.00 MiB | `1c21a5f355ece9cd2aad571c6ebf550c561360230adb57a6bc2c548c2acdf008` |
| `RETURN_TableXII_H12_R1_FULL_DONE_20261223_180717_114268.zip.002` | 47,185,920 | 45.00 MiB | `aec96597b133b776f568249bf4b849a9a6967bbac52e46b1c9a2bde815ddba40` |
| `RETURN_TableXII_H12_R1_FULL_DONE_20261223_180717_114268.zip.003` | 47,185,920 | 45.00 MiB | `b07762a44ca57af5a6030e85a88b274a90bdb504fb92441428e4332a26cfe2bf` |
| `RETURN_TableXII_H12_R1_FULL_DONE_20261223_180717_114268.zip.004` | 9,180,008 | 8.75 MiB | `d9a38207601e320dd590fcc3ad9056b3ddaec016f46fc0db2e413b39d08c0dba` |

## 4. 恢复方法

进入本目录后执行任一命令即可一键校验分卷、合并还原至原始路径并执行全量 ZIP 完整性检测：

```bash
python restore_RETURN_TableXII_H12_R1.py --to-original
```

或 Windows PowerShell：

```powershell
.\restore_RETURN_TableXII_H12_R1.ps1 -ToOriginal
```
