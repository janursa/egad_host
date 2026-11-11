"""Score agent answers with the scHeurekaBench G-Eval judge, run on Claude (opus).

Judge prompt is imported verbatim from external/heurekaBench/scheurekabench/geval_prompts.
The vendored evaluate_agent_answer.py is OpenAI-only (it logprob-weights the rating);
Claude exposes no logprobs, so the rating is the plain integer 1-5.
Writes oe_evaluation_results.csv next to the results json.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from statistics import mean

BENCH = Path(__file__).resolve().parents[2] / "external/heurekaBench/scheurekabench"
sys.path.insert(0, str(BENCH))
from geval_prompts import eval_prompts  # noqa: E402

# claude -p bills this token (egad_host/.env), not the machine's saved login
for _l in (Path(__file__).resolve().parents[2] / ".env").read_text().splitlines():
    if _l.startswith("CLAUDE_CODE_OAUTH_TOKEN="):
        __import__("os").environ["CLAUDE_CODE_OAUTH_TOKEN"] = _l.split("=", 1)[1].strip()

QA_RE = r"\*\*Question(\d+):\*\*\s*(.*?)\s*\*\*Answer\1:\*\*\s*(.*?)(?=\s*\*\*Question\d+:|\Z)"

# The paper's judge emits only <rating>, which says nothing about *why*. Replacing just the
# output-format block (rubric untouched) makes it show the per-fact labels it already reasons
# about. --paper_format restores the original, rating-only output.
FACTS_FMT = """Output Format:
- First, inside <facts></facts>, one line per GT fact:
  F<i> | PRESENT or PARTIAL or MISSING or INCORRECT | <the GT fact, short> | <what in the answer supports it, or why not>
- Then any contradictions inside <contradictions></contradictions>, one per line, or "none".
- Then the numerical rating wrapped in <rating></rating> tags.
- No other text.
Example:
<facts>
F1 | PRESENT | immune cells more than double | 9.2%->21.5%, 2.3-fold, p=4e-4
F2 | MISSING | lymphocytes increase most | not addressed
</facts>
<contradictions>none</contradictions>
<rating>3</rating>
Your Response:
"""


def parse_oe(text):
    return {f"Question{n}": {"question": q.strip(), "answer": a.strip()}
            for n, q, a in re.findall(QA_RE, text, re.DOTALL)}


def judge(prompt, system, model, timeout=900):
    r = subprocess.run(["claude", "-p", prompt, "--model", model,
                        "--append-system-prompt", system],
                       capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError(r.stderr[-2000:])
    return r.stdout


def facts_of(text):
    m = re.findall(r"<facts>(.*?)</facts>", text, re.DOTALL)
    return m[-1].strip() if m else ""


def label_counts(facts):
    labs = [l.split("|")[1].strip().upper() for l in facts.splitlines() if l.count("|") >= 2]
    return {k: labs.count(k) for k in ("PRESENT", "PARTIAL", "MISSING", "INCORRECT")}


def score_of(text):
    m = re.findall(r"<rating>(\d+)</rating>", text)
    return float(m[-1]) if m else 0.0


def selfcheck():
    assert parse_oe("**Question1:** q? **Answer1:** a.") == {"Question1": {"question": "q?", "answer": "a."}}
    assert score_of("<explanation>x</explanation><rating>4</rating>") == 4.0
    assert score_of("no rating") == 0.0
    f = facts_of("<facts>\nF1 | PRESENT | a | b\nF2 | MISSING | c | d\n</facts><rating>3</rating>")
    assert label_counts(f) == {"PRESENT": 1, "PARTIAL": 0, "MISSING": 1, "INCORRECT": 0}, label_counts(f)
    print("ok")


def main(a):
    template, system = eval_prompts.get_g_eval_prompt(method="basic")
    if not a.paper_format:
        template = template[:template.index("Output Format:")] + FACTS_FMT
    dataset = json.loads(Path(a.dataset).read_text())
    results = json.loads(Path(a.results_json).read_text())
    out_csv = Path(a.results_json).parent / "oe_evaluation_results.csv"
    rows, scores = [], []

    for p_id, p_dict in dataset.items():
        for i_id, i_dict in p_dict.items():
            for q_id, q in parse_oe(i_dict.get("oe_question", "")).items():
                pred = results.get(p_id, {}).get(i_id, {}).get(q_id)
                if not pred:
                    print(f"Missing prediction for {p_id} - {i_id} - {q_id}, skipping.")
                    continue
                print(f"Evaluating {p_id} - {i_id} - {q_id}...")
                resp = judge(template.format(answer=pred.strip(), gt_answer=q["answer"]),
                             system, a.judge_model)
                s, facts = score_of(resp), facts_of(resp)
                contr = re.findall(r"<contradictions>(.*?)</contradictions>", resp, re.DOTALL)
                scores.append(s)
                print(f"  score {s:.0f}  {label_counts(facts)}")
                rows.append({"p_id": p_id, "i_id": i_id, "q_id": q_id,
                             "question": q["question"], "prediction": pred.strip(),
                             "ground_truth": q["answer"], "score": s, "facts": facts,
                             "contradictions": contr[0].strip() if contr else "",
                             **label_counts(facts)})

    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    print(f"Final mean score: {mean(scores) if scores else 0.0:.4f}  (n={len(scores)})")
    if not a.paper_format and len(df):
        print("GT facts:", df[["PRESENT", "PARTIAL", "MISSING", "INCORRECT"]].sum().to_dict())
    print(f"Wrote {out_csv.resolve()}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results_json")
    p.add_argument("--dataset", default=str(BENCH / "benchmark/oeq_lite.json"))
    p.add_argument("--judge_model", default="opus")
    p.add_argument("--paper_format", action="store_true", help="rating-only judge output, exactly as the paper")
    p.add_argument("--selfcheck", action="store_true")
    a = p.parse_args()
    if a.selfcheck:
        selfcheck()
    else:
        main(a)
