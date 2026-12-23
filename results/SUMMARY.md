# OpenMind Market-Web — Unbiased 3-Arm Benchmark Summary

**Date:** December 23, 2026  
**Model:** `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` (local CPU, 6 threads, $0 API spend)  
**Design:** 3 arms × 10 identical agents × 12 rounds = **120 tasks per arm** (360 total evaluations).  
**Controls:** Same per-task seeds, same temperature, strictly 1 LLM call per task, **empty starting web at Round 1**, zero pre-seeded cards, zero scout model, deterministic isolated pytest sandbox.

---

## 1. Headline Results

| Metric | Arm 1: Solo (Control) | Arm 2: Plain Web | Arm 3: Market Web |
| --- | ---: | ---: | ---: |
| **Tasks Solved** | **31 / 120 (25.8%)** | **36 / 120 (30.0%)** | **35 / 120 (29.2%)** |
| **Collective Gain vs. Solo** | baseline | **+16.1%** (+4.2 pp) | **+12.9%** (+3.3 pp) |
| Early Rounds (R1–R4) | 10 / 40 (25.0%) | 12 / 40 (30.0%) | 11 / 40 (27.5%) |
| Mid Rounds (R5–R8) | 13 / 40 (32.5%) | 12 / 40 (30.0%) | 13 / 40 (32.5%) |
| **Late Rounds (R9–R12)** | **8 / 40 (20.0%)** | **12 / 40 (30.0%)** | **11 / 40 (27.5%)** |
| Recurring Bug Families (n=104) | 31 / 104 (29.8%) | 36 / 104 (34.6%) | 35 / 104 (33.7%) |
| Novel Unseen Families (n=16) | 0 / 16 (0.0%) | 0 / 16 (0.0%) | 0 / 16 (0.0%) |
| Total Wall Time | 675.2 s | 789.2 s | 785.6 s |
| Solves / Minute | 2.75 | 2.74 | 2.67 |
| Total Tokens | 36,239 | 56,425 | 54,900 |
| **Tokens / Solve** | **1,169** | **1,567 (+34.0%)** | **1,569 (+34.2%)** |
| AST-Valid Outputs | 117 / 120 (97.5%) | 117 / 120 (97.5%) | 116 / 120 (96.7%) |

---

## 2. Retrieval, Reuse & Market Dynamics

| Metric | Plain Web | Market Web |
| --- | ---: | ---: |
| Total Peer Borrows (R2–R12) | 90 / 110 (81.8%) | 81 / 110 (73.6%) |
| Overall Borrow Pass Rate | 30 / 90 (33.3%) | 28 / 81 (34.6%) |
| **Right-Family Borrow Pass Rate** | **26 / 50 (52.0%)** | **24 / 42 (57.1%)** |
| — Same-Style Match Pass Rate | 21 / 24 (87.5%) | 10 / 10 (100.0%) |
| — **Cross-Style Match Pass Rate** | **5 / 26 (19.2%)** | **14 / 32 (43.8%) — 2.3×** |
| **Wrong-Family Borrow Pass Rate** | **4 / 40 (10.0%)** | **4 / 39 (10.3%)** |
| Cards Published / Active / Bankrupted | 36 / 36 / 0 | 35 / 26 / 9 |
| Multi-Style Active Cards (≥2 styles) | n/a | 6 |
| Top-3 Card Share of All Borrows | 25.6% (23/90) | 32.1% (26/81) |

---

## 3. Honest Key Conclusions

1. **Both shared webs beat Solo modestly, and Plain Web edged Market Web by 1 solve (36 vs. 35 vs. 31).**  
   On 120 tasks, Plain Web (+5 solves) and Market Web (+4 solves) showed consistent late-round advantage over Solo (R9–R12: 30.0% and 27.5% vs. 20.0%), while Plain Web and Market Web finished in a statistical tie (36 vs. 35; 3 tasks won by Market over Plain, 4 won by Plain over Market).

