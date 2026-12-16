#!/usr/bin/env python3
"""Step 6 & 7: Standalone re-run of BASE (c01_base_clean) post-route SAIF power analysis."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from step3_priority3_t11_fmax_saif_opt import run_saif_power

if __name__ == "__main__":
    res = run_saif_power(only_run_ids={"c01_base_clean"}, force=True)
    print("\n=== BASE SAIF RESULT JSON ===")
    print(json.dumps(res, indent=2, ensure_ascii=False))
