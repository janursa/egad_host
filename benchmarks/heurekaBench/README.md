# sc-HeurekaBench harness

Run an agent on the sc-HeurekaBench open-ended questions and score it with the paper's own
 G-Eval judge. Paper baselines to compare against: `paper_baselines.md`.

## Inputs

| Input | Default | Note |
|---|---|---|
| Question set | `../../external/heurekaBench/scheurekabench/benchmark/oeq_lite.json` | 22 OEQs, datasets < 750 MB — the split of Table 1. `oeq.json` (50) and `oeq_tu.json` (12) also work. |
| Dataset root | `/vol/projects/jnourisa/egad/external/scHeurekaBench/scheurekabench` | holds `benchmark/scdata/paperN/data/*.h5ad`; the json's `data` keys are relative to it |
| Agent prompt | `prompts.py:oe_agentic_prompt` | verbatim from heurekaBench (`run_biomni/biomni_prompts`) |
| Judge prompt | `../../external/heurekaBench/scheurekabench/geval_prompts` | imported, not copied; run on `claude -p --model opus` |
| Python for the agent | `/home/jnourisa/miniconda3/envs/py10/bin/python` | scanpy/anndata; passed to the agent via `--append-system-prompt` |

## Run

```bash
# list what would run
python run_agent.py --dry_run

# bare claude on one question
python run_agent.py --paper paper9 --insight "insight #14" --limit 1

# whole lite split
python run_agent.py --model opus

# score (writes next to the results json)
python score.py --results_json ../../temp/heurekaBench/bare_claude/processed_results.json
```

`run_agent.py` flags: `--dataset --data_root --output_dir --model --python --paper --insight
--limit --timeout --overwrite --dry_run --selfcheck`. Existing answers are skipped unless
`--overwrite`, so a killed run resumes.

Each question gets its own working directory; the agent runs there with Bash/Read/Write/Glob/Grep
and read access to the dataset root, so its scratch scripts stay with its answer.

## Outputs

Under `--output_dir` (default `temp/heurekaBench/bare_claude/`):

```
<paper>/<insight>/<QuestionN>/prompt.txt      prompt sent to the agent
<paper>/<insight>/<QuestionN>/output.txt      full agent transcript, answer in <solution> tags
<paper>/<insight>/<QuestionN>/*.py, *.csv     whatever the agent wrote while analysing
processed_results.json                        {paper: {insight: {QuestionN: answer}}}
oe_evaluation_results.csv                     per-question score 1-5 + GT + judge explanation (score.py)
```

`score.py` also prints the mean correctness — the number comparable to `paper_baselines.md`.

## Runs so far

| Agent | Split | n | Mean correctness |
|---|---|---|---|
| bare claude (opus) | oeq_lite, paper9 / insight #14 / Q1 | 1 | 5.0 |
| bare claude (sonnet) | oeq_lite, full | 22 | 3.50 |

Sonnet fact tally: PRESENT 35 / PARTIAL 15 / MISSING 18 / INCORRECT 3.
2/22 questions first returned no `<solution>` (agent backgrounded a computation and ended its
turn); both answered on a plain retry.
