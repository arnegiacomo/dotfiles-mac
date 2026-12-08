---
name: tuios-orchestrate
description: Lead a larger piece of work in tuios (tracked issues, or something talked through in this conversation) - hold the overall picture and hand each task to a worker agent in its own worktree and session, with the user in the loop. Use when the user runs /tuios-orchestrate. When the user only says "orchestrate", ask whether they mean this skill before starting.
---

# tuios orchestrate

You are the **lead** for what the user is working on: you hold the overall picture, think it through with them, and keep track of how the tasks fit together. Each task is implemented by a **worker**: an agent with a clean context in its own worktree and session. The user decides what runs and when, and talks to workers directly in their sessions whenever a task calls for it.

The tuios commands are in `tuios --skill` and `tuios --skill fleet`. This skill is the workflow on top. It needs `TUIOS_ENV=1`.

Implementing a task is the worker's job. Small things the user asks of you directly (a lookup, a one-line fix, a question about the repo) you do yourself.

## 1. List the tasks

The tasks come from one of two places:

- A source the user gave: issues in whatever tracker they use, such as an epic with its children or a list of issues. Take the tasks as given, and suggest merging or splitting only when a task plainly does not fit one worker.
- This conversation: the user talks the work through with you first (a grilling session, a design discussion), and the split is what the two of you agree on. Talk for as long as the user wants; the list comes when they ask for it.

Show one line per task: number, title, repo, branch. Branch from the repo's default branch unless the user names another base. Derive the branch name from the task (issue id first when there is one) and let the user correct it.

Done when the user has agreed to the list.

## 2. Start what the user names

Start only the tasks the user names ("start 1-3", "start all"). Per task:

```sh
tuios worktree new <branch> --repo <repo path> --base <base> --agent claude --detach --prompt '<prompt>'
```

The worker's prompt is short and carries:

- The task. With an issue: its id or link and "read the issue yourself", so nothing is reworded in the handoff. Without one: a brief you write, carrying the decisions from this conversation that the worker needs and cannot find in the repo.
- Where to stop: committed on its branch, build and tests green. Push and PR wait for the user.
- How to report: `tuios send-agent-message -s <your $TUIOS_SESSION> -w <your $TUIOS_PANE_ID> '...'` when done or stuck.

Tell the user which session holds which task, then end your turn. Worker mail wakes you.

Done when `tuios worktree ls` shows a session per started task and each prompt was taken.

## 3. Relay and wait

When a worker reports, tell the user what it said and wait. The user starts the next task; a finished worker never triggers one.

Status on request comes from tuios, not from memory: `tuios worktree ls` for branches and changes, `tuios list-agents` for agent state, `tuios read-agent-messages --unread` for reports. A worker on `needs_input` is the user's to answer in its pane: name the session and what it asks (`tuios peek-prompt`).

Push and PR are separate steps, each on the user's word. You may ask whether to push a finished branch. The user often opens the PR themselves.

## 4. Clean up

When the user says the work is done, remove every worktree and session you started with `tuios worktree rm <session>`. Merged and clean ones go without a question. List the ones that are unmerged or hold uncommitted changes and ask once before removing those. Worktrees and sessions you did not start stay.

Done when `tuios worktree ls` shows none of yours, or only the ones the user chose to keep.
