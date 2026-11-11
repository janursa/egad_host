#!/usr/bin/env python3
"""Memory server. Run: python3 memory_bank/server.py   (self-test: --self-test)
POST /interactions  -> append one raw pointer record to interactions.jsonl
GET  /lessons?q=..&seen=L1,L2 -> up to 5 tier-1 lessons whose keywords occur in q
Auth: Bearer token from host .env MEMORY_BANK_TOKENS=user:tok,... ; port MEMORY_BANK_PORT (5055).
"""
import json
import pathlib
import sys
from datetime import datetime, timezone

from flask import Flask, jsonify, request

import memory_blob

ENV_FILE = pathlib.Path(__file__).parent.parent / ".env"
LOG_FILE = pathlib.Path(__file__).parent / "interactions.jsonl"
FIELDS = ("session_id", "turn", "transcript_path", "cwd", "user", "prev_assistant")
app = Flask(__name__)


def _env(key: str, default: str = "") -> str:
    try:
        for line in ENV_FILE.read_text().splitlines():
            if line.startswith(f"{key}="):
                return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return default


def _authorized() -> bool:
    tok = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    return bool(tok) and tok in {p.split(":", 1)[1].strip() for p in _env("MEMORY_BANK_TOKENS").split(",") if ":" in p}


@app.post("/interactions")
def add_interaction():
    if not _authorized():
        return jsonify(error="invalid token"), 401
    body = request.get_json(silent=True) or {}
    rec = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), **{k: body.get(k, "") for k in FIELDS}}
    with LOG_FILE.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    return jsonify(stored=True)


@app.get("/lessons")
def get_lessons():
    if not _authorized():
        return jsonify(error="invalid token"), 401
    seen = [s for s in request.args.get("seen", "").split(",") if s]
    es = memory_blob.match(request.args.get("q", ""), exclude=seen)
    return jsonify(entries=[{"id": e["id"], "lesson": e["lesson"]} for e in es])


def _demo() -> None:
    global ENV_FILE, LOG_FILE
    import tempfile
    saved = ENV_FILE, LOG_FILE, memory_blob.BLOB_FILE
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        ENV_FILE = tmp / ".env"; ENV_FILE.write_text("MEMORY_BANK_TOKENS=a:tok1\n")
        LOG_FILE = tmp / "i.jsonl"; memory_blob.BLOB_FILE = tmp / "b.jsonl"
        memory_blob.add("stat-methodology", ["sbatch", "slurm", "job"], "Situation: x. Lesson: y.", tier=1)
        c = app.test_client(); h = {"Authorization": "Bearer tok1"}
        assert c.post("/interactions", json={"user": "hi"}).status_code == 401
        assert c.post("/interactions", json={"user": "hi", "turn": 3}, headers=h).status_code == 200
        assert json.loads(LOG_FILE.read_text())["turn"] == 3
        assert len(c.get("/lessons", query_string={"q": "submit an sbatch job"}, headers=h).get_json()["entries"]) == 1
        assert c.get("/lessons", query_string={"q": "sbatch", "seen": "L1"}, headers=h).get_json()["entries"] == []
        assert c.get("/lessons", query_string={"q": "plot"}, headers=h).get_json()["entries"] == []
    ENV_FILE, LOG_FILE, memory_blob.BLOB_FILE = saved
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        _demo()
    else:
        app.run(host="0.0.0.0", port=int(_env("MEMORY_BANK_PORT", "5055")))
