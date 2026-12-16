# TableV_VI `完整证据.zip` 无损分卷归档说明

## 1. 背景说明

原始文件 `完整证据.zip` 体积为 **124,617,544 字节（118.84 MiB）**，超过 GitHub 普通 Git 单文件 **100 MiB** 限制，同时也会触发 Obsidian Git 插件的本地大文件拦截检查（`>= 100,000,000` 字节）。

该压缩包包含 1,761 个实验证据文件（含原始目录中已不存在的原始仿真波形等独立证据），**严禁删除**。为在不引入 Git LFS 额外费用与多端兼容风险的前提下完整备份至 GitHub，本目录保存其 **45 MiB 无损二进制分卷**，并在仓库根目录 `.gitignore` 中仅精确排除该单一原始文件；原始本地文件保留在原路径不动。

## 2. 原始文件信息

| 项目 | 值 |
| --- | --- |
| 原始相对路径（相对仓库根目录） | `beansugar/vibe coding/memory/CY63300/论文复测/TableV_VI_硬件资源频率与功耗复现/13_完整证据/完整证据.zip` |
| 原始文件名 | `完整证据.zip` |
| 原始大小 | `124,617,544` bytes（`118.84 MiB`） |
| 原始 SHA-256 | `ef18f5fa6002470bc18445fb07c55bd8943134db5d00c281ba498755f17dc6da` |
| ZIP 内文件数 | `1,761` 个 |
| 分卷数量 | `3` 卷（单卷上限 `45 MiB`） |

## 3. 分卷文件与 SHA-256 校验清单

| 分卷文件名 | 字节数 | 大小 | SHA-256 |
| --- | ---: | ---: | --- |
| `完整证据.zip.001` | 47,185,920 | 45.00 MiB | `72ebaed87eaa75fe9f01dee6a5893014887caf983fa8b7a1a5156cb48427ad5f` |
| `完整证据.zip.002` | 47,185,920 | 45.00 MiB | `724ec8bffe67b31dc5749b2679a7012ad4db6a9f15525542144a7d315107f85d` |
| `完整证据.zip.003` | 30,245,704 | 28.84 MiB | `7c530e810a4f953c37f59f61eb4ceb9946acc6b55a736790ebe9bcfdc092b25e` |

完整校验清单另存于本目录 `SHA256SUMS.txt` 与 `分卷元数据与校验清单.json`。

## 4. 从 GitHub 恢复原始文件的方法

克隆或拉取仓库后，进入本目录执行以下任一脚本即可自动校验分卷、合并还原并执行全量 ZIP CRC 校验。

### 方法 A：使用 Python 还原（跨平台推荐）

还原到仓库中的原始路径（自动校验分卷 SHA-256、合并后 SHA-256 与 ZIP 完整性）：

```bash
python restore_完整证据.py --to-original
```

或还原到任意自定义路径进行测试验证：

```bash
python restore_完整证据.py --output "D:\temp\完整证据.zip"
```

### 方法 B：使用 Windows PowerShell 还原

```powershell
.\restore_完整证据.ps1 -ToOriginal
```

或输出到指定路径：

```powershell
.\restore_完整证据.ps1 -OutputPath "D:\temp\完整证据.zip"
```

### 方法 C：手工命令行合并（应急备用）

Windows PowerShell：

```powershell
cmd /c copy /b 完整证据.zip.001 + 完整证据.zip.002 + 完整证据.zip.003 完整证据.zip
Get-FileHash .\完整证据.zip -Algorithm SHA256
```

Linux / macOS：

```bash
cat 完整证据.zip.001 完整证据.zip.002 完整证据.zip.003 > 完整证据.zip
sha256sum 完整证据.zip
```

确认输出 SHA-256 与 `ef18f5fa6002470bc18445fb07c55bd8943134db5d00c281ba498755f17dc6da` 完全一致即可。
