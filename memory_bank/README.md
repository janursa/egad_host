# memory_bank

Feedback memory for egad. No agents involved at capture or recall time.

- **Capture** — `egad/.claude/hooks/memory.py` (UserPromptSubmit) POSTs a pointer per user turn (session id, turn no., transcript path, user message, previous assistant message) to `server.py` → `interactions.jsonl`.
- **Curate** (3 steps, or `/curate` in egad): `run` reads the transcript turns around each message and stages candidate lessons in `candidates.jsonl` (rows go to `interactions_archive/`); `group` merges duplicates (also against stored lessons), groups by theme, writes `proposals.json` for review; `commit [--drop P2,P5]` stores them (new → tier 2, or tier 1 if ≥2 repeats / "always"; duplicate → count+1). #TODO: how can we set this to run autmatically every day (this can be in settings or somewhere like config, where i can set it later)?
- **Tiers** — 0: in `egad/CLAUDE.md` (max 25 lines, `consolidate.py approve <id>`); 1: injected when a keyword matches the prompt (max 5, ≥8-word prompts, once per session); 2: parked. #TODO: how i get to approve this once it's prepared? do i get an email for example with the content? 
- **Review** — `python3 consolidate.py review` lists tier-0 candidates (tier 1, ≥4 repeats). Tags: `issue_tags.json`.
- **Toggle** — `/memory on|off` in egad.

Run: `bash memory_bank/start_server.sh` (tmux, each new node). Server: `MEMORY_BANK_TOKENS`/`MEMORY_BANK_PORT` in host `.env`; client: `MEMORY_BANK_URL`/`MEMORY_BANK_TOKEN` in `egad/.env`.
Checks: `python3 server.py --self-test`, `python3 consolidate.py selftest`.
