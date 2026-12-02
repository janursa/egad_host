# Memory management
## storage
Use a Stop or UserPromptSubmit hook that appends the raw turn to a log, and let the separate server-side agent curate in batch (the weekly job you already have, or hourly). 
he hook logs a pointer to the full session and not only the message. Hooks receive the session ID and the transcript path, and Claude Code already stores every turn in that transcript file. So the log entry needs only:

the session ID and turn number
the transcript path
your message and the previous assistant message, truncated

The curator can then open the transcript and read the 5 to 10 turns around your comment.


## curation + dedup
tiering (0, 1,2) 
tier 0 -> goes into the claude instructiin. it needs approval and a limit in line. it's essential for overall claude performance or highly repeated issues
tier 1 -> repeated mistakes or similar ones -> retrieved on call
tier 2 -> stay there to be updated to tier 1

once you got some interactions, run the curate to see how it does. look at the readme file.

## retrieval
Run one lookup at the start of a task, using a script that matches the task text against tags and returns the top 3 to 5 lessons. This is a UserPromptSubmit hook with no agent.
- **Keywords per lesson** (current): each lesson stores 3 to 6 trigger words, such as sbatch, slurm, plot, clock, singularity and h5ad. The curator writes them when it saves the lesson. The hook checks whether any appear in your prompt. It’s fast and predictable, and you can see why a lesson was injected.
- **Embedding similarity**: this is better at paraphrases, but needs an embedding model and a threshold, and is harder to debug. I’d add it only if keywords prove too weak. -> we might need to move to this one. the keyword one could miss the context

# L4: analysis folder


# maintanance agent
refactor
remove redundancy and stale files
improve hiarchichal structure of the repo (docs, tools, and analysis)  