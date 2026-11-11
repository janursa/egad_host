# sc-HeurekaBench: numbers reported in the paper

Panigrahi, Videnović & Brbić, *HeurekaBench: A Benchmarking Framework for AI Co-scientist*, ICLR 2026.
arXiv:2601.01678. OEQ metric = GPT-4o G-Eval correctness, 1–5, higher is better.

## Table 1 — agents on sc-HeurekaBench-**Lite** (22 OEQs / 18 MCQs, all Claude-4-Sonnet)
Direct comparator for `run_agent.py --dataset .../oeq_lite.json`.

| Agent | OEQ correctness | MCQ acc % | MCQ recall % | MCQ prec % |
|---|---|---|---|---|
| BixBench-Agent | 2.34 | 44.44 | 80.56 | 62.96 |
| CellVoyager | 2.03 | 27.78 | 38.89 | 32.41 |
| Biomni | 2.31 | 50.00 | 88.24 | 76.96 |

## Table 7 — LLM alone vs agent, full sc-HeurekaBench (50 OEQs / 50 MCQs)
| Model | OEQ correctness | MCQ acc % | recall % | prec % |
|---|---|---|---|---|
| Claude-4-Sonnet (no data access) | 1.90 | 22.00 | 65.50 | 45.50 |
| Biomni + Claude-4-Sonnet | 2.56 | 44.00 | 85.00 | 66.33 |

## Table 2 — planner LLM inside Biomni, full sc-HeurekaBench (mean ± sd over 3 runs)
| Planner | Open | OEQ correctness | MCQ acc % | recall % | prec % |
|---|---|---|---|---|---|
| MedGemma-27B | ✓ | 1.53 ± 0.02 | 20.41 | 41.84 | 37.59 |
| Qwen3-32B | ✓ | 1.47 ± 0.02 | 40.00 | 59.50 | 55.50 |
| Qwen3-235B | ✓ | 1.57 ± 0.06 | 42.00 | 64.50 | 61.00 |
| Qwen3-235B-Thinking | ✓ | 1.85 ± 0.03 | 46.00 | 65.00 | 57.33 |
| GPT-OSS-120B | ✓ | 2.08 ± 0.05 | 42.00 | 52.00 | 47.00 |
| GPT-4o | ✗ | 1.68 ± 0.05 | 18.00 | 59.00 | 44.83 |
| Claude-4-Sonnet | ✗ | 2.58 ± 0.05 | 44.00 | 85.00 | 66.33 |

## Table 3 — critic placement, full sc-HeurekaBench OEQs (relevant to aims c/d)
| Planner | No-critic | End-critic | Plan-critic |
|---|---|---|---|
| GPT-OSS-120B | 2.08 ± 0.05 | 2.40 ± 0.08 | 1.92 ± 0.10 |
| Qwen3-235B-Thinking | 1.85 ± 0.03 | 1.73 ± 0.09 | 1.56 ± 0.08 |

Critic *after* the analysis helps weak answers; critic *before* planning hurts.

## Table 4 — tool retriever, sc-HeurekaBench-TU (12 OEQs)
| Planner | With retriever | No retriever |
|---|---|---|
| GPT-OSS-120B | 2.15 ± 0.09 | 1.56 ± 0.22 |
| Qwen3-235B-Thinking | 1.92 ± 0.13 | 1.80 ± 0.07 |

## Judge reliability (paper's own validation)
GPT-4o vs Claude-4.5-Sonnet judge: Spearman 0.84 ± 0.03, κ 0.81 ± 0.03; vs Gemini-2.5-Pro: 0.79 ± 0.01, κ 0.71 ± 0.04.
Against 11 human experts on 25 answers: |Δ| ≤ 1 for 92% (mode) / 96% (median), Spearman 0.93 / 0.90, κ 0.85.
