"""
L06 Table XIV Event-by-Event Aligned Python Reference Model (exact match to metacache_t4.v POL=3 and POL=5!).
Includes:
  1. Exact RTL condition: !(install && (&valid) && !saved[5]) skips LRU age update for low-tag refills when cache is full!
  2. Single-variable comparison: keep_age (RTL exact) vs update_age (standard LRU update on low-tag refill)
  3. Full MC = 4, 8, 16 x WS = 1, 4, 8, 16, 32, 64 for Scenario a (ordinary LRU, k mod WS) and Scenario b (tag-aware LRU)
  4. Cross-check against K06 XSim observed hits (WS16: 0, 0, 100000 for a; 53571, 67855, 100000 for b -> 0 divergence!)
"""
import csv, json
from pathlib import Path

OUT = Path(r"D:\CY_SIM\P15L\06_l06_table14")
OUT.mkdir(parents=True, exist_ok=True)

def sim_metacache_rtl_exact(mc_cap, ws, scenario, keep_age_on_low_refill=True, warmup=2000, formal=100000):
    if scenario == "b" and ws < 2:
        return {"mc": mc_cap, "ws": ws, "scenario": "b", "keep_age": keep_age_on_low_refill,
                "hit_rate_pct": None, "hits": 0, "misses": 0, "note": "N/A (WS<2 cannot form 2 hot objects)"}

    # Exact metacache_t4.v state: valid, oid, tag, age (init age[j]=j)
    valid = [False] * mc_cap
    oid_arr = [-1] * mc_cap
    tag_arr = [0] * mc_cap
    age = list(range(mc_cap))
    pol = 3 if scenario == "a" else 5

    def find_victim():
        best, sel = -1, 0
        for i in range(mc_cap):
            if not valid[i]:
                score = 512 - i
            else:
                if pol == 5:
                    score = 128 + age[i] - 16 * (2 * (tag_arr[i] & 3) + ((tag_arr[i] >> 2) & 1))
                else:
                    score = 128 + age[i]
            if score > best:
                best = score
                sel = i
        return sel

    def update_ages(updated_idx):
        old = age[updated_idx]
        for j in range(mc_cap):
            if j == updated_idx:
                age[j] = 0
            elif age[j] < old:
                age[j] += 1

    # Match firmware initialization: halloc_hw installs each object via realloc_inv_en_i (always updates age),
    # followed by q[0]=... store access!
    for i in range(ws):
        t = 0x0 if (scenario == "b" and i >= 2) else 0xF
        # 1. halloc_hw -> realloc_inv_en_i installs into sel and updates age
        sel = find_victim()
        valid[sel] = True; oid_arr[sel] = i; tag_arr[sel] = t
        update_ages(sel)
        # 2. store q[0] -> hit (already resident, updates age)
        update_ages(sel)

    def access(obj_id, obj_tag):
        for i in range(mc_cap):
            if valid[i] and oid_arr[i] == obj_id:
                update_ages(i)
                return True
        # Miss refill
        all_valid = all(valid)
        victim = find_victim()
        valid[victim] = True; oid_arr[victim] = obj_id; tag_arr[victim] = obj_tag
        saved5 = (obj_tag >> 3) & 1  # bit 3 of 4-bit tag = saved[5] in metacache_t4.v!
        if not (keep_age_on_low_refill and all_valid and (saved5 == 0)):
            update_ages(victim)
        return False

    # Warmup + Formal (matching fw_k06_ws16.c exact index sequence including cold=0 reset after warmup!)
    for phase_n in (warmup, formal):
        hits = 0
        cold = 0
        for k in range(phase_n):
            if scenario == "a":
                idx = k % ws
                t = 0xF
            else:
                if (k & 1) == 0:
                    idx = (k >> 1) & 1
                    t = 0xF
                else:
                    idx = 2 + cold if ws > 2 else ((k >> 1) & 1)
                    if ws > 2:
                        cold += 1
                        if cold == ws - 2: cold = 0
                    t = 0x0 if ws > 2 else 0xF
            if access(idx, t):
                hits += 1
    rate = round(100.0 * hits / formal, 2)
    return {"mc": mc_cap, "ws": ws, "scenario": scenario, "keep_age": keep_age_on_low_refill,
            "hit_rate_pct": rate, "hits": hits, "misses": formal - hits, "note": "OK"}

def main():
    rows = []
    for keep in (True, False):
        for sc in ("a", "b"):
            for mc in (4, 8, 16):
                for ws in (1, 4, 8, 16, 32, 64):
                    if not keep and ws != 16:
                        continue
                    r = sim_metacache_rtl_exact(mc, ws, sc, keep_age_on_low_refill=keep)
                    rows.append(r)

    # Assert 0 divergence against K06 XSim observed hits on WS16!
    xsim_expected = {("a", 4): 0, ("a", 8): 0, ("a", 16): 100000, ("b", 4): 53571, ("b", 8): 67855, ("b", 16): 100000}
    for r in rows:
        if r["keep_age"] and r["ws"] == 16:
            exp = xsim_expected[(r["scenario"], r["mc"])]
            assert r["hits"] == exp, f"Mismatch {r} vs XSim {exp}"
            print(f"[L06 EXACT MATCH] sc={r['scenario']} MC={r['mc']:2d} WS=16 model_hits={r['hits']} == XSim {exp} (0 diff!)", flush=True)

    (OUT / "l06_aligned_model.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    with open(OUT / "l06_aligned_model.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["scenario", "mc", "ws", "keep_age", "hit_rate_pct", "hits", "misses", "note"])
        w.writeheader()
        w.writerows(rows)

if __name__ == "__main__":
    main()
