# Review scope and intent notes

Shared by `human-review` and `hunk-intent-review`. Each skill adds only how it shows a note to the user.

## Scope

Default: every repo touched in this conversation, working tree against `HEAD`, untracked files included. Name the repos and any files to skip (the user's own scratch files) back to the user in one line.

## Intent notes

An **intent** note says why the change exists: the requirement, decision or constraint behind it, and what would break without it. The code already says what it does, so the note never narrates it.

- One orientation note on the first change of each repo: the task, in one or two sentences.
- One note per non-trivial hunk or tight group of hunks, on its first changed line.
- Mark decisions the user should weigh with `Decision:` at the start, and deviations from the spec with `Deviates:`.
- Imports, formatting, generated files and pure renames get no note.

With several repos and subagents available, give each repo its own subagent and pass it the context only you hold (spec, decisions made in this conversation, rejected alternatives).
