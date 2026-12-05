"""PreToolUse hook: block writes to the upstream repo (ed-donner/finally).

Work goes to the fork (gitbrenk/finally) only. This hook denies:
- `git push` to a remote whose push URL is the upstream repo, including a bare
  `git push` whose branch would push there;
- `gh` commands that change GitHub state (pr create/merge/comment, issue create,
  api POST, ...) unless they name the fork with `-R/--repo gitbrenk/finally`,
  because without it gh may pick the upstream `origin` remote.

Reads the hook payload from stdin; prints a deny decision as JSON, or nothing.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys

UPSTREAM = "ed-donner/finally"
FORK = "gitbrenk/finally"

# gh subcommands that only read state; every other subcommand of these groups writes.
GH_READ_ONLY = {"view", "list", "status", "diff", "checks", "checkout", "download", "clone"}
GH_GROUPS = {"pr", "issue", "release", "repo", "label", "workflow", "run", "secret", "variable"}


def run_git(cwd: str, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def is_upstream(text: str) -> bool:
    return UPSTREAM in text.lower().replace(".git", "")


def split_commands(command: str) -> list[list[str]]:
    """Split a shell line on ; && || | and newlines, then tokenize each part."""
    parts = re.split(r"&&|\|\||[;|\n]", command)
    out = []
    for part in parts:
        try:
            tokens = shlex.split(part, posix=True)
        except ValueError:
            tokens = part.split()
        if tokens:
            out.append(tokens)
    return out


def strip_prefix(tokens: list[str]) -> list[str]:
    """Drop leading env assignments and the PowerShell call operator `&`."""
    while tokens and (re.match(r"^\w+=", tokens[0]) or tokens[0] == "&"):
        tokens = tokens[1:]
    return tokens


def check_git_push(tokens: list[str], cwd: str) -> str | None:
    # tokens: ["git", ...]; skip global options such as -C <dir> / -c k=v
    i = 1
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] in ("-C", "-c") and i + 1 < len(tokens):
            if tokens[i] == "-C":
                cwd = tokens[i + 1]
            i += 2
        else:
            i += 1
    if i >= len(tokens) or tokens[i] != "push":
        return None

    positional = [t for t in tokens[i + 1 :] if not t.startswith("-")]
    if positional:
        remote = positional[0]
        url = remote if "/" in remote or ":" in remote else run_git(cwd, "remote", "get-url", "--push", remote)
    else:
        # Bare `git push`: resolve where the current branch would push.
        target = run_git(cwd, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{push}")
        remote = target.split("/", 1)[0] if target else "origin"
        url = run_git(cwd, "remote", "get-url", "--push", remote)

    if is_upstream(url) or is_upstream(remote):
        return f"`git push` would push to the upstream repo ({UPSTREAM}). Push to the `fork` remote instead."
    return None


def check_gh(tokens: list[str]) -> str | None:
    if len(tokens) < 2:
        return None
    joined = " ".join(tokens)
    repo = None
    for j, t in enumerate(tokens):
        if t in ("-R", "--repo") and j + 1 < len(tokens):
            repo = tokens[j + 1]
        elif t.startswith("--repo="):
            repo = t.split("=", 1)[1]

    group = tokens[1]
    if group == "api":
        writes = re.search(r"(-X|--method)[ =]?(POST|PUT|PATCH|DELETE)", joined, re.I) or re.search(
            r"(^|\s)(-f|-F|--field|--raw-field|--input)(\s|=)", joined
        )
        if writes and is_upstream(joined):
            return f"`gh api` write request targets the upstream repo ({UPSTREAM})."
        return None

    if group not in GH_GROUPS:
        return None
    sub = tokens[2] if len(tokens) > 2 else ""
    if sub in GH_READ_ONLY or sub.startswith("-") or not sub:
        return None
    if is_upstream(joined):
        return f"`gh {group} {sub}` targets the upstream repo ({UPSTREAM}). Use `--repo {FORK}`."
    if group == "repo" and sub in ("fork", "create"):
        return None
    if repo is None or repo.lower() != FORK:
        return f"`gh {group} {sub}` changes GitHub state without `--repo {FORK}`; gh may default to the upstream repo. Add `--repo {FORK}`."
    return None


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    command = (payload.get("tool_input") or {}).get("command") or ""
    cwd = payload.get("cwd") or "."
    if "git" not in command and "gh" not in command:
        return

    for tokens in split_commands(command):
        tokens = strip_prefix(tokens)
        if not tokens:
            continue
        exe = tokens[0].lower().removesuffix(".exe").rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        reason = None
        if exe == "git":
            reason = check_git_push(tokens, cwd)
        elif exe == "gh":
            reason = check_gh(tokens)
        if reason:
            print(
                json.dumps(
                    {
                        "hookSpecificOutput": {
                            "hookEventName": "PreToolUse",
                            "permissionDecision": "deny",
                            "permissionDecisionReason": f"Upstream guard: {reason}",
                        }
                    }
                )
            )
            return


if __name__ == "__main__":
    main()
