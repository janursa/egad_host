#!/usr/bin/env python3
"""Weekly: turn raw interactions.jsonl into PROPOSED lessons (pending.jsonl), then archive them.

run [--dry-run]  -> one Sonnet call per batch; writes proposals to pending.jsonl, moves the
                    processed interactions to interactions_archive/<date>.jsonl
review           -> list pending proposals
status           -> counts + last cron run
(emails jalil.nourisa@gmail.com when a non-dry run yields proposals or fails)
approve <id|all> [--tag T]  -> apply via memory_blob (add / update); --tag for needs_tag items
reject <id|all>  -> drop

Never creates tags: an interaction that fits no tag becomes a `needs_tag` proposal.
"""
import argparse
import datetime
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import memory_blob as mb

DIR = Path(__file__).parent
LOG = DIR / "interactions.jsonl"
ARCHIVE = DIR / "interactions_archive"
PENDING = DIR / "pending.jsonl"
MODEL = "sonnet"
BATCH = 20
CLIP = 3000  # chars of `presented` shown to the model

PROMPT = """You curate lessons for EGAD, an agentic platform for immunology data analysis.
Below are expert-user interactions (their reply to something EGAD presented). Decide, per interaction,
whether it holds a REUSABLE lesson for future EGAD runs.

Keep only: general methodology / domain / process rules that would change how an agent works on a
different task. Skip: approvals, questions, chatter, requests specific to one run, one-off software bugs.

TAGS (use exactly one; NEVER invent a tag):
{tags}

VALID AGENTS: {agents}

EXISTING + ALREADY-PROPOSED LESSONS:
{lessons}

INTERACTIONS:
{interactions}

Return ONLY a JSON list, one object per interaction worth acting on (omit skips):
{{"i": <interaction number>,
  "action": "add" | "update" | "duplicate" | "no_tag",
  "id": "<existing lesson id, for update/duplicate>",
  "issue_tag": "<one of TAGS; omit for no_tag>",
  "agents": ["<agent that should learn it>", ...],
  "lesson": "Situation: <one sentence>. Lesson: <the rule>.  (under 90 words; for update: the improved full text)",
  "suggested_tag": {{"tag": "...", "description": "..."}}   (no_tag only),
  "reason": "<one short sentence>"}}
Use "duplicate" if an existing lesson already covers it, "update" to sharpen an existing one,
"no_tag" if it is a real lesson but no tag fits (still write the lesson)."""


def call_llm(prompt: str) -> str:
    r = subprocess.run(
        ["claude", "-p", "--model", MODEL, "--tools", "", "--setting-sources", "",
         "--disable-slash-commands", "--no-session-persistence"],
        input=prompt, capture_output=True, text=True, timeout=600, cwd=tempfile.gettempdir())
    if r.returncode:
        raise RuntimeError(f"claude -p failed: {r.stderr[:500]}")
    return r.stdout


def parse_json_list(text: str) -> list:
    a, b = text.find("["), text.rfind("]")
    return json.loads(text[a:b + 1]) if a >= 0 and b > a else []


def fmt_interactions(batch: list, offset: int) -> str:
    out = []
    for k, r in enumerate(batch, offset):
        out.append(f"--- #{k} | task={r.get('task_id') or '?'} | stage={r.get('stage') or '?'} | agents={r.get('agents')}\n"
                   f"original task: {r.get('original_prompt', '')[:300]}\n"
                   f"EGAD presented:\n{r.get('presented', '')[:CLIP]}\n"
                   f"USER REPLY:\n{r.get('raw_text', '')}")
    return "\n\n".join(out)


def to_proposal(d: dict, batch: list, offset: int, stamp: str, n: int) -> dict | None:
    src = batch[d["i"] - offset]
    p = {"pid": f"{stamp}-{n}", "action": d["action"], "id": d.get("id"),
         "issue_tag": d.get("issue_tag"), "agents": d.get("agents") or [], "task": src.get("task_id", ""),
         "lesson": d.get("lesson", ""), "reason": d.get("reason", ""),
         "evidence": src.get("raw_text", "")[:400], "suggested_tag": d.get("suggested_tag"), "status": "pending"}
    if d["action"] == "duplicate":
        return None
    if d["action"] == "no_tag" or d.get("issue_tag") not in mb.load_tags():
        p["action"], p["status"], p["issue_tag"] = "add", "needs_tag", None
        return p
    try:
        mb.validate_entry(p["issue_tag"], p["agents"], p["lesson"])
    except ValueError as e:
        p["status"], p["reason"] = "invalid", f"{p['reason']} [validation: {e}]"
    return p


