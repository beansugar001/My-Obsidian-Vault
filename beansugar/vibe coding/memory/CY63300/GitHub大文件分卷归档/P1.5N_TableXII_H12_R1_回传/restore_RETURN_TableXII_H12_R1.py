#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
无损合并还原脚本：还原 RETURN_TableXII_H12_R1_FULL_DONE_20261223_180717_114268.zip 并校验 SHA-256 与 ZIP 完整性。

用法示例：
  python restore_RETURN_TableXII_H12_R1.py --to-original
  python restore_RETURN_TableXII_H12_R1.py --output "D:\temp\RETURN_TableXII_H12_R1.zip"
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
    with open(os.path.join(script_dir, "分卷元数据与校验清单.json"), "r", encoding="utf-8") as f:
        meta = json.load(f)

    parser = argparse.ArgumentParser(description="合并还原大文件分卷并执行 SHA-256 与 ZIP 完整性校验")
    parser.add_argument("--output", "-o", help="自定义输出路径")
    parser.add_argument("--to-original", action="store_true", help="直接还原到仓库中的原始相对路径")
    parser.add_argument("--force", action="store_true", help="若目标文件已存在则覆盖")
    parser.add_argument("--skip-zip-test", action="store_true", help="跳过 ZIP CRC 检验")
    args = parser.parse_args()

    if args.to_original:
        repo_root = os.path.abspath(os.path.join(script_dir, "..", "..", "..", "..", "..", ".."))
        out_path = os.path.join(repo_root, meta["original_relative_path"].replace("/", os.sep))
    elif args.output:
        out_path = os.path.abspath(args.output)
    else:
        out_path = os.path.join(script_dir, "restored_" + meta["original_filename"])

    if os.path.exists(out_path) and not args.force:
        print(f"[停止] 目标文件已存在：{out_path}")
        print("如需覆盖请加 --force，或用 --output 指定其他路径。")
        return 1

    print("步骤 1/3：校验各分卷 SHA-256 ...")
    part_paths = []
    for part in meta["parts"]:
        pp = os.path.join(script_dir, part["name"])
        if not os.path.isfile(pp):
            print(f"[错误] 缺少分卷：{pp}")
            return 2
        if os.path.getsize(pp) != part["bytes"]:
            print(f"[错误] 分卷大小不匹配：{part['name']}")
            return 2
        if sha256_file(pp).lower() != part["sha256"].lower():
            print(f"[错误] 分卷 SHA-256 校验失败：{part['name']}")
            return 2
        print(f"  [OK] {part['name']} ({part['bytes']} bytes)")
        part_paths.append(pp)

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
        print(f"[错误] 合并结果不一致：size={merged_size}, sha256={merged_sha}")
        return 3

    if os.path.exists(out_path):
        os.remove(out_path)
    os.replace(tmp_path, out_path)
    print(f"  [OK] 合并完成，大小={merged_size} bytes，SHA-256={merged_sha}")

    if not args.skip_zip_test:
        print("步骤 3/3：执行 ZIP 全量 CRC 完整性检验 ...")
        with zipfile.ZipFile(out_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                print(f"[错误] ZIP 损坏条目：{bad}")
                return 4
            print(f"  [OK] ZIP 完整性检验通过，共 {len(zf.infolist())} 个条目全部完好。")

    print("\n还原与校验全部通过！")
    return 0


if __name__ == "__main__":
    sys.exit(main())
