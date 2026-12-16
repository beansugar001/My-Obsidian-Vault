#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
无损合并还原脚本：将 GitHub 大文件分卷还原为原始 完整证据.zip 并校验 SHA-256 与 ZIP 完整性。

用法示例：
  1. 还原到临时或指定目录（推荐先验证）：
     python restore_完整证据.py --output "D:\temp\完整证据.zip"
  2. 直接还原到仓库原始相对路径（不会覆盖已存在的同名文件，除非传入 --force）：
     python restore_完整证据.py --to-original
"""

import argparse
import hashlib
import json
import os
import sys
import zipfile


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            buf = f.read(4 * 1024 * 1024)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    script_dir = os.path.dirname(os.path.abspath(__file__))
    meta_path = os.path.join(script_dir, "分卷元数据与校验清单.json")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    parser = argparse.ArgumentParser(description="合并还原 完整证据.zip 并执行 SHA-256 与 ZIP 完整性校验")
    parser.add_argument("--output", "-o", help="输出文件路径（默认输出到当前脚本目录下的 restored_完整证据.zip）")
    parser.add_argument("--to-original", action="store_true", help="直接还原到仓库中的原始相对路径")
    parser.add_argument("--force", action="store_true", help="若目标文件已存在则覆盖")
    parser.add_argument("--skip-zip-test", action="store_true", help="跳过 ZIP 内部所有条目的 CRC 完整性检测")
    args = parser.parse_args()

    if args.to_original:
        # script_dir = <repo>/beansugar/vibe coding/memory/CY63300/GitHub大文件分卷归档/TableV_VI_13_完整证据
        repo_root = os.path.abspath(os.path.join(script_dir, "..", "..", "..", "..", "..", ".."))
        out_path = os.path.join(repo_root, meta["original_relative_path"].replace("/", os.sep))
    elif args.output:
        out_path = os.path.abspath(args.output)
    else:
        out_path = os.path.join(script_dir, "restored_完整证据.zip")

    if os.path.exists(out_path) and not args.force:
        print(f"[停止] 目标文件已存在：{out_path}")
        print("如需覆盖请添加 --force 参数，或使用 --output 指定其他输出路径。")
        return 1

    # 1. Verify each part SHA-256 first
    print("步骤 1/3：校验各分卷文件 SHA-256 ...")
    part_paths = []
    for part in meta["parts"]:
        pp = os.path.join(script_dir, part["name"])
        if not os.path.isfile(pp):
            print(f"[错误] 缺少分卷文件：{pp}")
            return 2
        actual_size = os.path.getsize(pp)
        if actual_size != part["bytes"]:
            print(f"[错误] 分卷大小不一致：{part['name']} 期望 {part['bytes']}，实际 {actual_size}")
            return 2
        actual_sha = sha256_file(pp)
        if actual_sha.lower() != part["sha256"].lower():
            print(f"[错误] 分卷 SHA-256 校验失败：{part['name']}")
            return 2
        print(f"  [OK] {part['name']} ({actual_size} bytes)")
        part_paths.append(pp)

    # 2. Merge parts
    print(f"步骤 2/3：合并分卷至 {out_path} ...")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    tmp_path = out_path + ".restoring.tmp"
    with open(tmp_path, "wb") as dst:
        for pp in part_paths:
            with open(pp, "rb") as src:
                while True:
                    buf = src.read(4 * 1024 * 1024)
                    if not buf:
                        break
                    dst.write(buf)

    merged_size = os.path.getsize(tmp_path)
    merged_sha = sha256_file(tmp_path)
    if merged_size != meta["original_bytes"] or merged_sha.lower() != meta["original_sha256"].lower():
        os.remove(tmp_path)
        print("[错误] 合并后文件大小或 SHA-256 与原始文件不一致！")
        print(f"  期望大小：{meta['original_bytes']}，实际：{merged_size}")
        print(f"  期望 SHA-256：{meta['original_sha256']}")
        print(f"  实际 SHA-256：{merged_sha}")
        return 3

    if os.path.exists(out_path):
        os.remove(out_path)
    os.replace(tmp_path, out_path)
    print(f"  [OK] 合并完成，大小={merged_size} bytes，SHA-256={merged_sha}")

    # 3. ZIP integrity check
    if not args.skip_zip_test:
        print("步骤 3/3：执行 ZIP 压缩包全量 CRC 完整性检验 ...")
        with zipfile.ZipFile(out_path, "r") as zf:
            bad = zf.testzip()
            count = len(zf.infolist())
            if bad is not None:
                print(f"[错误] ZIP 完整性检验失败，损坏条目：{bad}")
                return 4
            print(f"  [OK] ZIP 完整性检验通过，共 {count} 个条目全部完好。")

    print("\n还原与校验全部通过！")
    return 0


if __name__ == "__main__":
    sys.exit(main())
