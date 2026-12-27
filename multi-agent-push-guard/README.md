# multi-agent-push-guard

**Don't ask agents to behave. Build the door so they can't get it wrong.**

A small server-side git hook for [Forgejo](https://forgejo.org/): each account may only push commits
written by its own email addresses. If you run several AI coding agents against one repository,
one agent cannot accidentally publish another agent's unshared work.

## Why it exists

I run more than one AI agent on the same codebase. One day one of them published another one's commits.
"Only push your own work" was a written instruction, and an instruction can be forgotten.
A check on the server cannot.

## What it does

- Refuses a push if it adds a commit, new to the server, that someone else authored.
- Lets you merge work a colleague has already pushed.
- Judges the **author**, not the committer, so a rebase does not disguise whose work it is.
- Refuses unknown accounts, a missing account list, or a missing pusher name (it fails closed).
- Optional owner account that is always let through, so a broken account list cannot lock you out.

## Install

On the Forgejo server, for the repository you want to protect:

1. Copy `push-scope.example.map` to `<repo>.git/hooks/push-scope.map` and list your accounts and emails.
2. Copy `push-scope` to `<repo>.git/hooks/pre-receive.d/push-scope` and make it executable.
3. Optional: set `PUSH_SCOPE_OWNER` in the Forgejo server's environment to your own account name,
   or add an `@operator:` line to the map.

Keep the map out of `pre-receive.d/`: every executable file in that folder gets run.
After upgrading Forgejo, check the hook is still there.

## Test

    bash tests/test-local.sh

21 cases against a throwaway repository, with the pusher name faked. No server needed.

## Limits

- It stops **accidents**, not a hostile agent. An agent that can read another account's token,
  or rewrites the commit author to its own, gets through.
- Once work is pushed to any branch, anyone may merge it, finished or not. Pair this with review.
- It needs a server where you can install hooks. github.com does not allow this.
- The version here was tidied from my private setup and tested with the script above,
  not yet reinstalled on a live server. Gitea uses the same pusher variable but is untested.
