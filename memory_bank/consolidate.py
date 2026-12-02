#!/usr/bin/env python3
"""Curator (run weekly/hourly): raw interaction pointers -> lessons in memory_blob.jsonl.

run [--dry-run]  1. interactions.jsonl + transcript turns -> candidates.jsonl (store untouched; rows archived)
group            2. all candidates + stored lessons -> merged, themed proposals.json (shown for review)
commit [--drop P2,P5]  3. proposals -> memory_blob.jsonl (new: tier 2, or 1 if >=2 repeats / "always"; duplicate: count+1)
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
CANDS, PROPOSALS = DIR / "candidates.jsonl", DIR / "proposals.json"
MODEL, BATCH, WINDOW, TURN_CLIP, TIER0_COUNT = "sonnet", 10, 5, 600, 4

PROMPT = """You extract lessons for a Claude Code data-analysis assistant from the user's replies.
For each interaction below (the user's message at the marked turn, with surrounding turns), decide whether it
holds a REUSABLE lesson: a correction, a preference, or a confirmed approach that would change how the assistant
works on a different task. Skip approvals, questions, chatter, and anything specific to one run.

TAGS (exactly one; never invent): {tags}

INTERACTIONS:
{interactions}

Return ONLY a JSON list, one object per DISTINCT lesson (same lesson in several interactions -> one object, all numbers in "i"):
{{"i": [<number>, ...], "issue_tag": "<tag>", "keywords": ["3-6 words likely to appear in a future prompt where this applies"],
  "lesson": "Situation: <one sentence>. Lesson: <the rule>. (under 90 words)",
  "important": <true only if the user explicitly says always/never/remember>}}"""

GROUP_PROMPT = """Below are candidate lessons (C#) and already-stored lessons (L#) for a coding/data-analysis assistant.
1. Merge candidates that express the same rule into one (best wording, union of keywords, 3-6 keywords).
2. If a candidate repeats a stored lesson, mark it a duplicate of that L#.
3. Put the results into 3-8 named themes.

STORED:
{stored}

CANDIDATES:
{cands}

Return ONLY JSON: [{{"theme": "<name>", "items": [{{"from": ["C1","C3"], "action": "add" | "duplicate", "id": "<L#, duplicate only>",
 "issue_tag": "<tag from: {tags}>", "keywords": [...], "lesson": "Situation: ... Lesson: ... (under 90 words)"}}]}}]"""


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
        raise RuntimeError(f"claude -p failed: {(r.stderr or r.stdout)[:500]}")
    return r.stdout


def parse_list(text: str) -> list:
    a, b = text.find("["), text.rfind("]")
    return json.loads(text[a:b + 1]) if a >= 0 and b > a else []


def read_jsonl(p: Path) -> list:
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def write_jsonl(p: Path, rows: list) -> None:
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))


def run(dry: bool = False, llm=call_llm) -> None:
    """Step 1: interactions -> candidates.jsonl (the store is not touched)."""
    lines = [l for l in LOG.read_text().splitlines() if l.strip()] if LOG.exists() else []
    rows = [json.loads(l) for l in lines]
    tags = "; ".join(f"{k}: {v}" for k, v in mb.load_tags().items())
    cands = read_jsonl(CANDS)
    new = []
    for off in range(0, len(rows), BATCH):
        batch = rows[off:off + BATCH]
        inter = "\n\n".join(f"--- #{k}\n{context(r)}" for k, r in enumerate(batch, off))
        for d in parse_list(llm(PROMPT.format(tags=tags, interactions=inter))):
            try:
                ids = d["i"] if isinstance(d["i"], list) else [d["i"]]
                mb.validate(d["issue_tag"], d["keywords"], d["lesson"])
                new.append({"cid": "C%d" % (len(cands) + len(new) + 1), "n": len(ids), "important": bool(d.get("important")),
                            "session": batch[ids[0] - off].get("session_id", "")[:8], "issue_tag": d["issue_tag"],
                            "keywords": d["keywords"], "lesson": d["lesson"]})
            except (KeyError, IndexError, ValueError, TypeError) as e:
                print(f"skipped {d}: {e}")
    for c in new:
        print(f"{c['cid']} x{c['n']} {c['issue_tag']}: {c['lesson']}")
    print(f"{len(rows)} interactions -> {len(new)} candidates")
    if dry or not rows:
        return
    write_jsonl(CANDS, cands + new)
    ARCHIVE.mkdir(exist_ok=True)
    with (ARCHIVE / f"{datetime.date.today()}.jsonl").open("a") as f:
        f.writelines(l + "\n" for l in lines)
    LOG.write_text("")


def group(llm=call_llm) -> None:
    """Step 2: all candidates + stored lessons -> merged, grouped proposals.json (for review)."""
    cands = read_jsonl(CANDS)
    if not cands:
        return print("no candidates")
    tags = "; ".join(mb.load_tags())
    stored = "\n".join(f"[{e['id']}] {e['lesson']}" for e in mb.read_all()) or "(none)"
    txt = "\n".join(f"[{c['cid']}] (x{c['n']}, {c['issue_tag']}) {c['lesson']}" for c in cands)
    groups = parse_list(llm(GROUP_PROMPT.format(stored=stored, cands=txt, tags=tags)))
    by = {c["cid"]: c for c in cands}
    n = 0
    for g in groups:
        for it in g["items"]:
            src = [by[c] for c in it["from"] if c in by]
            it["count"] = sum(c["n"] for c in src)
            it["important"] = any(c["important"] for c in src)
            it["session"] = src[0]["session"] if src else ""
            n += 1
            it["pid"] = f"P{n}"
    json.dump(groups, open(PROPOSALS, "w"), indent=1)
    for g in groups:
        print(f"\n## {g['theme']}")
        for it in g["items"]:
            tier = 1 if it["important"] or it["count"] >= 2 else 2
            tgt = f"dup of {it['id']}" if it["action"] == "duplicate" else f"new t{tier}"
            print(f"[{it['pid']}] {tgt} x{it['count']} {it['issue_tag']} {it['keywords']}\n    {it['lesson']}")
    print(f"\n{len(cands)} candidates -> {n} proposals in {PROPOSALS.name}. Drop with: commit --drop P2,P5")


def commit(drop=()) -> None:
    """Step 3: write proposals (minus dropped) to the store; duplicates bump the stored lesson. Clears staging."""
    for g in json.load(open(PROPOSALS)):
        for it in g["items"]:
            if it["pid"] in drop:
                continue
            if it["action"] == "duplicate":
                for _ in range(it["count"]):
                    mb.bump(it["id"])
            else:
                mb.add(it["issue_tag"], it["keywords"], it["lesson"], it["session"],
                       1 if it["important"] or it["count"] >= 2 else 2, it["count"])
    CANDS.unlink(missing_ok=True)
    PROPOSALS.unlink(missing_ok=True)
    print("committed;", len(mb.read_all()), "lessons in store")


def review() -> None:
    es = mb.read_all()
    print({t: sum(e["tier"] == t for e in es) for t in (0, 1, 2)}, "(tier: n)")
    for e in es:
        if e["tier"] == 1 and e["count"] >= TIER0_COUNT:
            print(f"tier-0 candidate [{e['id']}] x{e['count']}: {e['lesson']}")


def _demo() -> None:
    global LOG, ARCHIVE, CANDS, PROPOSALS
    saved = LOG, ARCHIVE, CANDS, PROPOSALS, mb.BLOB_FILE, mb.CLAUDE_MD
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        tr = t / "s.jsonl"
        tr.write_text("".join(json.dumps(x) + "\n" for x in [
            {"type": "user", "message": {"content": "run it"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "ran with python"}]}},
            {"type": "user", "message": {"content": "no, always use singularity"}}]))
        assert "ran with python" in context({"transcript_path": str(tr), "turn": 2}) and ">>> USER: no, always" in context({"transcript_path": str(tr), "turn": 2})
        LOG, ARCHIVE, CANDS, PROPOSALS, mb.BLOB_FILE, mb.CLAUDE_MD = t / "i.jsonl", t / "a", t / "c.jsonl", t / "p.json", t / "b.jsonl", t / "CLAUDE.md"
        mb.CLAUDE_MD.write_text("# x\n")
        LOG.write_text(json.dumps({"session_id": "abcdefghij", "turn": 2, "transcript_path": str(tr)}) + "\n")
        cand = {"i": [0, 0], "issue_tag": "compute-env", "keywords": ["python", "singularity", "run"],
                "lesson": "Situation: ran python bare. Lesson: always run through singularity."}
        run(llm=lambda p: json.dumps([cand]))
        assert len(read_jsonl(CANDS)) == 1 and not mb.read_all() and not LOG.read_text()
        grp = [{"theme": "compute", "items": [{"from": ["C1"], "action": "add", "issue_tag": "compute-env", "keywords": ["python", "singularity", "run"],
                                              "lesson": "Situation: ran python bare. Lesson: always run through singularity."}]}]
        group(llm=lambda p: json.dumps(grp))
        assert json.load(open(PROPOSALS))[0]["items"][0]["count"] == 2
        commit()
        e = mb.read_all()[0]; assert e["tier"] == 1 and e["count"] == 2 and not CANDS.exists() and mb.match("run python")
        mb.promote_tier0(e["id"]); assert "[L1]" in mb.CLAUDE_MD.read_text() and not mb.match("run python")
    LOG, ARCHIVE, CANDS, PROPOSALS, mb.BLOB_FILE, mb.CLAUDE_MD = saved
    print("ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "group", "commit", "review", "approve", "selftest"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--drop", default="")
    a = ap.parse_args()
    {"run": lambda: run(a.dry_run), "group": group, "commit": lambda: commit(a.drop.split(",")), "review": review,
     "approve": lambda: mb.promote_tier0(a.id), "selftest": _demo}[a.cmd]()
