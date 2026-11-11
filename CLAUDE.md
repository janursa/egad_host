# EGAD host
Host of the `egad/` sibling repo (single Claude session, see `egad/CLAUDE.md`). Holds the feedback memory server (`memory_bank/`), analyses, benchmarks and literature.

## Memory
- `bash memory_bank/start_server.sh` in tmux on each new node.
- `python3 memory_bank/consolidate.py run|review|approve <id>` — see `memory_bank/README.md`.

## Writing
Write under `temp/` (this repo's own), never `egad/temp/`.
