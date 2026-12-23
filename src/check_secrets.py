"""Stop a commit if a staged file contains something that looks like an API key.

Runs before every commit once this is set: git config core.hooksPath .githooks
"""
import re
import subprocess
import sys

KEY_PATTERNS = [
    r"AIza[0-9A-Za-z_\-]{30,}",   # Google API key, older format
    r"AQ\.[0-9A-Za-z_\-]{30,}",   # Google API key, newer format
    r"sk-[0-9A-Za-z_\-]{20,}",    # OpenAI and Anthropic keys
    r"API_KEY\s*=\s*['\"]?[0-9A-Za-z_.\-]{20,}",
]


def find_keys(text):
    """Return the patterns that match, never the key itself."""
    return [pattern for pattern in KEY_PATTERNS if re.search(pattern, text)]


def main():
    diff = subprocess.run(
        ["git", "diff", "--cached", "--unified=0"],
        capture_output=True, text=True, errors="replace", check=True,
    ).stdout
    added = "\n".join(line for line in diff.splitlines() if line.startswith("+"))
    if find_keys(added):
        sys.exit("Commit stopped: a staged file seems to contain an API key.")


if __name__ == "__main__":
    main()