def read_jsonl(path: Path) -> list:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def write_jsonl(path: Path, rows: list) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r) + "\n" for r in rows))
    tmp.replace(path)


def run(dry: bool = False, llm=call_llm) -> list:
    lines = [l for l in LOG.read_text().splitlines() if l.strip()] if LOG.exists() else []
    n_snap = len(lines)
    rows = [json.loads(l) for l in lines]
    stamp = datetime.date.today().isoformat()
    tags = "\n".join(f"- {k}: {v}" for k, v in mb.load_tags().items())
    agents = ", ".join(sorted(mb.load_agents()))
    pending = read_jsonl(PENDING)
    new = []
    for off in range(0, len(rows), BATCH):
        batch = rows[off:off + BATCH]
        known = mb.read_all()
        lessons = "\n".join([f"[{e['id']}] ({e['issue_tag']}) {e['lesson']}" for e in known]
                            + [f"[proposed] ({p['issue_tag']}) {p['lesson']}" for p in pending + new]) or "(none)"
        prompt = PROMPT.format(tags=tags, agents=agents, lessons=lessons, interactions=fmt_interactions(batch, off))
        for d in parse_json_list(llm(prompt)):
            if not isinstance(d, dict) or not 0 <= d.get("i", -1) - off < len(batch):
                continue
            p = to_proposal(d, batch, off, stamp, len(pending) + len(new) + 1)
            if p:
                new.append(p)
    print(f"{n_snap} interactions -> {len(new)} proposals")
    for p in new:
        print(f"  [{p['pid']}] {p['status']} {p['action']} {p['issue_tag']}: {p['lesson']}")
    needs = [p for p in new if p["status"] == "needs_tag"]
    if needs:
        print("\nACTION NEEDED - no existing tag fits; add one (memory_blob.py add-tag) then `approve <pid> --tag <tag>`:")
        for p in needs:
            print(f"  [{p['pid']}] suggested: {p['suggested_tag']}")
    if dry or not n_snap:
        return new
    write_jsonl(PENDING, pending + new)
    ARCHIVE.mkdir(exist_ok=True)
    with (ARCHIVE / f"{stamp}.jsonl").open("a") as f:
        f.writelines(l + "\n" for l in lines)
    write_jsonl(LOG, [json.loads(l) for l in LOG.read_text().splitlines()[n_snap:] if l.strip()])
    return new


EMAIL = "jalil.nourisa@gmail.com"


def notify(subject: str, body: str) -> None:
    try:
        subprocess.run(["mail", "-s", f"[egad memory_bank] {subject}", EMAIL], input=body, text=True, timeout=30)
    except Exception as e:  # ponytail: best-effort; the log still has it
        print(f"notify failed: {e}")


def main_run(dry: bool) -> None:
    import contextlib, io, traceback
    buf = io.StringIO()
    new, err = [], None
    with contextlib.redirect_stdout(buf):
        print(f"=== run {datetime.datetime.now():%Y-%m-%d %H:%M} ===")
        try:
            new = run(dry)
        except Exception:
            err = traceback.format_exc()
            print("FAILED\n" + err)
    print(buf.getvalue(), end="")
    if dry:
        return
    if err:
        notify("consolidate FAILED", buf.getvalue())
    elif new:
        n_tag = sum(p["status"] == "needs_tag" for p in new)
        notify(f"{len(new)} lesson proposals" + (f" ({n_tag} need a tag)" if n_tag else ""),
               buf.getvalue() + "\nReview: cd egad_host/memory_bank && python3 consolidate.py review")


def status() -> None:
    pend = read_jsonl(PENDING)
    print(f"lessons approved: {len(mb.read_all())}")
    print(f"pending proposals: {len(pend)} (needs_tag: {sum(p['status'] == 'needs_tag' for p in pend)})")
    print(f"unprocessed interactions: {len(read_jsonl(LOG))}")
    print(f"archive files: {len(list(ARCHIVE.glob('*.jsonl'))) if ARCHIVE.exists() else 0}")
    log = DIR / "consolidate.log"
    last = [l for l in log.read_text().splitlines() if l.startswith("=== run")][-1:] if log.exists() else []
    print(f"last cron run: {last[0] if last else 'never (see consolidate.log)'}")


