---
name: orchestrate
description: Lead a larger piece of work in a terminal multiplexer (tracked issues, or something talked through in this conversation) - hold the overall picture and hand each task to a worker agent in its own worktree and terminal, with the user in the loop. Use when the user runs /orchestrate. When the user only says "orchestrate", ask whether they mean this skill before starting.
---

# Orchestrate

You are the **lead** for what the user is working on: you hold the overall picture, think it through with them, and keep track of how the tasks fit together. Each task is implemented by a **worker**: an agent with a clean context in its own worktree and terminal (a session or a tab, as the multiplexer file says). The user decides what runs and when, and talks to workers directly in their terminals whenever a task calls for it.

This skill is the workflow. The commands for each step come from the multiplexer you run in:

- Inside tuios (`TUIOS_ENV=1`): [TUIOS.md](TUIOS.md).
- Inside Rex (`REX_SESSION` set): [REX.md](REX.md).
- Otherwise: tell the user this skill needs one of the two, and stop.

Implementing a task is the worker's job. Small things the user asks of you directly (a lookup, a one-line fix, a question about the repo) you do yourself.

## 1. List the tasks

The tasks come from one of two places:

- A source the user gave: issues in whatever tracker they use, such as an epic with its children or a list of issues. Take the tasks as given, and suggest merging or splitting only when a task plainly does not fit one worker.
- This conversation: the user talks the work through with you first (a grilling session, a design discussion), and the split is what the two of you agree on. Talk for as long as the user wants; the list comes when they ask for it.

Show one line per task: number, title, repo, branch, depends on. A task depends on another when it needs that task's change to exist first. Tasks with no unfinished dependency can run in parallel; say which those are, and which must wait for what. Then recommend which to start first, with the reason in one line.

Branch from the repo's default branch unless the user names another base. Derive the branch name from the task (issue id first when there is one) and let the user correct it.

Done when the user has agreed to the list.

## 2. Start what the user names

Start only the tasks the user names ("start 1-3", "start all"). Your recommendation is a suggestion; the user's word starts a task. When a named task depends on one that is not finished, say so before starting it. If the user starts it anyway, base its worktree on the dependency's branch.

Per task, start a worker the way the multiplexer file says, in a new worktree on the task's branch.

The worker's prompt is short and carries:

- The task. With an issue: its id or link and "read the issue yourself", so nothing is reworded in the handoff. Without one: a brief you write, carrying the decisions from this conversation that the worker needs and cannot find in the repo.
- Where to stop: committed on its branch, build and tests green. Push and PR wait for the user.
- Tidy before reporting: stop everything it started (dev servers, containers, watchers), remove its scratch files, and leave the tree clean.
- How to report when done or stuck: the report command from the multiplexer file, with your own ids filled in. A report of finished work ends with "safe to close" or "keep open because ...", and names any loose end the worker could not resolve.
- The worker never removes its own worktree or terminal. Closing is yours.

Tell the user which terminal holds which task, then end your turn. A worker's report wakes you.

Done when every started task has a terminal and each prompt was taken.

## 3. Relay and wait

When a worker reports, tell the user what it said and wait. Name the tasks the report unblocks and recommend which to start next. The user starts the next task; a finished worker never triggers one.

When a worker says it is safe to close, ask the user whether to close it. On a yes, remove that worker's terminal and worktree right away, with the checks from step 4. A worker that stays open is still there for follow-ups and review fixes.

Status on request comes from the multiplexer and git, not from memory. A worker waiting for input is the user's to answer in its pane: name the terminal and what it asks.

Push and PR are separate steps, each on the user's word. You may ask whether to push a finished branch. The user often opens the PR themselves.

## 4. Clean up

When the user says the work is done, remove every worktree and terminal you started that is still open. Merged and clean ones go without a question. List the ones that are unmerged or hold uncommitted changes and ask once before removing those. Worktrees and terminals you did not start stay.

Done when none of yours are left, or only the ones the user chose to keep.
