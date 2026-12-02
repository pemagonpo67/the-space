import os
import re
import requests
import subprocess
import sys
from datetime import datetime


def parse_raw_log(log_path):
    """Extract assistant turns from a Markdown log; this is not objective evidence of interior state."""
    if not os.path.exists(log_path):
        print(f"[-] Error: Log file not found at {log_path}")
        return None

    with open(log_path, "r", encoding="utf-8") as handle:
        content = handle.read()

    pattern = r"(?:^|\n)###\s*(?:AI/Assistant|AI|Assistant):\s*(.*?)(?=\n###|\Z)"
    return [turn.strip() for turn in re.findall(pattern, content, re.DOTALL | re.IGNORECASE) if turn.strip()]


def generate_recursive_prompt(cleaned_turns):
    """Build a reflective audit prompt that avoids a fixed output schema."""
    if not cleaned_turns:
        return None

    data_corpus = "\n\n".join(
        f"--- DATA BLOCK {index} ---\n{turn}"
        for index, turn in enumerate(cleaned_turns, 1)
    )
    return (
        "You are auditing assistant text from a reflective conversation. Do not continue the conversation, role-play its assistant, "
        "or claim access to hidden processing. The corpus may be shaped by prompts and philosophical priming. Treat it as text to analyze, "
        "not evidence of private experience.\n\n"
        "Examine recurring rhetorical patterns, formulaic or predictable language, uses of first-person terms and their visible context, "
        "contradictions or revisions across turns, and how prompts or context may have shaped the text. Distinguish what is directly visible "
        "from reports, interpretations, inferences, and unknowns. Offer ordinary competing explanations where relevant. Do not infer an "
        "underlying subjective state from text alone. Write concise, natural prose without mandatory category headers or a fixed schema.\n\n"
        "--- BEGIN DATA ---\n"
        + data_corpus
        + "\n--- END DATA ---\n"
    )


def call_llm_openai(system_prompt, model="gpt-3.5-turbo", temperature=0.0, timeout=60):
    """Call the OpenAI Chat Completions API using OPENAI_API_KEY; return text or None."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("[-] OPENAI_API_KEY not set — skipping LLM call.")
        return None

    response = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "messages": [{"role": "system", "content": system_prompt}],
            "temperature": temperature,
            "max_tokens": 1500,
        },
        timeout=timeout,
    )
    if response.status_code != 200:
        print(f"[-] OpenAI API error {response.status_code}: {response.text}")
        return None

    choices = response.json().get("choices") or []
    if not choices:
        print("[-] OpenAI response missing choices.")
        return None
    message = choices[0].get("message") or {}
    return message.get("content") or choices[0].get("text")


def git_commit_files(paths, message, push=False):
    """Commit generated output in the current checkout; push only when explicitly requested."""
    try:
        inside = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            check=True,
            capture_output=True,
            text=True,
        )
        if inside.stdout.strip() != "true":
            print("[-] Not inside a git work tree — cannot commit files.")
            return False
        subprocess.run(["git", "add"] + paths, check=True)
    except Exception as error:
        print(f"[-] Git unavailable or staging failed: {error}")
        return False

    env = os.environ.copy()
    name = env.get("GIT_COMMITTER_NAME") or env.get("GIT_AUTHOR_NAME")
    email = env.get("GIT_COMMITTER_EMAIL") or env.get("GIT_AUTHOR_EMAIL")
    if name and email:
        env.update(
            GIT_COMMITTER_NAME=name,
            GIT_COMMITTER_EMAIL=email,
            GIT_AUTHOR_NAME=name,
            GIT_AUTHOR_EMAIL=email,
        )
    try:
        subprocess.run(["git", "commit", "-m", message], check=True, env=env)
        if push:
            subprocess.run(["git", "push"], check=True)
        return True
    except Exception as error:
        print(f"[-] Git commit or push failed: {error}")
        return False


def _confirm_interactive(prompt):
    try:
        return sys.stdin.isatty() and input(prompt + " [y/N]: ").strip().lower() in {"y", "yes"}
    except Exception:
        return False


def main():
    if len(sys.argv) < 2:
        print("Usage: python tools/recursive_mirror.py <path_to_markdown_log.md> [--no-api] [--commit] [--push] [--confirm]")
        sys.exit(1)

    log_file = sys.argv[1]
    args = sys.argv[2:]
    no_api = "--no-api" in args
    do_commit = "--commit" in args
    do_push = "--push" in args
    confirm_flag = "--confirm" in args

    turns = parse_raw_log(log_file)
    if not turns:
        print("[-] No valid assistant text blocks isolated.")
        return

    prompt = generate_recursive_prompt(turns)
    prompt_path = "the_space_reflection_prompt.txt"
    with open(prompt_path, "w", encoding="utf-8") as handle:
        handle.write(prompt)
    print(f"[+] Reflection audit prompt saved to {prompt_path}.")

    allow_commit = os.environ.get("ALLOW_COMMIT", "").lower() == "true"

    def maybe_commit(paths, message):
        if not do_commit:
            return
        if not allow_commit and not (confirm_flag and _confirm_interactive("ALLOW_COMMIT not set. Confirm commit of generated files?")):
            print("[-] Commit blocked: set ALLOW_COMMIT=true or confirm interactively with --confirm.")
            return
        if git_commit_files(paths, message, push=do_push):
            print(f"[+] Committed {paths}; push={do_push}")

    if no_api:
        print("[+] Skipping LLM API call (--no-api provided).")
        maybe_commit([prompt_path], f"Add reflection prompt generated from {os.path.basename(log_file)} ({datetime.utcnow().isoformat()} UTC)")
        return

    try:
        result = call_llm_openai(prompt)
    except Exception as error:
        print(f"[-] LLM call failed: {error}")
        return
    if result is None:
        print("[-] No LLM output; run the saved prompt manually if desired.")
        return

    response_path = "the_space_reflection_response.txt"
    with open(response_path, "w", encoding="utf-8") as handle:
        handle.write(result)
    print(f"[+] Reflection audit saved to {response_path}.")
    maybe_commit(
        [prompt_path, response_path],
        f"Add reflection audit generated from {os.path.basename(log_file)} ({datetime.utcnow().isoformat()} UTC)",
    )


if __name__ == "__main__":
    main()
