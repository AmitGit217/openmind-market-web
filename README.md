# OpenMind Market-Web — Unbiased 3-Arm Local Benchmark

![OpenMind Market-Web 12-Round Benchmark](results/openmind_market_web.gif)

An open, reproducible local-CPU benchmark testing whether a decentralized network of small, identical AI agents sharing sandbox-verified solution patterns (**FixCards**) outperforms identical isolated agents — and whether a simple outcome-priced market improves over flat similarity sharing.

> **Scientific principle:** This repository publishes raw data and honest findings — including where the Market Web tied, regressed, or lost efficiency — rather than cherry-picking a narrative.

---

## Experimental Setup (Unbiased Controls)

- **Model:** `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` (local CPU, 6 threads, $0 API spend)
- **Scale:** 3 arms × 10 identical agents × 12 rounds = **120 tasks per arm** (360 total evaluations)
- **Controls:** Identical per-task seeds, identical temperature, strictly **1 LLM call per task**, **empty starting web at Round 1**, zero pre-seeded cards, zero scout model, isolated deterministic `pytest` sandbox.
- **Arms:**
  1. **`solo`** — 10 identical agents solving tasks completely alone (control).
  2. **`plain_web`** — Agents publish verified FixCards and retrieve peers via flat bag-of-words similarity (`MIN_SIM = 0.14`).
  3. **`market_web`** — Agents share FixCards ranked by `similarity × outcome_multiplier × diversity_multiplier`, with outcome credits (`+1.0` pass, `+1.5` cross-style pass, `-0.75` fail) and automatic bankruptcy pruning (`losses >= 2` and `balance <= 0.0`).

---

## Honest Results Summary

| Metric | Solo (Control) | Plain Web | Market Web |
| --- | ---: | ---: | ---: |
| **Tasks Solved (120 tasks)** | **31 (25.8%)** | **36 (30.0%)** | **35 (29.2%)** |
| Collective Gain vs. Solo | baseline | +16.1% (+4.2 pp) | +12.9% (+3.3 pp) |
| Early / Mid / Late (R9–R12) | 25.0% / 32.5% / 20.0% | 30.0% / 30.0% / 30.0% | 27.5% / 32.5% / 27.5% |
| Recurring / Novel Families | 31/104 · 0/16 | 36/104 · 0/16 | 35/104 · 0/16 |
| Right-Family Borrow Pass Rate | n/a | 26 / 50 (52.0%) | 24 / 42 (57.1%) |
| — Same-Style Match | n/a | 21 / 24 (87.5%) | 10 / 10 (100.0%) |
| — **Cross-Style Match** | n/a | **5 / 26 (19.2%)** | **14 / 32 (43.8%) — 2.3×** |
| **Wrong-Family Borrow Pass Rate** | n/a | **4 / 40 (10.0%)** | **4 / 39 (10.3%)** |
| Published / Active / Pruned Cards | 0 / 0 / 0 | 36 / 36 / 0 | 35 / 26 / 9 |
| Wall Time / Solves per Min | 675.2 s · 2.75/m | 789.2 s · 2.74/m | 785.6 s · 2.67/m |
| **Tokens / Solve** | **1,169** | **1,567 (+34.0%)** | **1,569 (+34.2%)** |

### Key Conclusions

1. **Modest collective gain over Solo; statistical tie between Plain Web and Market Web (36 vs. 35 vs. 31).** Late-round performance (R9–R12) held at 30.0% (Plain) and 27.5% (Market) while Solo fell to 20.0%.
2. **Market pricing 2.3×'d cross-style transfer (43.8% vs. 19.2%) and pruned 9 brittle cards.** All 5 highest-balance cards were clean `functional`-style fixes proven across 2–3 coding styles.
3. **#1 Bottleneck was false-positive retrieval (~45% wrong-family borrows), not ranking.** Handing a 1.5B model an unrelated FixCard dropped its pass rate to **10.0%–10.3%** (well below Solo's 25.8%) and inflated tokens per solve by **+34%**.
4. **Hard bankruptcy caused premature pruning.** Bankrupting the sole `lru_eviction` card in Round 3 (1W/3L) cost Market Web on that family (1/9 vs. Plain Web's 3/9).
5. **Partial L1/L2 transfer on recurring families; 0/16 on novel families.**

See [`results/SUMMARY.md`](results/SUMMARY.md) for the complete round-by-round and per-family breakdown, and [`SPEC_V0_3.md`](SPEC_V0_3.md) for the Phase 1–4 research architecture.

---

## Reproduce Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Download Qwen2.5-Coder-1.5B-Instruct GGUF (Q4_K_M) from Hugging Face, then run:
python run_experiment.py \
  --model-path /path/to/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf \
  --rounds 12 \
  --threads 6 \
  --out-dir results \
  --arms solo plain_web market_web
```

---

## Repository Contents

- `run_experiment.py` — 3-arm benchmark runner with deterministic seeds and per-round logging
- `market.py` — `FixCard`, `PlainWeb`, and `MarketWeb` implementations
- `sandbox.py` — Isolated `pytest` execution and AST extraction/validation
- `fixtures.py` — 16 bug families across 3 coding styles (`functional`, `oop_class`, `typed_service`)
- `SPEC_V0_3.md` — Distributed Knowledge Infrastructure Technical Specification v0.3
- `results/` — Raw JSON logs (`arm_solo.json`, `arm_plain_web.json`, `arm_market_web.json`), `SUMMARY.md`, and `openmind_market_web.gif`
