#!/usr/bin/env python3
"""dead-refs: find file paths named in AI agent instruction files that no longer exist.

    python dead_refs.py                    check the git repo you are in
    python dead_refs.py --update-baseline  record today's problems; fail only on new ones
    python dead_refs.py --at <commit>      check an earlier commit

Exit code: 0 = nothing new, 1 = new dead reference, 2 = could not check.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_DOCS = (
    "**/CLAUDE.md", "**/AGENTS.md", "**/GEMINI.md", "**/SKILL.md",
    "skills/**/*.md", ".claude/**/*.md",
    ".github/copilot-instructions.md", ".cursorrules", ".cursor/rules/**/*.mdc",
)
BASELINE = ".dead-refs-baseline.json"

EXTENSIONS = (
    "py", "rs", "go", "java", "rb", "php", "ps1", "sh", "sql",
    "ts", "tsx", "js", "jsx", "css", "html",
    "md", "mdc", "txt", "json", "yaml", "yml", "toml", "ini", "cfg", "conf", "env",
    "service", "container", "caddy",
)

REF = re.compile(
    r"(?<![\w./:@<>\-])"
    r"((?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.(?:%s))"
    r"(?![A-Za-z0-9_])" % "|".join(EXTENSIONS)
)


def extract_refs(text):
    """(line number, path) for everything that looks like a file reference."""
    for number, line in enumerate(text.splitlines(), 1):
        line = line.replace("\\", "/")          # Windows-style paths count too
        for match in REF.finditer(line):
            token = match.group(1)
            while token.startswith("./"):
                token = token[2:]
            if ".." in token or token.startswith("-"):
                continue                         # git ranges, options
            if "/" in token:
                if "." in token.split("/")[0][1:]:
                    continue                     # example.com/page.html
            elif token != token.lower() or token.startswith("."):
                continue                         # Next.js, PDF.js, bare dot-names
            yield number, token


def glob_to_regex(pattern):
    out = re.escape(pattern)
    out = out.replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return re.compile(out + r"\Z")


class GitError(RuntimeError):
    pass


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or "git failed")
    return result.stdout


def names(root, *args):
    return {p for p in git(root, *args, "-z").split("\0") if p}


def files_in(root, commit=None):
    if commit:
        return names(root, "ls-tree", "-r", "--name-only", commit)
    present = names(root, "ls-files") | names(root, "ls-files", "--others", "--exclude-standard")
    return present - names(root, "ls-files", "--deleted")   # deleted but not yet staged


def suffixes(files):
    """a/b/c.py can be written as a/b/c.py, b/c.py or c.py."""
    index = set()
    for path in files:
        parts = path.split("/")
        index.update("/".join(parts[i:]) for i in range(len(parts)))
    return index


def scan(root, patterns, commit=None):
    """(documents checked, {missing path: ['doc:line', ...]})"""
    files = files_in(root, commit)
    matchers = [glob_to_regex(p) for p in patterns]
    docs = sorted(f for f in files if any(m.match(f) for m in matchers))
    known = suffixes(files)
    dead = {}
    for doc in docs:
        if commit:
            text = git(root, "show", f"{commit}:{doc}")
        else:
            text = (root / doc).read_text(encoding="utf-8", errors="replace")
        for number, token in extract_refs(text):
            if token not in known:
                dead.setdefault(token, []).append(f"{doc}:{number}")
    return docs, dead


def load_baseline(path):
    if not path.is_file():
        return None
    return {k: int(v) for k, v in json.loads(path.read_text(encoding="utf-8"))["tokens"].items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repo to check (default: this one)")
    parser.add_argument("--docs", action="append", metavar="GLOB",
                        help="documents to read; repeatable; replaces the defaults")
    parser.add_argument("--baseline", help=f"baseline file (default: <repo>/{BASELINE})")
    parser.add_argument("--update-baseline", action="store_true",
                        help="create the baseline, or shrink an existing one (it never grows)")
    parser.add_argument("--at", metavar="COMMIT", help="check this commit instead")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        root = Path(git(args.root, "rev-parse", "--show-toplevel").strip())
        docs, dead = scan(root, args.docs or DEFAULT_DOCS, args.at)
        path = Path(args.baseline) if args.baseline else root / BASELINE
        old = load_baseline(path)
    except (GitError, OSError, ValueError, KeyError) as error:
        print(f"dead-refs: could not check: {error}", file=sys.stderr)
        return 2
    if not docs:
        print("dead-refs: found no instruction files to read (see --docs)", file=sys.stderr)
        return 2

    if args.update_baseline:
        now = {t: len(sites) for t, sites in dead.items()}
        kept = now if old is None else {t: min(n, now[t]) for t, n in old.items() if t in now}
        path.write_text(json.dumps({"tokens": dict(sorted(kept.items()))}, indent=1) + "\n",
                        encoding="utf-8")
        print(f"dead-refs: baseline holds {sum(kept.values())} known reference(s)")
        old = kept

    old = old or {}
    new = {t: s for t, s in dead.items() if len(s) > old.get(t, 0)}
    print(f"dead-refs: read {len(docs)} file(s); {len(dead)} missing path(s), {len(new)} new")
    for token in sorted(new):
        print(f"  MISSING {token}  <- {', '.join(new[token])}")
    fixed = [t for t, n in old.items() if len(dead.get(t, [])) < n]
    if fixed:
        print(f"  {len(fixed)} baseline entry(ies) improved; run --update-baseline to lock that in")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
