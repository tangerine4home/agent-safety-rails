# agent-safety-rails

**Don't ask agents to behave. Build the door so they can't get it wrong.**

Small tools for running several AI coding agents on one codebase without them wrecking each other's work.
I designed and tested them on my own system, building with AI agents.

| Tool | What it stops |
|---|---|
| [multi-agent-push-guard](multi-agent-push-guard/) | One account publishing another's unshared commits |
| [dead-refs](dead-refs/) | Agents following instructions that name files which are gone |

MIT licence.
