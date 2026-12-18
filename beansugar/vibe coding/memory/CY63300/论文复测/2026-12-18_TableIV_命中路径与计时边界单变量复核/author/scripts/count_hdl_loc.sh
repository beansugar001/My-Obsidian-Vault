set -euo pipefail
RTL_DIR=${1:-rtl}
if command -v cloc >/dev/null 2>&1; then
  cloc "$RTL_DIR" --include-lang=Verilog,SystemVerilog --exclude-dir=generated,ip,build,.git
else
  echo "未安装cloc，使用粗略非空行统计（建议sudo apt install cloc）" >&2
  find "$RTL_DIR" -type f \( -name '*.v' -o -name '*.sv' -o -name '*.vh' -o -name '*.svh' \) \
    -not -path '*/generated/*' -not -path '*/build/*' -print0 | xargs -0 wc -l
fi