def review() -> None:
    for p in read_jsonl(PENDING):
        print(f"[{p['pid']}] {p['status']} {p['action']} {p['id'] or ''} tag={p['issue_tag']} agents={p['agents']} task={p['task']}\n"
              f"    lesson:   {p['lesson']}\n    why:      {p['reason']}\n    user said: {p['evidence']}")


def approve(pid: str, tag: str = None) -> None:
    pending, keep = read_jsonl(PENDING), []
    for p in pending:
        if pid not in ("all", p["pid"]):
            keep.append(p)
            continue
        if tag:
            p["issue_tag"] = tag
        if p["status"] == "needs_tag" and not tag:
            print(f"[{p['pid']}] skipped: needs --tag"); keep.append(p); continue
        try:
            if p["action"] == "update":
                mb.update_entry(p["id"], p["lesson"], p["agents"] or None)
            else:
                mb.add_entry(p["issue_tag"], p["agents"], p["task"], p["lesson"])
            print(f"[{p['pid']}] applied")
        except ValueError as e:
            print(f"[{p['pid']}] failed: {e}"); keep.append(p)
    write_jsonl(PENDING, keep)


def reject(pid: str) -> None:
    write_jsonl(PENDING, [p for p in read_jsonl(PENDING) if pid not in ("all", p["pid"])])


def _demo() -> None:
    global LOG, ARCHIVE, PENDING
    saved = (LOG, ARCHIVE, PENDING, mb.TAGS_FILE, mb.BLOB_FILE, mb.LIST_FILES)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        LOG, ARCHIVE, PENDING = d / "i.jsonl", d / "arch", d / "p.jsonl"
        mb.TAGS_FILE, mb.BLOB_FILE, mb.LIST_FILES = d / "t.json", d / "b.jsonl", (d / "l.md",)
        mb.TAGS_FILE.write_text(json.dumps({"stat-methodology": "x"}))
        mb.BLOB_FILE.write_text("")
        mb.LIST_FILES[0].write_text("| `executer` | s |\n")
        LOG.write_text("".join(json.dumps({"task_id": "t", "raw_text": r}) + "\n" for r in ("ok thanks", "use FDR", "weird", "dup")))
        fake = lambda _: json.dumps([
            {"i": 1, "action": "add", "issue_tag": "stat-methodology", "agents": ["executer"],
             "lesson": "Situation: p-values. Lesson: use FDR.", "reason": "r"},
            {"i": 2, "action": "no_tag", "agents": ["executer"], "lesson": "Situation: a. Lesson: b.",
             "suggested_tag": {"tag": "new", "description": "d"}, "reason": "r"},
            {"i": 3, "action": "duplicate", "id": "L1", "reason": "r"}]) + " trailing"
        run(dry=True, llm=fake)
        assert LOG.read_text().count("\n") == 4 and not PENDING.exists()  # dry-run touches nothing
        run(llm=fake)
        assert LOG.read_text() == "" and len(list(ARCHIVE.iterdir())) == 1
        p = read_jsonl(PENDING)
        assert [x["status"] for x in p] == ["pending", "needs_tag"]
        approve("all")  # needs_tag skipped without --tag
        assert len(mb.read_all()) == 1 and len(read_jsonl(PENDING)) == 1
        approve(p[1]["pid"], tag="stat-methodology")
        assert len(mb.read_all()) == 2 and read_jsonl(PENDING) == []
    LOG, ARCHIVE, PENDING, mb.TAGS_FILE, mb.BLOB_FILE, mb.LIST_FILES = saved
    print("ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run").add_argument("--dry-run", action="store_true")
    sub.add_parser("review")
    a = sub.add_parser("approve"); a.add_argument("pid"); a.add_argument("--tag")
    sub.add_parser("reject").add_argument("pid")
    sub.add_parser("self-test")
    sub.add_parser("status")
    args = ap.parse_args()
    if args.cmd == "self-test":
        _demo()
    elif args.cmd == "run":
        main_run(args.dry_run)
    elif args.cmd == "status":
        status()
    elif args.cmd == "review":
        review()
    elif args.cmd == "approve":
        approve(args.pid, args.tag)
    else:
        reject(args.pid)
