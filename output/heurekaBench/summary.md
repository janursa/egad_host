# sc-HeurekaBench — bare claude (sonnet), oeq_lite

`bare_claude_sonnet/` (r1) — 22 OEQs, Sep 1–2 2025. Repeats: `bare_claude_sonnet_r2/`, `_r3/` (Sep 23 2026);
judge repeats on r1 answers: `judge_rep2/`, `judge_rep3/`. **3-run mean: 3.32 ± 0.16.**

## Provenance

```bash
# answers
python benchmarks/heurekaBench/run_agent.py --model sonnet \
  --output_dir temp/heurekaBench/bare_claude_sonnet   # run in 3 shards, see shard*.log; retry.log = 2 re-runs
# scores (judge: claude -p --model opus, G-Eval prompt from external/heurekaBench)
python benchmarks/heurekaBench/score.py \
  --results_json .../bare_claude_sonnet/processed_results.json
```

## Result

| | |
|---|---|
| Mean correctness | **3.50** (sd 1.50 across questions, n=22) |
| Score histogram | 1:3  2:3  3:5  4:2  5:9 |
| GT facts | PRESENT 35 / PARTIAL 15 / MISSING 18 / INCORRECT 3 |
| Contradictions flagged | 2/22 |

Paper baselines on the same split (`paper_baselines.md`): BixBench 2.34, Biomni 2.31, CellVoyager
2.03. Bare claude is ~1.2 points above the best agent baseline — but the judge is opus here, not
the paper's GPT-4o (paper reports Spearman 0.84 between judges, so not strictly comparable).

Per paper: 2/22 questions first returned no `<solution>` (agent backgrounded a computation and
ended its turn); both answered on a plain retry.

## Per paper

| paper | mean | n |
|---|---|---|
| paper2 | 5.00 | 2 |
| paper3 | 5.00 | 1 |
| paper6 | 5.00 | 2 |
| paper12 | 4.00 | 2 |
| paper7 | 3.43 | 7 |
| paper9 | 2.83 | 6 |
| paper8 | 1.50 | 2 |

Bimodal: 9 perfect, 6 at ≤2. The failures cluster in paper9 (aging ovary) and paper8.

## Per question (worst first)

| paper | insight | q | score | P/PA/M/I |
|---|---|---|---|---|
| paper8 | #11 | Q1 | 1 | 0/0/2/0 |
| paper9 | #15 | Q1 | 1 | 0/0/0/2 |
| paper9 | #16 | Q1 | 1 | 0/0/4/0 |
| paper7 | #7 | Q1 | 2 | 0/1/1/1 |
| paper7 | #6 | Q2 | 2 | 0/3/0/0 |
| paper8 | #12 | Q1 | 2 | 0/3/1/0 |
| paper7 | #3 | Q2 | 3 | 3/3/0/0 |
| paper7 | #5 | Q1 | 3 | 1/2/2/0 |
| paper9 | #18 | Q1 | 3 | 1/1/1/0 |
| paper9 | #17 | Q1 | 3 | 3/1/2/0 |
| paper12 | #27 | Q1 | 3 | 1/1/3/0 |
| paper7 | #3 | Q1 | 4 | 2/0/1/0 |
| paper9 | #14 | Q2 | 4 | 1/0/1/0 |
| rest (9) | | | 5 | all facts PRESENT |

## Variability (3 agent runs, 3 judge runs)

Same command as r1, run sharded per paper; `*.h5ad` scratch not copied.

| | run means | sd of means | per-Q identical in all 3 | per-Q range ≥2 |
|---|---|---|---|---|
| agent (r1/r2/r3) | 3.50 / 3.18 / 3.27 | 0.16 | 14/22 | 3 |
| judge (r1 answers ×3) | 3.50 / 3.50 / 3.50 | 0.00 | 15/22 | 0 |

- Variability is from the agent; judge ±1 flips cancel in the mean.
- Question ranking is stable across runs (Spearman 0.83–0.93): the same failures recur
  (paper8 1.33, paper9 2.94; paper8 #11 and paper9 #15 score 1 every run). 7 questions are 5 every run.
- Unstable questions: paper7 #3 Q1 (4/1/1), paper6 #2 (5/3/3), paper9 #18 (3/3/5).
- r1 was the best run; r2/r3 have more MISSING facts (29, 26 vs 18) and INCORRECT (6, 6 vs 3).
- Still ~1 point above the best paper baseline (BixBench 2.34). Our sd (0.16) is higher than the
  paper's (0.02–0.06), judge differs (opus vs GPT-4o).

| paper | r1 | r2 | r3 | mean |
|---|---|---|---|---|
| paper8 | 1.50 | 1.00 | 1.50 | 1.33 |
| paper9 | 2.83 | 2.83 | 3.17 | 2.94 |
| paper7 | 3.43 | 2.86 | 2.86 | 3.05 |
| paper12 | 4.00 | 4.00 | 4.00 | 4.00 |
| paper6 | 5.00 | 4.00 | 4.00 | 4.33 |
| paper2 | 5.00 | 5.00 | 4.50 | 4.83 |
| paper3 | 5.00 | 5.00 | 5.00 | 5.00 |

## Big files

`paper9/insight_#18/Question1/phago_sub.h5ad` (41M) is agent scratch — gitignored, delete if the
scratch isn't needed.
