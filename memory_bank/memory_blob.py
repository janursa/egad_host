#!/usr/bin/env python3
"""Lesson store: memory_blob.jsonl. One lesson per line:
{id, issue_tag, keywords[3-6], tier 0|1|2, count, task, date, lesson}
tier 0 = in egad/CLAUDE.md (capped, needs approval); 1 = retrieved by keyword; 2 = parked, promoted by repetition.
"""
import argparse
import datetime
import json
import os
import re
from pathlib import Path

DIR = Path(__file__).parent
TAGS_FILE = DIR / "issue_tags.json"
BLOB_FILE = DIR / "memory_blob.jsonl"
CLAUDE_MD = Path(os.environ.get("EGAD_CLAUDE_MD", DIR.parent.parent / "egad" / "CLAUDE.md"))
MAX_WORDS, MAX_TIER0 = 100, 25
BEGIN, END = "<!-- memory:tier0 -->", "<!-- /memory:tier0 -->"


def load_tags() -> dict:
    return json.loads(TAGS_FILE.read_text())


def validate(issue_tag: str, keywords: list, lesson: str) -> None:
    if issue_tag not in load_tags():
        raise ValueError(f"Unknown issue_tag '{issue_tag}'. Known: {sorted(load_tags())}.")
    if not 3 <= len(keywords) <= 6 or not all(isinstance(k, str) and k.strip() for k in keywords):
        raise ValueError("keywords: 3-6 non-empty trigger words required.")
    low = lesson.lower()
    if "situation" not in low or "lesson" not in low:
        raise ValueError("lesson must have 'Situation: ... Lesson: ...'.")
    if len(lesson.split()) >= MAX_WORDS:
        raise ValueError(f"lesson too long (max {MAX_WORDS} words).")


def read_all() -> list:
    if not BLOB_FILE.exists():
        return []
    return [json.loads(l) for l in BLOB_FILE.read_text().splitlines() if l.strip()]


def write_all(entries: list) -> None:
    tmp = BLOB_FILE.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(e) + "\n" for e in entries))
    tmp.replace(BLOB_FILE)


def add(issue_tag: str, keywords: list, lesson: str, task: str = "", tier: int = 2, count: int = 1) -> dict:
    validate(issue_tag, keywords, lesson)
    entries = read_all()
    e = {"id": "L%d" % (max([int(x["id"][1:]) for x in entries] or [0]) + 1), "issue_tag": issue_tag,
         "keywords": [k.lower().strip() for k in keywords], "tier": tier, "count": count, "task": task,
         "date": datetime.date.today().isoformat(), "lesson": lesson}
    write_all(entries + [e])
    return e


def bump(lesson_id: str) -> dict:
    """Same lesson seen again: count+1; tier 2 -> 1 at 2 repeats. Tier 0 is never set here (needs approval)."""
    entries = read_all()
    for e in entries:
        if e["id"] == lesson_id:
            e["count"] += 1
            if e["tier"] == 2 and e["count"] >= 2:
                e["tier"] = 1
            write_all(entries)
            return e
    raise KeyError(lesson_id)


def match(prompt: str, k: int = 5, exclude=()) -> list:
    """Tier-1 lessons with >=1 keyword in the prompt, best (most hits, then most repeated) first."""
    words = set(re.findall(r"[a-z0-9_+-]+", prompt.lower()))
    low = prompt.lower()
    scored = []
    for e in read_all():
        if e["tier"] != 1 or e["id"] in exclude:
            continue
        hits = sum((kw in words) if " " not in kw else (kw in low) for kw in e["keywords"])
        if hits:
            scored.append((hits, e["count"], e))
    scored.sort(key=lambda t: t[:2], reverse=True)
    return [e for *_, e in scored[:k]]


def promote_tier0(lesson_id: str) -> None:
    """Approved: lesson goes into the marked block of egad/CLAUDE.md (capped)."""
    entries = read_all()
    e = next(x for x in entries if x["id"] == lesson_id)
    text = CLAUDE_MD.read_text()
    if BEGIN not in text:
        text = text.rstrip("\n") + f"\n\n## Learned rules\n{BEGIN}\n{END}\n"
    head, rest = text.split(BEGIN)
    body, tail = rest.split(END)
    lines = [l for l in body.strip().splitlines() if l.strip()]
    if len(lines) >= MAX_TIER0:
        raise ValueError(f"tier 0 full ({MAX_TIER0} lines) — demote one first.")
    lines.append(f"- [{e['id']}] {e['lesson']}")
    CLAUDE_MD.write_text(head + BEGIN + "\n" + "\n".join(lines) + "\n" + END + tail)
    e["tier"] = 0
    write_all(entries)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--issue-tag", required=True); a.add_argument("--keywords", required=True)
    a.add_argument("--lesson", required=True); a.add_argument("--task", default=""); a.add_argument("--tier", type=int, default=1)
    t = sub.add_parser("add-tag"); t.add_argument("tag"); t.add_argument("description")
    sub.add_parser("list")
    m = sub.add_parser("match"); m.add_argument("prompt")
    p = sub.add_parser("tier0"); p.add_argument("id")
    args = ap.parse_args()
    if args.cmd == "add":
        print(add(args.issue_tag, args.keywords.split(","), args.lesson, args.task, args.tier))
    elif args.cmd == "add-tag":
        tags = load_tags(); tags[args.tag] = args.description
        TAGS_FILE.write_text(json.dumps(tags, indent=2) + "\n")
    elif args.cmd == "list":
        for e in read_all():
            print(f"[{e['id']}] t{e['tier']} x{e['count']} {e['issue_tag']} {e['keywords']}: {e['lesson']}")
    elif args.cmd == "match":
        for e in match(args.prompt):
            print(f"[{e['id']}] {e['lesson']}")
    elif args.cmd == "tier0":
        promote_tier0(args.id)


if __name__ == "__main__":
    main()