2. **Market pricing more than doubled cross-style transfer (43.8% vs. 19.2%) and pruned 9 brittle cards.**  
   When retrieval matched the bug family, Market Web's outcome + diversity ranking promoted clean `functional`-style FixCards proven across all three coding styles (`functional`, `oop_class`, `typed_service`) and bankrupted 9 low-utility cards (8 of which had 0 wins and 2–3 losses). Same-style matches hit 100% (10/10) and cross-style matches hit 43.8% (14/32) vs. Plain Web's 19.2% (5/26).

3. **The #1 bottleneck was false-positive retrieval (wrong-family distraction), NOT ranking.**  
   Nearly half of all borrows in both webs retrieved a card from the *wrong* bug family (40/90 in Plain Web, 39/81 in Market Web) due to the permissive bag-of-words threshold (`MIN_SIM = 0.14`). Handing a 1.5B model an unrelated card cut its pass rate to **10.0%–10.3%** — less than half of Solo's **25.8%**. That distraction caused both webs to lose ground on `interval_merge` (Solo 5 → Webs 2) and `pagination_offset` (Solo 6 → Webs 3), and drove a **+34% increase in tokens per solve** (1,567–1,569 vs. 1,169).

4. **Aggressive bankruptcy caused at least one premature eviction.**  
   In `lru_eviction`, Market Web bankrupted the sole `lru_eviction` card in Round 3 after 1 win and 3 losses, dropping Market Web to 1/9 vs. Plain Web's 3/9 on that family. Combined with slightly higher concentration (top-3 cards took 32.1% of borrows vs. 25.6%), premature pruning erased Market Web's cross-style transfer advantage in the headline total.

5. **Evidence supports L1/L2 partial transfer on recurring families — zero L3 generalization yet.**  
   Strong gains appeared on recurring families where one peer cracked the pattern (`hmac_signature_verify` 3→8/7, `tz_aware_expiry` 3→6/6, `currency_rounding` 1→4/5, `mutable_default_bucket` 2→3/4), while all three arms scored **0/16** on novel, non-recurring bug families.

---

## 4. Per-Round Breakdown (Pass / 10)

| Round | Solo | Plain Web (Borrows / OK) | Market Web (Borrows / OK / Pruned) |
| :---: | :---: | :---: | :---: |
| R01 | 5 | 5 (0 / 0) | 5 (0 / 0 / 0) |
| R02 | 2 | 3 (8 / 3) | 3 (8 / 3 / 1) |
| R03 | 1 | 2 (7 / 2) | 2 (6 / 2 / 2) |
| R04 | 2 | 2 (9 / 2) | 1 (9 / 1 / 2) |
| R05 | 3 | 4 (8 / 4) | 4 (5 / 4 / 0) |
| R06 | 1 | 1 (6 / 0) | 1 (5 / 0 / 0) |
| R07 | 5 | 4 (9 / 4) | 4 (7 / 3 / 1) |
| R08 | 4 | 3 (10 / 3) | 4 (10 / 4 / 1) |
| R09 | 1 | 4 (8 / 4) | 3 (8 / 3 / 1) |
| R10 | 2 | 3 (9 / 3) | 2 (7 / 2 / 0) |
| R11 | 3 | 3 (8 / 3) | 4 (8 / 4 / 0) |
| R12 | 2 | 2 (8 / 2) | 2 (8 / 2 / 1) |
| **Total** | **31 / 120** | **36 / 120 (90 / 30)** | **35 / 120 (81 / 28 / 9)** |

---

## 5. Recommended Next Experiment (Aligned with Spec v0.3)

Before adding any credit economy or trust layer, test two targeted fixes on this exact benchmark:
1. **Tighter Retrieval Gate + Abstention:** Raise similarity/semantic gating so agents skip borrowing instead of being poisoned by wrong-family cards (targeting the 10% mismatch drag and +34% token overhead).
2. **Negative Evidence + Soft Demotion (instead of hard bankruptcy):** Record explicit failure contexts and reserve an exploration channel rather than permanently deleting the only card in a bug family.
