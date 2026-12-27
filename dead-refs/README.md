# dead-refs

Your AI agent follows its instruction files. When a file they name gets moved or deleted, nothing tells you.

On my own system, a change deleted a program, and five places in four instruction files still named it. It was found weeks later.

dead-refs reads `CLAUDE.md`, `AGENTS.md`, `SKILL.md` and similar files, and fails if they name a file that is no longer in the repository.

## Use

Needs Python 3 and git. One file, nothing to install.

    python dead_refs.py                     # check the repo you are in
    python dead_refs.py --update-baseline   # accept today's problems, fail only on new ones

Old projects already have dead references. The baseline lets you start today without fixing them all first. Updating it can only make it smaller.

    MISSING src/loader.py  <- CLAUDE.md:1

## What it does not do

- It checks file names, not folders, commands or whether the instruction is still true.
- A bare name like `loader.py` passes if any file of that name exists.
- A relative path to a file outside the repository, or to one git ignores, counts as missing. Record it in the baseline.
- Full paths (starting with `/`, `~/` or a drive letter) are not checked.
- Capitalised bare names such as `README.md` are skipped, so that `Next.js` is not treated as a file.
- It does not suggest or apply fixes. Other tools do, such as ctxlint and agents-lint.

Tested on Windows with Python 3.14 and on Linux with Python 3.12. `python test_dead_refs.py` runs the tests.
