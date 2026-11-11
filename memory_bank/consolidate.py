#!/usr/bin/env python3
"""Curator (run weekly/hourly): raw interaction pointers -> lessons in memory_blob.jsonl.

run [--dry-run]  read interactions.jsonl + the transcript turns around each, ask Claude which hold a
                 reusable lesson. New lesson -> tier 2. Repeat of a stored lesson -> count+1 (2 repeats -> tier 1).
                 Processed rows move to interactions_archive/<date>.jsonl.
review           list tier-0 candidates (tier 1, count >= 4) and the store summary
approve <id>     put a lesson into egad/CLAUDE.md (tier 0, capped)
Self-test: selftest
"""
import argparse
import datetime
import json
import subprocess
import tempfile
from pathlib import Path

import memory_blob as mb

DIR = Path(__file__).parent
LOG, ARCHIVE = DIR / "interactions.jsonl", DIR / "interactions_archive"
MODEL, BATCH, WINDOW, TURN_CLIP, TIER0_COUNT = "sonnet", 10, 5, 600, 4

PROMPT = """You curate lessons for a Claude Code data-analysis assistant from the user's replies.
For each interaction below (the user's message at the marked turn, with surrounding turns), decide whether it
holds a REUSABLE lesson: a correction, a preference, or a confirmed approach that would change how the assistant
works on a different task. Skip approvals, questions, chatter, and anything specific to one run.

TAGS (exactly one; never invent): {tags}

STORED LESSONS:
{lessons}

INTERACTIONS:
{interactions}

Return ONLY a JSON list, one object per interaction worth acting on:
{{"i": <number>, "action": "add" | "duplicate", "id": "<stored lesson id, for duplicate>",
  "issue_tag": "<tag>", "keywords": ["3-6 words likely to appear in a future prompt where this applies"],
  "lesson": "Situation: <one sentence>. Lesson: <the rule>. (under 90 words)",
  "important": <true only if the user explicitly says always/never/remember>}}"""


def human_turns(path: str) -> list:
    """[(role, text)] for human messages and assistant text, in order (tool traffic dropped)."""
    out = []
    try:
        for line in open(path):
            d = json.loads(line)
            m = d.get("message") or {}
            c = m.get("content")
            t = c if isinstance(c, str) else "\n".join(b.get("text", "") for b in c or [] if b.get("type") == "text")
            if d.get("type") in ("user", "assistant") and t.strip():
                out.append((d["type"], t.strip()))
    except (OSError, json.JSONDecodeError):
        pass
    return out


def context(rec: dict) -> str:
    """Transcript turns around the user's message; falls back to the logged snippet."""
    turns = human_turns(rec.get("transcript_path", ""))
    users = [i for i, (r, _) in enumerate(turns) if r == "user"]
    n = int(rec.get("turn") or 0)
    if 1 <= n <= len(users):
        at = users[n - 1]
        lo, hi = max(0, at - 2 * WINDOW), min(len(turns), at + 2 * WINDOW + 1)
        return "\n".join(f"{'>>> ' if i == at else ''}{turns[i][0].upper()}: {turns[i][1][:TURN_CLIP]}" for i in range(lo, hi))
    return f"ASSISTANT: {rec.get('prev_assistant', '')[:TURN_CLIP]}\n>>> USER: {rec.get('user', '')}"


def call_llm(prompt: str) -> str:
    r = subprocess.run(["claude", "-p", "--model", MODEL, "--tools", "", "--setting-sources", "",
                        "--disable-slash-commands", "--no-session-persistence"],
                       input=prompt, capture_output=True, text=True, timeout=600, cwd=tempfile.gettempdir())
    if r.returncode:
        raise RuntimeError(f"claude -p failed: {r.stderr[:500]}")
    return r.stdout


def parse_list(text: str) -> list:
    a, b = text.find("["), text.rfind("]")
    return json.loads(text[a:b + 1]) if a >= 0 and b > a else []


