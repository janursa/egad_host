# Open-ended prompt, from external/heurekaBench (run_biomni/biomni_prompts/oe_initial_prompt.py).
# The judge prompt is reused directly from external/heurekaBench/scheurekabench/geval_prompts.

oe_agentic_prompt = """Task: Analyze the provided single-cell dataset and answer the biology question.

Input Data:
{data_path}

Question:
{question}

Output Format:
Return the summary of an answer wrapped inside XML-style tags <solution> and </solution>.

Guidelines for the output format:
- Base the answer strictly on the results derived from the dataset.
- Provide a fact-based summary (not a narrative or manuscript-style report).
- Do not use extra formatting such as bullet points or section headers.
- Include all key findings that directly address the question, emphasizing those most relevant to the answer.
"""

env_system_prompt = """Use the Python interpreter at {python} (scanpy, anndata, pandas installed).
The dataset files are read-only; write any intermediate files to the current working directory."""

# Appended for --agent egad (headless: no expert, so the interpretation gate is answered by the agent).
egad_suffix = """
Run notes (benchmark, headless):
- Run every subagent in the foreground and wait for it to return; never end your turn while one is running (the process exits when you end your turn).
- No user is available. Wherever the workflow asks the user (interpretation choices, clarifications), pick the recommended/most plausible option yourself, record it in log.md, and continue. Do not archive.
- Use task name `{task}`.
- When findings.md is final, end your last message with the <solution>...</solution> answer, written from findings.md.
"""
