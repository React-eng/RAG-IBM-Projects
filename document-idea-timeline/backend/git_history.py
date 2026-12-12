"""
Read every committed version of one file from a local git repository.

This lets you point Idea Timeline at a real document you keep in git
(a README, a design doc, a spec in docs/), not just the sample.

How it works:
  1. `git log --follow --name-only -- <file>` lists the commits that touched
     the file, newest first, and the file's path at each commit (--follow
     tracks renames, so the path can differ between commits).
  2. `git show <commit>:<path-at-that-commit>` returns the file's contents
     as of that commit.

Safety: git is run with an argument list (no shell), read-only commands only,
and the backend is meant for localhost. Paths are resolved and checked so the
file must sit inside the repository.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

MAX_BYTES = 300_000  # skip absurdly large blobs (this is for prose documents)
SEP = "\x1f"         # unit separator: can't appear in commit subjects


class GitSourceError(ValueError):
    """A problem the user can fix (wrong path, not a repo...). Shown in the UI."""


def _git(repo: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, timeout=20, check=True)
    except FileNotFoundError as exc:
        raise GitSourceError("git is not installed or not on PATH") from exc
    except subprocess.CalledProcessError as exc:
        raise GitSourceError(exc.stderr.decode(errors="replace").strip() or "git command failed") from exc
    return out.stdout.decode("utf-8", errors="replace")


def file_versions(repo_path: str, file_path: str, max_versions: int = 15) -> list[dict]:
    repo_dir = Path(repo_path).expanduser().resolve()
    if not repo_dir.is_dir():
        raise GitSourceError(f"Folder not found: {repo_dir}")
    top = Path(_git(repo_dir, "rev-parse", "--show-toplevel").strip()).resolve()

    # Accept the file path relative to the repo root, or absolute inside it.
    target = (repo_dir / file_path).resolve()
    try:
        rel = target.relative_to(top).as_posix()
    except ValueError as exc:
        raise GitSourceError("The file must be inside the repository") from exc

    log = _git(top, "log", "--follow", f"--max-count={max_versions}",
               f"--format=%H{SEP}%h{SEP}%aI{SEP}%s", "--name-only", "--", rel)

    # Output: a header line, a blank line, then the path at that commit.
    entries: list[tuple[str, str, str, str, str]] = []
    header: list[str] | None = None
    for line in log.splitlines():
        if SEP in line:
            header = line.split(SEP)
        elif line.strip() and header:
            entries.append((header[0], header[1], header[2], header[3], line.strip()))
            header = None
    if not entries:
        raise GitSourceError(f"No commits found for {rel} (is it committed?)")

    versions = []
    for full, short, date, subject, path_then in reversed(entries):  # oldest first
        try:
            blob = _git(top, "show", f"{full}:{path_then}")
        except GitSourceError:
            continue  # the commit deleted the file: nothing to read
        if len(blob) > MAX_BYTES or "\x00" in blob:
            continue  # binary or huge
        versions.append({"id": full, "label": short, "date": date[:10], "note": subject, "text": blob})
    if not versions:
        raise GitSourceError("Found commits, but no readable text versions")
    return versions