def run(dry: bool = False, llm=call_llm) -> None:
    lines = [l for l in LOG.read_text().splitlines() if l.strip()] if LOG.exists() else []
    rows = [json.loads(l) for l in lines]
    tags = "; ".join(f"{k}: {v}" for k, v in mb.load_tags().items())
    for off in range(0, len(rows), BATCH):
        batch = rows[off:off + BATCH]
        known = "\n".join(f"[{e['id']}] {e['lesson']}" for e in mb.read_all()) or "(none)"
        inter = "\n\n".join(f"--- #{k}\n{context(r)}" for k, r in enumerate(batch, off))
        for d in parse_list(llm(PROMPT.format(tags=tags, lessons=known, interactions=inter))):
            try:
                src = batch[d["i"] - off]
                if d["action"] == "duplicate":
                    print(f"dup {d['id']}:", "(dry)" if dry else f"now x{mb.bump(d['id'])['count']}")
                else:
                    tier = 1 if d.get("important") else 2
                    print(f"add t{tier} {d['issue_tag']} {d['keywords']}: {d['lesson']}")
                    if not dry:
                        mb.add(d["issue_tag"], d["keywords"], d["lesson"], src.get("session_id", "")[:8], tier)
            except (KeyError, IndexError, ValueError, TypeError) as e:
                print(f"skipped {d}: {e}")
    print(f"{len(rows)} interactions processed")
    if dry or not rows:
        return
    ARCHIVE.mkdir(exist_ok=True)
    with (ARCHIVE / f"{datetime.date.today()}.jsonl").open("a") as f:
        f.writelines(l + "\n" for l in lines)
    LOG.write_text("".join(l + "\n" for l in LOG.read_text().splitlines()[len(lines):] if l.strip()))


def review() -> None:
    es = mb.read_all()
    print({t: sum(e["tier"] == t for e in es) for t in (0, 1, 2)}, "(tier: n)")
    for e in es:
        if e["tier"] == 1 and e["count"] >= TIER0_COUNT:
            print(f"tier-0 candidate [{e['id']}] x{e['count']}: {e['lesson']}")


def _demo() -> None:
    import os
    global LOG, ARCHIVE
    saved = LOG, ARCHIVE, mb.BLOB_FILE, mb.CLAUDE_MD
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        tr = t / "s.jsonl"
        tr.write_text("".join(json.dumps(x) + "\n" for x in [
            {"type": "user", "message": {"content": "run it"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "ran with python"}]}},
            {"type": "user", "message": {"content": "no, always use singularity"}}]))
        assert "ran with python" in context({"transcript_path": str(tr), "turn": 2}) and ">>> USER: no, always" in context({"transcript_path": str(tr), "turn": 2})
        LOG, ARCHIVE, mb.BLOB_FILE, mb.CLAUDE_MD = t / "i.jsonl", t / "a", t / "b.jsonl", t / "CLAUDE.md"
        mb.CLAUDE_MD.write_text("# x\n")
        LOG.write_text(json.dumps({"session_id": "abcdefghij", "turn": 2, "transcript_path": str(tr)}) + "\n")
        fake = lambda p: json.dumps([{"i": 0, "action": "add", "issue_tag": "compute-env", "keywords": ["python", "singularity", "run"],
                                      "lesson": "Situation: ran python bare. Lesson: always run through singularity."}])
        run(llm=fake)
        e = mb.read_all()[0]
        assert e["tier"] == 2 and not LOG.read_text() and list(ARCHIVE.glob("*.jsonl"))
        run_dup = lambda p: json.dumps([])
        mb.bump(e["id"]); assert mb.read_all()[0]["tier"] == 1 and mb.match("run python")[0]["id"] == e["id"]
        mb.promote_tier0(e["id"]); assert "[L1]" in mb.CLAUDE_MD.read_text() and mb.read_all()[0]["tier"] == 0 and not mb.match("run python")
    LOG, ARCHIVE, mb.BLOB_FILE, mb.CLAUDE_MD = saved
    print("ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "review", "approve", "selftest"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"run": lambda: run(a.dry_run), "review": review, "approve": lambda: mb.promote_tier0(a.id), "selftest": _demo}[a.cmd]()
