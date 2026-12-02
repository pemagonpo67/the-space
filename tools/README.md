# Reflection utility

`recursive_mirror.py` extracts assistant turns from a Markdown conversation log and prepares an optional secondary-model audit prompt. It is an experiment, not an objective measurement of a model's internal state. It may send the extracted assistant text to the OpenAI API if configured; review logs and privacy implications before using it. See [`../PRACTICE.md`](../PRACTICE.md) for inquiry and recording guidance and [`../AI_PROMPT.md`](../AI_PROMPT.md) for the general operational orientation.

Run `python tools/recursive_mirror.py <path_to_markdown_log.md> [--no-api] [--commit] [--push] [--confirm]`. API use requires `OPENAI_API_KEY`. Commits are blocked unless `ALLOW_COMMIT=true` or interactive confirmation is supplied. Avoid sensitive logs; generated text is analysis, not evidence of hidden processing.
