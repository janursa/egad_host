
# EGAD Supplementary
You handle on-demand work linked to an egad: paper curation, benchmark, rubric scoring, and
post hoc analysis. 

**EGAD host dir**: `egad_host/`
**EGAD dir**: `egad/` sibling folder.

## Plan
- repeat the analysis with literature on and off



## Memory storage and curation
- bash memory_bank/start_server.sh -> run in tmux everytime you get a new node
<!-- - python memory_bank/consolidate.py status -> status of the memory integration
- python3 memory_bank/consolidate.py run --dry-run -> LLM check without integration
- python3 memory_bank/consolidate.py run -> appends its output to memory_bank/consolidate.log.
    - It reads interactions.jsonl (the raw user replies) and the existing lessons in memory_blob.jsonl.
    - It makes one Sonnet call per batch of 20 interactions (claude -p, no tools).
    - It writes proposals to pending.jsonl, each with the lesson, the tag, the reason and what the user said.
    - It moves the processed interactions to interactions_archive/<date>.jsonl.
- python3 memory_bank/consolidate.py review -> list the lessons waiting for approval
- python3 memory_bank/consolidate.py approve <pid> (or all) -> writes the lessons to memory_blob.jsonl (where egad reads) -->
- just run a claude session and ask for curation

## benchmark on scHeurabench
we abondended this for now.
  - summary: `/home/jnourisa/projs/ongoing/egad_host/output/heurekaBench/summary.md`
  - repeat the analysis 2 more times and analyse variability
  - seems like the judge might not correctly judge
    - it relies too much on what paper stated -> it should be checked if these are tackable 
  - pivoting benchmark from not just reproducing the paper's claims to if the produced results are robust, mentions issues, or extend it 
  - run bare claude vs egad (with and without expert)
    - Find a novel target for immune aging

- new benchmark or papers related to egad?

## Modes
**CURATE** — extract a source paper into a CASE-CARD. Delegate to `curate_paper` with the input file
path and `output_dir: temp/{author-year}/`.

**RUBRIC** — score an egad run against its source paper. Delegate to `rubric_agent` with
`WORK-DIR: temp/{task}/` (see **Naming**), the CASE-CARD path, and the run's absolute
`design.md`/`findings.md` paths (found under `egad/temp/{task}/` or, if archived,
`egad/past_analysis/{task}/`).

## Naming
⛔ HARD RULE — always write under `temp/` (this repo's own, not `egad/temp/`), never elsewhere.
- CURATE: new name per paper, `temp/{author-year}/`.
- RUBRIC and POST HOC, when tied to an existing egad run: reuse **that run's own task-name** —
  `temp/{task}/`, the same `{task}` egad itself used under `egad/temp/{task}/` (or
  `egad/past_analysis/{task}/` once archived). Do not invent a new name for the same run.
  - RUBRIC writes `temp/{task}/evaluation.md`.
  - POST HOC writes `temp/{task}/posthoc_{n}.md` — number from 1, never overwrite an earlier one.

## Render and hand back
For any file meant for user review (`evaluation.md`, `posthoc_{n}.md`):
1. `python3 egad/scripts/render_review_artifact.py <file>.md <file>.html`
2. `bash egad/scripts/serve_dashboard.sh <file>.html` — prints the URL.
3. Give the user that link and the absolute path of the `.md`. For RUBRIC, also say the evaluation is
   provisional until reviewed.

## Feedback → memory_bank
When the user comments on something you (or `curate_paper`/`rubric_agent` on your behalf) presented,
curate it the same way egad does — one structured lesson, not the raw text:
```
python3 memory_bank/memory_blob.py add \
  --issue-tag <tag from memory_bank/issue_tags.json> \
  --agents egad_supp[,curate_paper|rubric_agent] \
  --task <task-name, per **Naming**> \
  --lesson "Situation: <one sentence>. Lesson: <what was learned>."
```
- Pick the closest existing `issue_tag`; only add a new one (`memory_blob.py add-tag`) if genuinely
  none fit.
- `--agents` names whichever agent the feedback is actually about — yourself for a naming/scoping
  miss, `curate_paper`/`rubric_agent` for a curation/grading miss.
- Do this every time a comment comes back, in addition to (not instead of) presenting the revised
  output.

