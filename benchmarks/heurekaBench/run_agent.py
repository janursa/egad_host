"""Run an agent on sc-HeurekaBench open-ended questions; write scHeurekaBench-style results.

Agents: bare claude (`claude -p`, no EGAD scaffolding) or egad (`/egad` launched in egad/, no expert).
"""
import argparse
import os
import json
import re
import subprocess
import sys
from pathlib import Path

from prompts import egad_suffix, env_system_prompt, oe_agentic_prompt

HERE = Path(__file__).resolve().parent
DEFAULT_DATASET = HERE.parents[1] / "external/heurekaBench/scheurekabench/benchmark/oeq_lite.json"
DEFAULT_DATA_ROOT = Path("/vol/projects/jnourisa/egad/external/scHeurekaBench/scheurekabench")
EGAD_DIR = HERE.parents[2] / "egad"
DEFAULT_PYTHON = "/home/jnourisa/miniconda3/envs/py10/bin/python"

# claude -p bills this token (egad_host/.env), not the machine's saved login
for _l in (HERE.parents[1] / ".env").read_text().splitlines():
    if _l.startswith("CLAUDE_CODE_OAUTH_TOKEN="):
        os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = _l.split("=", 1)[1].strip()

QA_RE = r"\*\*Question(\d+):\*\*\s*(.*?)\s*\*\*Answer\1:\*\*\s*(.*?)(?=\s*\*\*Question\d+:|\Z)"


def parse_oe(text):
    """{'Question1': question_text} — answers are ground truth, not shown to the agent."""
    return {f"Question{n}": q.strip() for n, q, _ in re.findall(QA_RE, text, re.DOTALL)}


def tasks(dataset, data_root, paper=None, insight=None, limit=None):
    out = []
    for p_id, p in json.load(open(dataset)).items():
        if paper and p_id != paper:
            continue
        for i_id, ins in p.items():
            if insight and i_id != insight:
                continue
            if "oe_question" not in ins:
                continue
            data = "\n\n".join(
                f"Path: {data_root / rel}\nDescription: {desc}" for rel, desc in ins["data"].items()
            )
            for q_id, q in parse_oe(ins["oe_question"]).items():
                out.append((p_id, i_id, q_id, q, data))
    return out[:limit] if limit else out


def run_claude(prompt, workdir, model, python, timeout):
    cmd = [
        "claude", "-p", prompt,
        "--model", model,
        "--allowedTools", "Bash,Read,Write,Glob,Grep",
        "--dangerously-skip-permissions",
        "--add-dir", str(DEFAULT_DATA_ROOT),
        "--append-system-prompt", env_system_prompt.format(python=python),
    ]
    r = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=timeout)
    return r.stdout + ("\n[stderr]\n" + r.stderr if r.returncode else "")


def run_egad(prompt, model, timeout):
    cmd = [
        "claude", "-p", "/egad " + prompt,
        "--model", model,
        "--dangerously-skip-permissions",
        "--add-dir", str(DEFAULT_DATA_ROOT),
    ]
    env = {**os.environ, "EGAD_ANALYSIS_DIR": str(DEFAULT_DATA_ROOT)}  # lets the read hook reach benchmark data
    r = subprocess.run(cmd, cwd=EGAD_DIR, env=env, capture_output=True, text=True, timeout=timeout)
    return r.stdout + ("\n[stderr]\n" + r.stderr if r.returncode else "")


def extract_solution(text):
    m = re.findall(r"<solution>(.*?)</solution>", text, re.DOTALL)
    return m[-1].strip() if m else None


def main(args):
    todo = tasks(args.dataset, args.data_root, args.paper, args.insight, args.limit)
    if args.dry_run:
        for p, i, q, question, _ in todo:
            print(f"{p} | {i} | {q} | {question[:90]}")
        return

    out_root = Path(args.output_dir)
    results = json.loads((out_root / "processed_results.json").read_text()) if (out_root / "processed_results.json").exists() else {}

    for p_id, i_id, q_id, question, data in todo:
        wd = out_root / p_id / i_id.replace(" ", "_") / q_id
        wd.mkdir(parents=True, exist_ok=True)
        if (wd / "output.txt").exists() and not args.overwrite:
            print(f"skip (exists): {wd}")
        else:
            prompt = oe_agentic_prompt.format(data_path=data, question=question)
            if args.agent == "egad":
                task = f"heureka_{args.tag}_{p_id}_{i_id.split('#')[-1]}_{q_id}".lower()
                prompt += egad_suffix.format(task=task)
            (wd / "prompt.txt").write_text(prompt)
            print(f"running: {p_id} | {i_id} | {q_id}", flush=True)
            out = run_egad(prompt, args.model, args.timeout) if args.agent == "egad" else run_claude(prompt, wd, args.model, args.python, args.timeout)
            (wd / "output.txt").write_text(out)

        answer = extract_solution((wd / "output.txt").read_text())
        if answer is None:
            print(f"  !! no <solution> in {wd/'output.txt'}")
            continue
        results.setdefault(p_id, {}).setdefault(i_id, {})[q_id] = answer

    (out_root / "processed_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"\nresults: {out_root / 'processed_results.json'}")


def selfcheck():
    txt = "**Question1:** What changed?\n\n**Answer1:** A lot.\n\n**Question2:** And here?\n\n**Answer2:** Less."
    assert parse_oe(txt) == {"Question1": "What changed?", "Question2": "And here?"}, parse_oe(txt)
    assert extract_solution("noise <solution>a</solution> more <solution> b </solution>") == "b"
    print("ok")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", default=DEFAULT_DATASET)
    p.add_argument("--data_root", type=Path, default=DEFAULT_DATA_ROOT)
    p.add_argument("--output_dir", default=str(HERE.parents[1] / "output/heurekaBench/bare_claude"))
    p.add_argument("--model", default="opus")
    p.add_argument("--agent", choices=["bare", "egad"], default="bare")
    p.add_argument("--tag", default="r1", help="egad task-name tag, keeps repeat runs apart in egad/temp/")
    p.add_argument("--python", default=DEFAULT_PYTHON)
    p.add_argument("--paper")
    p.add_argument("--insight")
    p.add_argument("--limit", type=int)
    p.add_argument("--timeout", type=int, default=7200)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--dry_run", "--dry-run", dest="dry_run", action="store_true")
    p.add_argument("--selfcheck", action="store_true")
    a = p.parse_args()
    selfcheck() if a.selfcheck else main(a)
